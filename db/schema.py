from db.connection import get_db

TABLES = [
    # ICP profiles - parsed from ICP_table.MD
    """
    CREATE TABLE IF NOT EXISTS icp_profiles (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        categoria       TEXT NOT NULL,
        industria       TEXT NOT NULL,
        sub_industria   TEXT NOT NULL UNIQUE,
        keywords        TEXT NOT NULL,
        created_at      TEXT DEFAULT (datetime('now')),
        updated_at      TEXT DEFAULT (datetime('now'))
    )
    """,

    # Leads - core business data from Google Maps
    """
    CREATE TABLE IF NOT EXISTS leads (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        place_id            TEXT NOT NULL UNIQUE,
        display_name        TEXT,
        formatted_address   TEXT,
        latitude            REAL,
        longitude           REAL,
        national_phone      TEXT,
        international_phone TEXT,
        website_uri         TEXT,
        google_maps_uri     TEXT,
        rating              REAL,
        user_rating_count   INTEGER,
        business_status     TEXT,
        primary_type        TEXT,
        types               TEXT,
        enrichment_status   TEXT DEFAULT 'pending',
        enrichment_date     TEXT,
        raw_score           REAL,
        tier                TEXT,
        score_date          TEXT,
        first_seen          TEXT DEFAULT (datetime('now')),
        last_updated        TEXT DEFAULT (datetime('now')),
        notes               TEXT
    )
    """,

    # Lead sources - which keyword/sub-industry found each lead
    """
    CREATE TABLE IF NOT EXISTS lead_sources (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id         INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
        icp_profile_id  INTEGER NOT NULL REFERENCES icp_profiles(id),
        keyword         TEXT NOT NULL,
        search_id       INTEGER REFERENCES search_history(id),
        created_at      TEXT DEFAULT (datetime('now')),
        UNIQUE(lead_id, keyword)
    )
    """,

    # Search history - tracks every API query executed
    """
    CREATE TABLE IF NOT EXISTS search_history (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        icp_profile_id  INTEGER NOT NULL REFERENCES icp_profiles(id),
        keyword         TEXT NOT NULL,
        location_query  TEXT NOT NULL,
        location_lat    REAL,
        location_lon    REAL,
        location_radius REAL,
        status          TEXT DEFAULT 'pending',
        results_count   INTEGER DEFAULT 0,
        pages_fetched   INTEGER DEFAULT 0,
        error_message   TEXT,
        executed_at     TEXT DEFAULT (datetime('now')),
        UNIQUE(keyword, location_query)
    )
    """,

    # Enrichment data - website enrichment results
    """
    CREATE TABLE IF NOT EXISTS enrichment_data (
        id                      INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id                 INTEGER NOT NULL UNIQUE REFERENCES leads(id) ON DELETE CASCADE,
        company_description     TEXT,
        services_offered        TEXT,
        industries_served       TEXT,
        employee_estimate       TEXT,
        year_founded            TEXT,
        email_addresses         TEXT,
        social_media            TEXT,
        has_ecommerce           BOOLEAN DEFAULT 0,
        has_blog                BOOLEAN DEFAULT 0,
        has_contact_form        BOOLEAN DEFAULT 0,
        language                TEXT,
        technology_signals      TEXT,
        pain_point_indicators   TEXT,
        website_quality         TEXT,
        last_updated_estimate   TEXT,
        extraction_confidence   TEXT,
        raw_notes               TEXT,
        extracted_at            TEXT DEFAULT (datetime('now'))
    )
    """,

    # Export history
    """
    CREATE TABLE IF NOT EXISTS export_history (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        filename        TEXT NOT NULL,
        filter_criteria TEXT,
        lead_count      INTEGER NOT NULL,
        exported_at     TEXT DEFAULT (datetime('now'))
    )
    """,
]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_leads_place_id ON leads(place_id)",
    "CREATE INDEX IF NOT EXISTS idx_leads_tier ON leads(tier)",
    "CREATE INDEX IF NOT EXISTS idx_leads_enrichment_status ON leads(enrichment_status)",
    "CREATE INDEX IF NOT EXISTS idx_leads_business_status ON leads(business_status)",
    "CREATE INDEX IF NOT EXISTS idx_lead_sources_lead_id ON lead_sources(lead_id)",
    "CREATE INDEX IF NOT EXISTS idx_lead_sources_icp_id ON lead_sources(icp_profile_id)",
    "CREATE INDEX IF NOT EXISTS idx_search_history_keyword ON search_history(keyword)",
    "CREATE INDEX IF NOT EXISTS idx_search_history_status ON search_history(status)",
]


def create_tables():
    """Create all tables and indexes."""
    with get_db() as conn:
        for table_sql in TABLES:
            conn.execute(table_sql)
        for index_sql in INDEXES:
            conn.execute(index_sql)


def drop_tables():
    """Drop all tables (for --force reset)."""
    table_names = [
        "export_history",
        "enrichment_data",
        "lead_sources",
        "search_history",
        "leads",
        "icp_profiles",
    ]
    with get_db() as conn:
        for table in table_names:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
