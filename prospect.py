#!/usr/bin/env python3
"""B2B Sales Prospecting CLI - AI-powered lead generation from Google Maps."""

import sys
from pathlib import Path

import click
from tabulate import tabulate

import config
from db import schema
from db.queries import (
    get_all_icp_profiles,
    get_enriched_count,
    get_icp_profile_count,
    get_icp_profiles_by_category,
    get_lead_count,
    get_leads_with_phone_count,
    get_leads_with_website_count,
    get_tier_distribution,
    get_total_keywords,
    get_search_progress,
    upsert_icp_profile,
)
from icp.parser import parse_icp_table
from search.query_builder import build_search_queries
from search.google_places import execute_search


def _require_init():
    """Check that the database exists and has ICP profiles loaded."""
    if not config.DB_PATH.exists():
        click.echo("Database not found. Run 'python prospect.py init' first.")
        raise SystemExit(1)
    if get_icp_profile_count() == 0:
        click.echo("No ICP profiles loaded. Run 'python prospect.py init' first.")
        raise SystemExit(1)


@click.group()
def cli():
    """B2B Sales Prospecting CLI - Find, enrich, and qualify business leads."""
    pass


# ──────────────────────────────────────────────
# INIT command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--icp-path", default=str(config.DEFAULT_ICP_PATH),
              help="Path to ICP_table.MD file")
@click.option("--force", is_flag=True, help="Drop and recreate all tables")
def init(icp_path, force):
    """Initialize database and load ICP profiles."""
    if force:
        click.echo("Dropping existing tables...")
        schema.drop_tables()

    click.echo("Creating database tables...")
    schema.create_tables()

    click.echo(f"Parsing ICP table from {icp_path}...")
    try:
        profiles = parse_icp_table(icp_path)
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    click.echo(f"Found {len(profiles)} ICP profiles")

    total_keywords = 0
    for profile in profiles:
        upsert_icp_profile(
            categoria=profile.categoria,
            industria=profile.industria,
            sub_industria=profile.sub_industria,
            keywords=profile.keywords,
        )
        total_keywords += len(profile.keywords)

    click.echo(f"Loaded {len(profiles)} profiles with {total_keywords} total keywords")
    click.echo("Initialization complete.")


# ──────────────────────────────────────────────
# ICP command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--category", type=click.Choice(["Industrial", "Commercial", "Construction"],
              case_sensitive=False), help="Filter by category")
@click.option("--verbose", "-v", is_flag=True, help="Show all keywords for each sub-industry")
def icp(category, verbose):
    """List ICP profiles loaded in the database."""
    _require_init()
    if category:
        profiles = get_icp_profiles_by_category(category)
    else:
        profiles = get_all_icp_profiles()

    if not profiles:
        click.echo("No ICP profiles found. Run 'prospect.py init' first.")
        return

    if verbose:
        for p in profiles:
            keywords = [k.strip() for k in p["keywords"].split(",")]
            click.echo(f"\n{'='*60}")
            click.echo(f"  Category:     {p['categoria']}")
            click.echo(f"  Industry:     {p['industria']}")
            click.echo(f"  Sub-industry: {p['sub_industria']}")
            click.echo(f"  Keywords ({len(keywords)}):")
            for kw in keywords:
                click.echo(f"    - {kw}")
    else:
        table_data = []
        for p in profiles:
            keyword_count = len([k.strip() for k in p["keywords"].split(",") if k.strip()])
            table_data.append([
                p["id"],
                p["categoria"],
                p["industria"],
                p["sub_industria"],
                keyword_count,
            ])

        headers = ["ID", "Category", "Industry", "Sub-industry", "Keywords"]
        click.echo(tabulate(table_data, headers=headers, tablefmt="simple"))

    click.echo(f"\nTotal: {len(profiles)} profiles")


# ──────────────────────────────────────────────
# STATUS command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--detailed", is_flag=True, help="Show per-sub-industry breakdown")
def status(detailed):
    """Show database statistics and search progress."""
    _require_init()

    profile_count = get_icp_profile_count()
    total_kw = get_total_keywords()
    lead_count = get_lead_count()
    website_count = get_leads_with_website_count()
    phone_count = get_leads_with_phone_count()
    enriched_count = get_enriched_count()
    tier_dist = get_tier_distribution()
    search_prog = get_search_progress()

    click.echo("\n=== Prospect Database Status ===\n")

    # ICP profiles
    click.echo(f"ICP Profiles:       {profile_count}")
    click.echo(f"Total Keywords:     {total_kw}")

    # Leads
    click.echo(f"\nTotal Leads:        {lead_count}")
    if lead_count > 0:
        web_pct = (website_count / lead_count * 100) if lead_count else 0
        phone_pct = (phone_count / lead_count * 100) if lead_count else 0
        enrich_pct = (enriched_count / lead_count * 100) if lead_count else 0
        click.echo(f"  With website:     {website_count} ({web_pct:.0f}%)")
        click.echo(f"  With phone:       {phone_count} ({phone_pct:.0f}%)")
        click.echo(f"  Enriched:         {enriched_count} ({enrich_pct:.0f}%)")

    # Tier distribution
    if tier_dist:
        click.echo("\nTier Distribution:")
        for tier_name, count in tier_dist.items():
            click.echo(f"  {tier_name:15s} {count}")

    # Search progress
    completed = search_prog['completed']
    failed = search_prog['failed']
    pct = (completed / total_kw * 100) if total_kw else 0
    click.echo(f"\nSearch Progress:    {completed}/{total_kw} keywords ({pct:.0f}%)")
    if failed > 0:
        click.echo(f"  Failed:           {failed} (re-run with --resume to retry)")
    click.echo(f"  API calls made:   {search_prog['total_api_calls']}")
    click.echo(f"  Est. cost so far: ~${search_prog['est_cost']:.2f}")

    if detailed:
        click.echo("\n--- Per-Category Breakdown ---")
        profiles = get_all_icp_profiles()
        categories = {}
        for p in profiles:
            cat = p["categoria"]
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(p)

        for cat, profs in sorted(categories.items()):
            keyword_total = sum(
                len([k.strip() for k in p["keywords"].split(",") if k.strip()])
                for p in profs
            )
            click.echo(f"\n  {cat}: {len(profs)} sub-industries, {keyword_total} keywords")
            for p in profs:
                kw_count = len([k.strip() for k in p["keywords"].split(",") if k.strip()])
                click.echo(f"    - {p['sub_industria']} ({kw_count} keywords)")


# ──────────────────────────────────────────────
# SEARCH command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--sub-industry", help="Search a specific sub-industry (partial name match)")
@click.option("--category", type=click.Choice(["Industrial", "Commercial", "Construction"],
              case_sensitive=False), help="Search all sub-industries in a category")
@click.option("--all", "search_all", is_flag=True, help="Search ALL sub-industries")
@click.option("--location", default=config.DEFAULT_LOCATION, help="Location string")
@click.option("--lat", default=config.DEFAULT_LAT, type=float, help="Center latitude")
@click.option("--lon", default=config.DEFAULT_LON, type=float, help="Center longitude")
@click.option("--radius", default=config.DEFAULT_RADIUS, type=float, help="Search radius in meters")
@click.option("--max-pages", default=config.DEFAULT_MAX_PAGES, type=int,
              help="Max pagination pages per query (1-3)")
@click.option("--dry-run", is_flag=True, help="Show planned queries and cost estimate only")
@click.option("--resume", is_flag=True, help="Skip already-completed searches")
@click.option("--delay", default=config.DEFAULT_DELAY, type=float,
              help="Seconds between API calls")
def search(sub_industry, category, search_all, location, lat, lon, radius,
           max_pages, dry_run, resume, delay):
    """Search Google Maps for businesses using ICP keywords."""
    _require_init()
    # Determine which profiles to search
    if sub_industry:
        from db.queries import get_icp_profile_by_sub_industry
        profiles = get_icp_profile_by_sub_industry(sub_industry)
        if not profiles:
            click.echo(f"No sub-industry matching '{sub_industry}' found.")
            return
    elif category:
        profiles = get_icp_profiles_by_category(category)
    elif search_all:
        profiles = get_all_icp_profiles()
    else:
        click.echo("Specify --sub-industry, --category, or --all. Use --dry-run to preview.")
        return

    if not profiles:
        click.echo("No matching ICP profiles found. Run 'prospect.py init' first.")
        return

    # Build queries
    queries = build_search_queries(
        icp_profiles=profiles,
        location=location,
        lat=lat,
        lon=lon,
        radius=radius,
    )

    click.echo(f"Found {len(profiles)} sub-industries, {len(queries)} keyword queries")

    # Execute
    execute_search(
        queries=queries,
        max_pages=max_pages,
        delay=delay,
        dry_run=dry_run,
        resume=resume,
    )

    # Auto-score new leads after search
    if not dry_run and get_lead_count() > 0:
        from scoring.scorer import score_all_leads
        click.echo("\nAuto-scoring new leads...")
        stats = score_all_leads(rescore=False)
        if stats["scored"] > 0:
            click.echo(f"  Scored {stats['scored']} new leads: "
                        f"{stats['hot']} Hot, {stats['warm']} Warm, "
                        f"{stats['cold']} Cold, {stats['unqualified']} Unqualified")


# ──────────────────────────────────────────────
# SCORE command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--rescore", is_flag=True, help="Rescore all leads including previously scored")
def score(rescore):
    """Run the lead scoring engine."""
    _require_init()
    from scoring.scorer import score_all_leads

    if get_lead_count() == 0:
        click.echo("No leads to score. Run a search first.")
        return

    click.echo("Scoring leads...")
    stats = score_all_leads(rescore=rescore)

    click.echo(f"\nScoring complete: {stats['scored']} leads scored")
    click.echo(f"  Hot:          {stats['hot']}")
    click.echo(f"  Warm:         {stats['warm']}")
    click.echo(f"  Cold:         {stats['cold']}")
    click.echo(f"  Unqualified:  {stats['unqualified']}")


# ──────────────────────────────────────────────
# EXPORT command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--tier", type=click.Choice(["Hot", "Warm", "Cold", "Unqualified"],
              case_sensitive=True), help="Export only leads in this tier")
@click.option("--min-score", type=float, help="Minimum raw score to include")
@click.option("--enriched-only", is_flag=True, help="Only export enriched leads")
@click.option("--category", type=click.Choice(["Industrial", "Commercial", "Construction"],
              case_sensitive=False), help="Filter by ICP category")
@click.option("--output", type=click.Path(), help="Output file path")
@click.option("--format", "fmt", type=click.Choice(["csv", "json"]), default="csv",
              help="Export format")
def export(tier, min_score, enriched_only, category, output, fmt):
    """Export leads to CSV or JSON."""
    _require_init()
    from export.csv_exporter import export_leads

    filepath, count = export_leads(
        tier=tier,
        min_score=min_score,
        enriched_only=enriched_only,
        category=category,
        output=output,
        fmt=fmt,
    )

    if filepath:
        click.echo(f"Exported {count} leads to {filepath}")
    else:
        click.echo("No leads matched the filter criteria.")


# ──────────────────────────────────────────────
# ENRICH command
# ──────────────────────────────────────────────

@cli.command()
@click.option("--limit", default=config.DEFAULT_ENRICHMENT_BATCH_SIZE, type=int,
              help="Maximum leads to include in batch")
@click.option("--has-website/--no-website-filter", default=True,
              help="Only include leads with a website URL")
@click.option("--tier", type=click.Choice(["Hot", "Warm", "Cold", "Unqualified"],
              case_sensitive=True), help="Only enrich leads in this tier")
@click.option("--mark-in-progress", is_flag=True,
              help="Mark selected leads as enrichment in_progress")
@click.option("--import-results", "import_file", type=click.Path(exists=True),
              help="Import enrichment results from a JSON file")
def enrich(limit, has_website, tier, mark_in_progress, import_file):
    """Generate enrichment prompts or import enrichment results."""
    _require_init()
    if import_file:
        # Import mode
        from enrichment.enrichment_parser import import_enrichment_results

        click.echo(f"Importing enrichment results from {import_file}...")
        try:
            stats = import_enrichment_results(import_file)
        except Exception as e:
            click.echo(f"Error: {e}", err=True)
            return

        click.echo(f"\nImport complete:")
        click.echo(f"  Imported:  {stats['imported']}")
        click.echo(f"  Skipped:   {stats['skipped']}")
        if stats["errors"]:
            click.echo(f"  Errors:")
            for err in stats["errors"]:
                click.echo(f"    - {err}")

        # Auto-rescore imported leads
        if stats["imported"] > 0:
            from scoring.scorer import score_all_leads
            click.echo("\nRe-scoring enriched leads...")
            score_stats = score_all_leads(rescore=True)
            click.echo(f"  Scored {score_stats['scored']} leads: "
                        f"{score_stats['hot']} Hot, {score_stats['warm']} Warm, "
                        f"{score_stats['cold']} Cold, {score_stats['unqualified']} Unqualified")
    else:
        # Generate prompt mode
        from enrichment.website_tasks import (
            get_unenriched_leads,
            generate_enrichment_prompt,
            mark_leads_in_progress,
        )

        leads = get_unenriched_leads(limit=limit, has_website=has_website, tier=tier)
        if not leads:
            click.echo("No leads found matching criteria for enrichment.")
            return

        batch_id, prompt = generate_enrichment_prompt(leads)

        if mark_in_progress:
            lead_ids = [lead["id"] for lead in leads]
            mark_leads_in_progress(lead_ids)
            click.echo(f"Marked {len(lead_ids)} leads as in_progress\n")

        # Output the prompt
        click.echo(prompt)


# ──────────────────────────────────────────────
# VIEW command (Datasette)
# ──────────────────────────────────────────────

@cli.command()
@click.option("--port", default=8001, type=int, help="Port to serve on")
@click.option("--host", default="127.0.0.1", help="Host to bind to")
def view(port, host):
    """Open the database in Datasette (web UI)."""
    _require_init()

    try:
        import datasette  # noqa: F401
    except ImportError:
        click.echo("Datasette is not installed. Run: pip install datasette")
        return

    import subprocess
    db_path = str(config.DB_PATH)
    click.echo(f"Starting Datasette at http://{host}:{port}")
    click.echo("Press Ctrl+C to stop.\n")
    subprocess.run([
        sys.executable, "-m", "datasette", "serve",
        db_path,
        "--host", host,
        "--port", str(port),
        "--open",
    ])


if __name__ == "__main__":
    cli()
