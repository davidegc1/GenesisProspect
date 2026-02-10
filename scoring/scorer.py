"""Lead scoring engine - weighted point system."""

import json
from db.connection import get_db
from scoring.tiers import assign_tier


# Score components and their point values
# Max base score: 100

def compute_base_score(lead, enrichment=None):
    """Compute the base score for a lead.

    Args:
        lead: sqlite3.Row from the leads table
        enrichment: sqlite3.Row from enrichment_data table (or None)

    Returns:
        float: base score between 0 and 100
    """
    score = 0

    # Has website (+20)
    if lead["website_uri"]:
        score += 20

    # Has phone (+10)
    if lead["national_phone"] or lead["international_phone"]:
        score += 10

    # Rating quality
    rating = lead["rating"]
    if rating is not None:
        if rating >= 4.0:
            score += 10
        elif rating >= 3.0:
            score += 5

    # Review volume (additive tiers)
    review_count = lead["user_rating_count"] or 0
    if review_count >= 100:
        score += 5  # bonus on top of 50+ and 10+
    if review_count >= 50:
        score += 10
    if review_count >= 10:
        score += 5

    # Business operational (+10)
    if lead["business_status"] == "OPERATIONAL":
        score += 10

    # Enrichment-based scoring
    if enrichment:
        # Has email (+15)
        emails = enrichment["email_addresses"]
        if emails:
            try:
                email_list = json.loads(emails) if isinstance(emails, str) else emails
                if email_list and len(email_list) > 0:
                    score += 15
            except (json.JSONDecodeError, TypeError):
                if emails:  # non-empty string
                    score += 15

        # Enrichment completed (+5)
        score += 5

        # Professional website quality (+5)
        if enrichment["website_quality"] == "professional":
            score += 5

        # Has contact form (+3)
        if enrichment["has_contact_form"]:
            score += 3

        # Technology signals present (+2)
        tech = enrichment["technology_signals"]
        if tech:
            try:
                tech_list = json.loads(tech) if isinstance(tech, str) else tech
                if tech_list and len(tech_list) > 0:
                    score += 2
            except (json.JSONDecodeError, TypeError):
                if tech:
                    score += 2

    return min(100, score)


def score_all_leads(rescore=False):
    """Score all leads in the database.

    Args:
        rescore: If True, rescore all leads including previously scored ones.
                 If False, only score leads without a score.

    Returns:
        dict with scoring statistics.
    """
    stats = {"scored": 0, "hot": 0, "warm": 0, "cold": 0, "unqualified": 0}

    with get_db() as conn:
        # Select leads to score
        if rescore:
            leads = conn.execute("SELECT * FROM leads").fetchall()
        else:
            leads = conn.execute(
                "SELECT * FROM leads WHERE raw_score IS NULL"
            ).fetchall()

        for lead in leads:
            # Get enrichment data if available
            enrichment = conn.execute(
                "SELECT * FROM enrichment_data WHERE lead_id = ?",
                (lead["id"],)
            ).fetchone()

            base_score = compute_base_score(lead, enrichment)
            tier = assign_tier(base_score)

            conn.execute("""
                UPDATE leads
                SET raw_score = ?, tier = ?, score_date = datetime('now')
                WHERE id = ?
            """, (base_score, tier, lead["id"]))

            stats["scored"] += 1
            stats[tier.lower()] += 1

    return stats
