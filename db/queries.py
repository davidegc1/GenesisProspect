import json
from db.connection import get_db


# --- ICP Profiles ---

def upsert_icp_profile(categoria, industria, sub_industria, keywords):
    """Insert or update an ICP profile."""
    keywords_str = ", ".join(keywords) if isinstance(keywords, list) else keywords
    with get_db() as conn:
        conn.execute("""
            INSERT INTO icp_profiles (categoria, industria, sub_industria, keywords)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(sub_industria) DO UPDATE SET
                categoria = excluded.categoria,
                industria = excluded.industria,
                keywords = excluded.keywords,
                updated_at = datetime('now')
        """, (categoria, industria, sub_industria, keywords_str))


def get_all_icp_profiles():
    """Get all ICP profiles."""
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM icp_profiles ORDER BY categoria, industria, sub_industria"
        ).fetchall()


def get_icp_profiles_by_category(category):
    """Get ICP profiles filtered by category."""
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM icp_profiles WHERE categoria = ? ORDER BY industria, sub_industria",
            (category,)
        ).fetchall()


def get_icp_profile_by_sub_industry(sub_industria):
    """Get a single ICP profile by sub-industry name (partial match)."""
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM icp_profiles WHERE sub_industria LIKE ?",
            (f"%{sub_industria}%",)
        ).fetchall()


def get_icp_profile_count():
    """Get total count of ICP profiles."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM icp_profiles").fetchone()
        return row["cnt"]


def get_total_keywords():
    """Get total number of keywords across all profiles."""
    with get_db() as conn:
        rows = conn.execute("SELECT keywords FROM icp_profiles").fetchall()
        total = 0
        for row in rows:
            total += len([k.strip() for k in row["keywords"].split(",") if k.strip()])
        return total


# --- Leads ---

def insert_lead(place_id, display_name, formatted_address, latitude, longitude,
                national_phone, international_phone, website_uri, google_maps_uri,
                rating, user_rating_count, business_status, primary_type, types):
    """Insert a new lead. Returns (lead_id, is_new)."""
    types_json = json.dumps(types) if isinstance(types, list) else types
    with get_db() as conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO leads (
                place_id, display_name, formatted_address, latitude, longitude,
                national_phone, international_phone, website_uri, google_maps_uri,
                rating, user_rating_count, business_status, primary_type, types
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (place_id, display_name, formatted_address, latitude, longitude,
              national_phone, international_phone, website_uri, google_maps_uri,
              rating, user_rating_count, business_status, primary_type, types_json))
        if cursor.rowcount > 0:
            return cursor.lastrowid, True
        # Already exists - return existing id
        row = conn.execute("SELECT id FROM leads WHERE place_id = ?", (place_id,)).fetchone()
        return (row["id"] if row else None), False


def insert_lead_source(lead_id, icp_profile_id, keyword, search_id=None):
    """Link a lead to the keyword/sub-industry that found it."""
    with get_db() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO lead_sources (lead_id, icp_profile_id, keyword, search_id)
            VALUES (?, ?, ?, ?)
        """, (lead_id, icp_profile_id, keyword, search_id))


def get_lead_count():
    """Get total number of leads."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM leads").fetchone()
        return row["cnt"]


def get_leads_with_website_count():
    """Count leads that have a website."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM leads WHERE website_uri IS NOT NULL AND website_uri != ''"
        ).fetchone()
        return row["cnt"]


def get_leads_with_phone_count():
    """Count leads that have a phone number."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM leads WHERE national_phone IS NOT NULL OR international_phone IS NOT NULL"
        ).fetchone()
        return row["cnt"]


def get_enriched_count():
    """Count leads that have been enriched."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM leads WHERE enrichment_status = 'completed'"
        ).fetchone()
        return row["cnt"]


def get_tier_distribution():
    """Get count of leads per tier."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT
                COALESCE(tier, 'Unscored') as tier,
                COUNT(*) as cnt
            FROM leads
            GROUP BY COALESCE(tier, 'Unscored')
            ORDER BY
                CASE COALESCE(tier, 'Unscored')
                    WHEN 'Hot' THEN 1
                    WHEN 'Warm' THEN 2
                    WHEN 'Cold' THEN 3
                    WHEN 'Unqualified' THEN 4
                    WHEN 'Unscored' THEN 5
                END
        """).fetchall()
        return {row["tier"]: row["cnt"] for row in rows}


# --- Search History ---

def get_search_progress():
    """Get search progress statistics."""
    with get_db() as conn:
        completed = conn.execute(
            "SELECT COUNT(*) as cnt FROM search_history WHERE status = 'completed'"
        ).fetchone()
        failed = conn.execute(
            "SELECT COUNT(*) as cnt FROM search_history WHERE status = 'failed'"
        ).fetchone()
        total_api_calls = conn.execute(
            "SELECT COALESCE(SUM(pages_fetched), 0) as total FROM search_history WHERE status = 'completed'"
        ).fetchone()
        return {
            "completed": completed["cnt"],
            "failed": failed["cnt"],
            "total_api_calls": total_api_calls["total"],
            "est_cost": total_api_calls["total"] * 0.040,
        }


def get_completed_searches():
    """Get set of (keyword, location) pairs already searched."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT keyword, location_query FROM search_history WHERE status = 'completed'"
        ).fetchall()
        return {(row["keyword"], row["location_query"]) for row in rows}


def insert_search_history(icp_profile_id, keyword, location_query,
                          location_lat, location_lon, location_radius,
                          status="pending", results_count=0, pages_fetched=0,
                          error_message=None):
    """Record a search query in history."""
    with get_db() as conn:
        cursor = conn.execute("""
            INSERT OR REPLACE INTO search_history (
                icp_profile_id, keyword, location_query,
                location_lat, location_lon, location_radius,
                status, results_count, pages_fetched, error_message,
                executed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """, (icp_profile_id, keyword, location_query,
              location_lat, location_lon, location_radius,
              status, results_count, pages_fetched, error_message))
        return cursor.lastrowid
