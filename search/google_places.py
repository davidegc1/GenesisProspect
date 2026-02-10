import sys
import click
from config import PLACES_API_URL, FIELD_MASK, DEFAULT_MAX_PAGES, get_api_key
from search.rate_limiter import RateLimiter
from db.queries import (
    insert_lead,
    insert_lead_source,
    insert_search_history,
    get_completed_searches,
)


def parse_place(place):
    """Extract lead fields from a Places API response place object."""
    display_name = place.get("displayName", {})
    if isinstance(display_name, dict):
        display_name = display_name.get("text", "")

    location = place.get("location", {})

    return {
        "place_id": place.get("id", ""),
        "display_name": display_name,
        "formatted_address": place.get("formattedAddress", ""),
        "latitude": location.get("latitude"),
        "longitude": location.get("longitude"),
        "national_phone": place.get("nationalPhoneNumber"),
        "international_phone": place.get("internationalPhoneNumber"),
        "website_uri": place.get("websiteUri"),
        "google_maps_uri": place.get("googleMapsUri"),
        "rating": place.get("rating"),
        "user_rating_count": place.get("userRatingCount"),
        "business_status": place.get("businessStatus"),
        "primary_type": place.get("primaryType"),
        "types": place.get("types", []),
    }


def execute_search(queries, max_pages=DEFAULT_MAX_PAGES, delay=1.0,
                    dry_run=False, resume=False):
    """Execute Google Places Text Search for a list of queries.

    Args:
        queries: List of query dicts from query_builder.build_search_queries()
        max_pages: Maximum pagination pages per query (1-3)
        delay: Seconds between API calls
        dry_run: If True, only show what would be executed
        resume: If True, skip queries already in search_history
    """
    api_key = get_api_key()
    if not api_key and not dry_run:
        raise click.ClickException(
            "GOOGLE_API_KEY not set. Add it to .env or set the environment variable."
        )

    # Get already-completed searches for resume mode
    completed = get_completed_searches() if resume else set()

    # Filter queries if resuming
    if resume:
        original_count = len(queries)
        queries = [
            q for q in queries
            if (q["keyword"], q["location_query"]) not in completed
        ]
        skipped = original_count - len(queries)
        if skipped > 0:
            click.echo(f"Resuming: skipping {skipped} already-completed searches")

    if dry_run:
        _show_dry_run(queries)
        return

    if not queries:
        click.echo("No queries to execute.")
        return

    rate_limiter = RateLimiter(delay=delay)
    total_leads_new = 0
    total_leads_existing = 0
    total_api_calls = 0
    failures = []

    total = len(queries)
    for idx, query in enumerate(queries, 1):
        profile = query["icp_profile"]
        keyword = query["keyword"]
        location_query = query["location_query"]
        sub = profile["sub_industria"]

        # Real-time progress line
        click.echo(
            f"  [{idx}/{total}] \"{keyword}\" ({sub})...",
            nl=False,
        )

        try:
            new, existing, pages = _execute_single_search(
                api_key=api_key,
                query=query,
                rate_limiter=rate_limiter,
                max_pages=max_pages,
            )
            total_leads_new += new
            total_leads_existing += existing
            total_api_calls += pages

            insert_search_history(
                icp_profile_id=profile["id"],
                keyword=keyword,
                location_query=location_query,
                location_lat=query["request_body"]["locationBias"]["circle"]["center"]["latitude"],
                location_lon=query["request_body"]["locationBias"]["circle"]["center"]["longitude"],
                location_radius=query["request_body"]["locationBias"]["circle"]["radius"],
                status="completed",
                results_count=new + existing,
                pages_fetched=pages,
            )

            click.echo(f" {new} new, {existing} known ({pages} pg)")

        except Exception as e:
            error_msg = _extract_error_message(e)
            insert_search_history(
                icp_profile_id=profile["id"],
                keyword=keyword,
                location_query=location_query,
                location_lat=query["request_body"]["locationBias"]["circle"]["center"]["latitude"],
                location_lon=query["request_body"]["locationBias"]["circle"]["center"]["longitude"],
                location_radius=query["request_body"]["locationBias"]["circle"]["radius"],
                status="failed",
                error_message=error_msg,
            )
            failures.append({"keyword": keyword, "sub": sub, "error": error_msg})
            click.echo(f" FAILED: {error_msg}")

    # Summary
    click.echo(f"\n{'='*50}")
    click.echo(f"Search complete:")
    click.echo(f"  Queries run:    {total}")
    click.echo(f"  API calls:      {total_api_calls}")
    click.echo(f"  New leads:      {total_leads_new}")
    click.echo(f"  Already known:  {total_leads_existing}")
    est_cost = total_api_calls * 0.040
    click.echo(f"  Est. cost:      ~${est_cost:.2f}")

    if failures:
        click.echo(f"\n  Failures: {len(failures)}")
        for f in failures:
            click.echo(f"    - \"{f['keyword']}\" ({f['sub']}): {f['error']}")
        click.echo(f"\n  Tip: re-run with --resume to retry failed searches")


def _extract_error_message(e):
    """Extract a readable error message from an exception."""
    # Try to get API error detail from response body
    if hasattr(e, 'response') and e.response is not None:
        try:
            body = e.response.json()
            error = body.get("error", {})
            msg = error.get("message", "")
            status = error.get("status", "")
            if msg:
                return f"{status}: {msg}" if status else msg
        except Exception:
            pass
    return str(e)[:200]


def _execute_single_search(api_key, query, rate_limiter, max_pages):
    """Execute a single search query with pagination.

    Returns (new_leads_count, existing_leads_count, pages_fetched).
    """
    profile = query["icp_profile"]
    keyword = query["keyword"]
    request_body = dict(query["request_body"])

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }

    new_count = 0
    existing_count = 0
    pages_fetched = 0

    for page in range(max_pages):
        response = rate_limiter.request_with_retry(
            "POST", PLACES_API_URL, headers=headers, json=request_body
        )

        # Handle non-200 responses that weren't caught by rate_limiter
        if response.status_code != 200:
            try:
                body = response.json()
                error_msg = body.get("error", {}).get("message", f"HTTP {response.status_code}")
            except Exception:
                error_msg = f"HTTP {response.status_code}"
            raise RuntimeError(error_msg)

        data = response.json()
        places = data.get("places", [])
        pages_fetched += 1

        if not places:
            break

        for place in places:
            parsed = parse_place(place)
            if not parsed["place_id"]:
                continue

            lead_id, is_new = insert_lead(**parsed)
            if lead_id is not None:
                insert_lead_source(
                    lead_id=lead_id,
                    icp_profile_id=profile["id"],
                    keyword=keyword,
                )
                if is_new:
                    new_count += 1
                else:
                    existing_count += 1

        # Check for next page
        next_page_token = data.get("nextPageToken")
        if not next_page_token:
            break
        request_body["pageToken"] = next_page_token

    return new_count, existing_count, pages_fetched


def _show_dry_run(queries):
    """Show what would be executed without making API calls."""
    click.echo(f"\n=== DRY RUN ===\n")
    click.echo(f"Total queries to execute: {len(queries)}")

    # Group by sub-industry
    by_sub = {}
    for q in queries:
        sub = q["icp_profile"]["sub_industria"]
        if sub not in by_sub:
            by_sub[sub] = []
        by_sub[sub].append(q["keyword"])

    click.echo(f"Sub-industries: {len(by_sub)}\n")
    for sub, keywords in sorted(by_sub.items()):
        click.echo(f"  {sub} ({len(keywords)} keywords):")
        for kw in keywords:
            click.echo(f"    - \"{kw} {queries[0]['location_query']}\"")

    # Cost estimate
    # Assuming ~50% of queries will have a 2nd page, ~20% a 3rd page
    est_pagination = int(len(queries) * 0.5) + int(len(queries) * 0.2)
    total_calls = len(queries) + est_pagination
    est_cost = total_calls * 0.040  # Enterprise tier: ~$0.04 per call

    click.echo(f"\n--- Cost Estimate ---")
    click.echo(f"  Initial queries:  {len(queries)}")
    click.echo(f"  Est. pagination:  ~{est_pagination}")
    click.echo(f"  Total API calls:  ~{total_calls}")
    click.echo(f"  Est. cost:        ~${est_cost:.2f}")
    click.echo(f"\n  (Estimate assumes 50% of queries have 2 pages, 20% have 3 pages)")
