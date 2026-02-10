"""CSV/JSON export with filtering."""

import csv
import json
from datetime import datetime
from pathlib import Path

from db.connection import get_db
from config import EXPORTS_DIR


def export_leads(tier=None, min_score=None, enriched_only=False,
                 category=None, output=None, fmt="csv"):
    """Export leads to CSV or JSON.

    Args:
        tier: Filter by tier (Hot/Warm/Cold/Unqualified)
        min_score: Minimum raw score to include
        enriched_only: Only export leads with completed enrichment
        category: Filter by ICP category
        output: Output file path (auto-generated if None)
        fmt: 'csv' or 'json'

    Returns:
        (filepath, lead_count) tuple
    """
    # Build query with filters
    query = """
        SELECT DISTINCT
            l.id,
            l.place_id,
            l.display_name,
            l.formatted_address,
            l.latitude,
            l.longitude,
            l.national_phone,
            l.international_phone,
            l.website_uri,
            l.google_maps_uri,
            l.rating,
            l.user_rating_count,
            l.business_status,
            l.primary_type,
            l.enrichment_status,
            l.raw_score,
            l.tier,
            l.first_seen,
            -- Enrichment fields
            e.company_description,
            e.services_offered,
            e.email_addresses,
            e.social_media,
            e.has_ecommerce,
            e.has_blog,
            e.has_contact_form,
            e.website_quality,
            e.technology_signals,
            e.pain_point_indicators,
            -- Source info
            GROUP_CONCAT(DISTINCT ls.keyword) as found_by_keywords,
            GROUP_CONCAT(DISTINCT ip.sub_industria) as found_in_sub_industries,
            GROUP_CONCAT(DISTINCT ip.categoria) as found_in_categories
        FROM leads l
        LEFT JOIN enrichment_data e ON l.id = e.lead_id
        LEFT JOIN lead_sources ls ON l.id = ls.lead_id
        LEFT JOIN icp_profiles ip ON ls.icp_profile_id = ip.id
    """

    conditions = []
    params = []

    if tier:
        conditions.append("l.tier = ?")
        params.append(tier)

    if min_score is not None:
        conditions.append("l.raw_score >= ?")
        params.append(min_score)

    if enriched_only:
        conditions.append("l.enrichment_status = 'completed'")

    if category:
        conditions.append("ip.categoria = ?")
        params.append(category)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " GROUP BY l.id ORDER BY l.raw_score DESC NULLS LAST"

    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()

    if not rows:
        return None, 0

    # Determine output path
    if output is None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = "json" if fmt == "json" else "csv"
        output = EXPORTS_DIR / f"leads_{timestamp}.{ext}"
    else:
        output = Path(output)

    # Column names from the query
    columns = [desc[0] for desc in rows[0].keys()] if rows else []
    columns = list(dict.fromkeys(rows[0].keys())) if rows else []

    if fmt == "json":
        data = [dict(row) for row in rows]
        output.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    else:
        with open(output, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            for row in rows:
                writer.writerow([row[col] for col in columns])

    # Record export in history
    filter_info = json.dumps({
        "tier": tier, "min_score": min_score,
        "enriched_only": enriched_only, "category": category,
    })
    with get_db() as conn:
        conn.execute("""
            INSERT INTO export_history (filename, filter_criteria, lead_count)
            VALUES (?, ?, ?)
        """, (str(output), filter_info, len(rows)))

    return str(output), len(rows)
