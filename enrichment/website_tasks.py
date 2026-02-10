"""Generate enrichment task lists for Claude browser MCP."""

from datetime import datetime
from db.connection import get_db
from enrichment.extraction_prompt import (
    ENRICHMENT_HEADER,
    LEAD_TEMPLATE,
    ENRICHMENT_FOOTER,
)


def get_unenriched_leads(limit=10, has_website=True, tier=None):
    """Fetch leads that need enrichment.

    Args:
        limit: Maximum leads to return
        has_website: Only include leads with a website URL
        tier: Only include leads in this tier

    Returns:
        List of lead rows with joined source info.
    """
    query = """
        SELECT
            l.*,
            GROUP_CONCAT(DISTINCT ip.sub_industria) as sub_industries
        FROM leads l
        LEFT JOIN lead_sources ls ON l.id = ls.lead_id
        LEFT JOIN icp_profiles ip ON ls.icp_profile_id = ip.id
        WHERE l.enrichment_status = 'pending'
    """
    params = []

    if has_website:
        query += " AND l.website_uri IS NOT NULL AND l.website_uri != ''"

    if tier:
        query += " AND l.tier = ?"
        params.append(tier)

    query += " GROUP BY l.id ORDER BY l.raw_score DESC NULLS LAST LIMIT ?"
    params.append(limit)

    with get_db() as conn:
        return conn.execute(query, params).fetchall()


def generate_enrichment_prompt(leads):
    """Generate a formatted enrichment prompt for Claude browser.

    Args:
        leads: List of lead rows from get_unenriched_leads()

    Returns:
        (batch_id, prompt_text) tuple
    """
    batch_id = f"enrich_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # Header
    prompt = ENRICHMENT_HEADER.format(count=len(leads), batch_id=batch_id)

    # Individual leads
    for i, lead in enumerate(leads, 1):
        rating_str = f"{lead['rating']}" if lead['rating'] else "N/A"
        review_str = f"{lead['user_rating_count']}" if lead['user_rating_count'] else "0"
        phone_str = lead['national_phone'] or lead['international_phone'] or "N/A"

        prompt += LEAD_TEMPLATE.format(
            index=i,
            total=len(leads),
            lead_id=lead['id'],
            display_name=lead['display_name'] or "Unknown",
            website_uri=lead['website_uri'],
            sub_industries=lead['sub_industries'] or "N/A",
            rating=rating_str,
            review_count=review_str,
            phone=phone_str,
            address=lead['formatted_address'] or "N/A",
        )

    # Footer with JSON template
    prompt += ENRICHMENT_FOOTER.format(batch_id=batch_id)

    return batch_id, prompt


def mark_leads_in_progress(lead_ids):
    """Mark leads as enrichment in_progress."""
    with get_db() as conn:
        for lead_id in lead_ids:
            conn.execute(
                "UPDATE leads SET enrichment_status = 'in_progress' WHERE id = ?",
                (lead_id,)
            )
