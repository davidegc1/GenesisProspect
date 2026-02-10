# Prospect — B2B Sales Prospecting CLI

Automated lead generation pipeline for B2B sales. Searches Google Maps for businesses matching your Ideal Customer Profile (ICP), stores them in a local database, enriches leads with website intelligence via Claude's browser, scores and qualifies them, and exports results for outreach.

Built for prospecting SMBs in the Monterrey Metropolitan Area. Configurable for any geography.

---

## Architecture

```
ICP_table.MD ──> Google Places API ──> SQLite DB ──> Claude Browser Enrichment ──> Scoring ──> CSV/JSON Export
                     (search)           (store)          (enrich)                   (score)      (export)
```

**Data flow in practice:**

1. `prospect init` — Parses the ICP Markdown table into the database
2. `prospect search` — Queries Google Places API for each keyword, stores deduplicated leads
3. `prospect enrich` — Generates a prompt for Claude's browser to visit lead websites; imports results back
4. `prospect score` — Scores leads on a 0–100 scale and assigns tiers (Hot/Warm/Cold/Unqualified)
5. `prospect export` — Exports filtered leads to CSV or JSON
6. `prospect view` — Opens a web dashboard (Datasette) to explore and filter the database visually

---

## Quick Start

```bash
# 1. Set up your API key
cp .env.example .env
# Edit .env and add your Google API key (Places API New enabled)

# 2. Initialize the database
python3 prospect.py init

# 3. Preview what a search would do (no API calls)
python3 prospect.py search --all --dry-run

# 4. Search one sub-industry
python3 prospect.py search --sub-industry "Fabricación metálica"

# 5. Check progress
python3 prospect.py status

# 6. Export Hot and Warm leads
python3 prospect.py export --tier Hot
python3 prospect.py export --tier Warm
```

---

## Prerequisites

- **Python 3.10+**
- **Google Cloud project** with the **Places API (New)** enabled
- An **API key** from Google Cloud Console (APIs & Services > Credentials)
- Google provides a **$200/month free credit** — the full 329-keyword search costs ~$23

**Install dependencies:**

```bash
pip install -r requirements.txt
```

Dependencies: `click`, `requests`, `pydantic`, `python-dotenv`, `tabulate`

---

## Commands

### `prospect init`

Creates the SQLite database and loads ICP profiles from `ICP_table.MD`.

```bash
python3 prospect.py init                          # First-time setup
python3 prospect.py init --force                   # Drop everything and start fresh
python3 prospect.py init --icp-path /path/to.md    # Custom ICP table location
```

### `prospect icp`

Lists ICP profiles loaded in the database.

```bash
python3 prospect.py icp                            # Table view with keyword counts
python3 prospect.py icp --category Industrial      # Filter by category
python3 prospect.py icp -v                         # Verbose: show all keywords
```

### `prospect search`

Searches Google Maps for businesses using ICP keywords. Auto-scores new leads after each search.

```bash
# Search one sub-industry (all its keywords)
python3 prospect.py search --sub-industry "Fabricación metálica"

# Search all sub-industries in a category
python3 prospect.py search --category Industrial

# Search everything
python3 prospect.py search --all

# Preview queries and cost estimate without calling the API
python3 prospect.py search --all --dry-run

# Resume an interrupted search (skips completed keywords)
python3 prospect.py search --all --resume

# Custom location
python3 prospect.py search --sub-industry "HVAC" --location "Guadalajara, Jalisco, Mexico" --lat 20.6597 --lon -103.3496
```

**Options:**

| Flag | Default | Description |
|---|---|---|
| `--sub-industry` | — | Search by sub-industry name (partial match) |
| `--category` | — | `Industrial`, `Commercial`, or `Construction` |
| `--all` | — | Search all 41 sub-industries |
| `--location` | Monterrey, Nuevo Leon, Mexico | Location string appended to queries |
| `--lat` / `--lon` | 25.6866 / -100.3161 | Center coordinates for location bias |
| `--radius` | 30000 | Search radius in meters |
| `--max-pages` | 3 | Pagination pages per keyword (1–3, max 60 results) |
| `--delay` | 1.0 | Seconds between API calls |
| `--dry-run` | — | Show planned queries, no API calls |
| `--resume` | — | Skip already-completed searches |

### `prospect enrich`

Two modes: (1) generate a prompt for Claude's browser MCP, or (2) import enrichment results.

**Generate enrichment prompt:**

```bash
# Top 10 unenriched leads with websites
python3 prospect.py enrich --limit 10 --has-website

# Only Warm-tier leads
python3 prospect.py enrich --tier Warm --limit 5

# Mark leads as in-progress in the database
python3 prospect.py enrich --limit 10 --has-website --mark-in-progress
```

This prints a structured prompt to the terminal. Copy it into a Claude conversation with browser MCP access. Claude visits each website, extracts business intelligence, and outputs JSON.

**Import enrichment results:**

```bash
python3 prospect.py enrich --import-results enrichment_batch_001.json
```

This validates the JSON, inserts enrichment data into the database, and auto-rescores all leads.

**Enrichment workflow step by step:**

1. Run `prospect enrich --limit 10 --has-website --mark-in-progress`
2. Copy the printed prompt
3. Paste into a Claude conversation that has Chrome browser MCP
4. Claude visits each website, extracts data, outputs JSON
5. Save the JSON output to a file (e.g., `batch_001.json`)
6. Run `prospect enrich --import-results batch_001.json`
7. Leads are enriched, auto-rescored, and may move to a higher tier

### `prospect score`

Runs the scoring engine on all unscored leads. Typically you don't need to run this manually — it auto-runs after `search` and `enrich --import-results`.

```bash
python3 prospect.py score                          # Score unscored leads only
python3 prospect.py score --rescore                # Rescore everything
```

### `prospect export`

Exports leads to CSV or JSON with filters.

```bash
python3 prospect.py export                                    # All leads to CSV
python3 prospect.py export --tier Hot                         # Only Hot leads
python3 prospect.py export --tier Warm --enriched-only        # Enriched Warm leads
python3 prospect.py export --min-score 60                     # Score >= 60
python3 prospect.py export --category Industrial              # From Industrial sub-industries
python3 prospect.py export --format json --output leads.json  # JSON format
```

Output files go to `data/exports/` by default (timestamped).

### `prospect status`

Shows database statistics, search progress, tier distribution, and API cost tracking.

```bash
python3 prospect.py status                         # Summary view
python3 prospect.py status --detailed              # Per-category breakdown
```

**Example output:**

```
=== Prospect Database Status ===

ICP Profiles:       41
Total Keywords:     329

Total Leads:        159
  With website:     98 (62%)
  With phone:       139 (87%)
  Enriched:         2 (1%)

Tier Distribution:
  Hot             2
  Warm            7
  Cold            91
  Unqualified     59

Search Progress:    17/329 keywords (5%)
  API calls made:   17
  Est. cost so far: ~$0.68
```

### `prospect view`

Opens the database in [Datasette](https://datasette.io/) — a web UI for exploring, filtering, and faceting your leads. No configuration needed.

```bash
python3 prospect.py view                           # Opens at http://127.0.0.1:8001
python3 prospect.py view --port 9000               # Custom port
```

The browser opens automatically. From there you can:
- Browse any table (leads, enrichment_data, search_history, etc.)
- Filter by column values (click any cell to add a filter)
- Facet by tier, category, business status, enrichment status
- Run custom SQL queries directly
- Export any filtered view to CSV or JSON

Press `Ctrl+C` in the terminal to stop.

---

## Project Structure

```
prospect/
├── prospect.py              # CLI entry point (8 commands)
├── config.py                # API URLs, default coordinates, field masks
├── requirements.txt         # Python dependencies
├── .env                     # GOOGLE_API_KEY (gitignored)
├── .env.example             # Template for .env
├── .gitignore
│
├── db/
│   ├── connection.py        # SQLite connection manager (WAL mode)
│   ├── schema.py            # 6 tables, 8 indexes
│   └── queries.py           # All SQL operations as named functions
│
├── icp/
│   ├── models.py            # Pydantic model: ICPProfile
│   └── parser.py            # Parses ICP_table.MD (pipe-delimited Markdown)
│
├── search/
│   ├── google_places.py     # Places API (New) client with pagination
│   ├── query_builder.py     # Builds keyword + location query pairs
│   └── rate_limiter.py      # Request throttling, exponential backoff
│
├── enrichment/
│   ├── extraction_prompt.py # Prompt templates for Claude browser
│   ├── website_tasks.py     # Generates enrichment batches
│   └── enrichment_parser.py # Validates and imports enrichment JSON
│
├── scoring/
│   ├── scorer.py            # Weighted scoring engine (0–100)
│   └── tiers.py             # Tier classification thresholds
│
├── export/
│   └── csv_exporter.py      # CSV/JSON export with filters and joins
│
└── data/
    ├── prospect.db           # SQLite database (gitignored)
    └── exports/              # CSV/JSON export files
```

---

## Database Schema

6 tables in SQLite (`data/prospect.db`):

| Table | Purpose | Key |
|---|---|---|
| `icp_profiles` | Parsed ICP table (categories, industries, keywords) | `sub_industria` UNIQUE |
| `leads` | Core business data from Google Maps | `place_id` UNIQUE |
| `lead_sources` | Which keyword/sub-industry found each lead | `(lead_id, keyword)` UNIQUE |
| `search_history` | Every API query executed (for resume/cost tracking) | `(keyword, location_query)` UNIQUE |
| `enrichment_data` | Website enrichment results from Claude browser | `lead_id` UNIQUE |
| `export_history` | Audit trail of exports | — |

**Deduplication**: The `leads` table uses Google Place ID as a unique key. The same business found by 5 different keywords creates 1 lead row and 5 `lead_sources` rows.

You can browse the database directly:

```bash
sqlite3 data/prospect.db "SELECT display_name, rating, tier FROM leads WHERE tier = 'Hot'"
```

Or install [Datasette](https://datasette.io/) for a web UI: `datasette data/prospect.db`

---

## Lead Scoring

Leads are scored on a **0–100 point scale** based on data completeness and quality signals.

### Score Components

| Signal | Points | Source |
|---|---|---|
| Has website | +20 | Google Maps |
| Has email address | +15 | Enrichment |
| Has phone number | +10 | Google Maps |
| Rating >= 4.0 | +10 | Google Maps |
| Rating >= 3.0 (but < 4.0) | +5 | Google Maps |
| Reviews >= 10 | +5 | Google Maps |
| Reviews >= 50 | +10 | Google Maps |
| Reviews >= 100 | +5 | Google Maps |
| Business status = OPERATIONAL | +10 | Google Maps |
| Enrichment completed | +5 | Enrichment |
| Professional website quality | +5 | Enrichment |
| Has contact form | +3 | Enrichment |
| Technology signals present | +2 | Enrichment |

Review volume points are additive (100+ reviews = 5 + 10 + 5 = 20 points).

### Tier Thresholds

| Tier | Score | Meaning |
|---|---|---|
| **Hot** | >= 80 | High priority outreach |
| **Warm** | >= 60 | Secondary outreach |
| **Cold** | >= 40 | Nurture list |
| **Unqualified** | < 40 | Archive |

Without enrichment, the maximum possible score is ~75 (website + phone + 4.0+ rating + 100+ reviews + operational). Enrichment can push leads into the Hot tier by adding email, quality, and contact form signals.

---

## Google Places API

**API used**: [Places API (New)](https://developers.google.com/maps/documentation/places/web-service/text-search) — `POST /v1/places:searchText`

**Field mask** (Enterprise tier, all needed fields in one call):
- `places.id`, `places.displayName`, `places.formattedAddress`, `places.location`
- `places.nationalPhoneNumber`, `places.internationalPhoneNumber`
- `places.websiteUri`, `places.googleMapsUri`
- `places.rating`, `places.userRatingCount`
- `places.businessStatus`, `places.primaryType`, `places.types`

**Query format**: `"{keyword} {location}"` with a `locationBias` circle centered on Monterrey (30km radius).

**Cost**: ~$0.04 per API call. The full ICP table (329 keywords with pagination) costs approximately **$23**, well within the $200/month free credit.

**Rate limiting**: 1-second delay between calls with exponential backoff on 429/5xx errors. Failed searches are recorded in `search_history` and retried with `--resume`.

---

## ICP Table Format

The ICP table (`ICP_table.MD`) is a pipe-delimited Markdown table:

```
| Categoria    | Industria              | Sub-industria                          | Keywords                                              | ICP Score |
| ------------ | ---------------------- | -------------------------------------- | ----------------------------------------------------- | --------- |
| Industrial   | Manufactura            | Fabricación metálica y maquinados CNC  | maquinados industriales, taller CNC, ...              | 5         |
```

- **41 sub-industries** across 3 categories (Industrial, Commercial, Construction)
- **329 total keywords** in Spanish
- The ICP Score column is present in the file but is not used by the system
- Keywords are comma-separated, 8 per sub-industry (one has 9)

To update the ICP table, edit the Markdown file and re-run `python3 prospect.py init` (existing data is preserved; profiles are upserted).

---

## Enrichment Data Fields

When Claude visits a lead's website, it extracts:

| Field | Type | Description |
|---|---|---|
| `company_description` | string | What the company does (1-2 sentences) |
| `services_offered` | JSON array | Services or products listed |
| `industries_served` | JSON array | Industries they serve |
| `employee_estimate` | string | Size estimate ("5-10", "10-50", "50-100", "100+") |
| `year_founded` | string | Year founded if mentioned |
| `email_addresses` | JSON array | Emails found on contact page |
| `social_media` | JSON object | LinkedIn, Facebook, Instagram, Twitter, YouTube, WhatsApp links |
| `has_ecommerce` | boolean | Has an online store |
| `has_blog` | boolean | Has a blog or news section |
| `has_contact_form` | boolean | Has a contact form |
| `language` | string | Primary website language ("es", "en") |
| `technology_signals` | JSON array | ERP, CRM, ISO certifications, software mentions |
| `pain_point_indicators` | JSON array | Manual processes, outdated tech, growth signals |
| `website_quality` | string | "professional", "basic", "outdated", or "broken" |
| `extraction_confidence` | string | "high", "medium", or "low" |

---

## Configuration

All defaults are in `config.py`:

| Setting | Default | Description |
|---|---|---|
| `DEFAULT_LAT` | 25.6866 | Monterrey center latitude |
| `DEFAULT_LON` | -100.3161 | Monterrey center longitude |
| `DEFAULT_RADIUS` | 30000.0 | Search radius in meters (30km) |
| `DEFAULT_LOCATION` | "Monterrey, Nuevo Leon, Mexico" | Location string for queries |
| `DEFAULT_PAGE_SIZE` | 20 | Results per API page |
| `DEFAULT_MAX_PAGES` | 3 | Max pages per keyword (60 results) |
| `DEFAULT_DELAY` | 1.0 | Seconds between API calls |
| `DEFAULT_ENRICHMENT_BATCH_SIZE` | 10 | Leads per enrichment batch |

To prospect a different city, pass `--location`, `--lat`, `--lon`, and `--radius` to the `search` command. No code changes needed.

---

## Typical Workflow

```bash
# Initial setup (once)
python3 prospect.py init

# Run searches by category or all at once
python3 prospect.py search --category Industrial
python3 prospect.py search --category Commercial
python3 prospect.py search --category Construction
# Or: python3 prospect.py search --all --resume

# Check progress
python3 prospect.py status

# Enrich top leads
python3 prospect.py enrich --limit 20 --has-website --mark-in-progress
# -> Copy prompt to Claude with browser MCP
# -> Save Claude's JSON output to a file
python3 prospect.py enrich --import-results batch_001.json

# Export for outreach
python3 prospect.py export --tier Hot
python3 prospect.py export --tier Warm
```

---

## Troubleshooting

**"GOOGLE_API_KEY not set"** — Create a `.env` file with `GOOGLE_API_KEY=your_key`. Make sure the Places API (New) is enabled in your Google Cloud project.

**"Database not found"** — Run `python3 prospect.py init` first.

**Search returns 0 results for a keyword** — The keyword may be too specific for the area. Check `search_history` in the database to see which keywords returned no results.

**Resume not working** — `--resume` skips searches marked as `completed` in `search_history`. Failed searches are retried. If you want to re-run a completed search, use `init --force` to reset everything, or delete the row from `search_history` directly.

**Enrichment JSON won't import** — The parser strips Markdown code fences automatically. Make sure the JSON has a `"results"` array with `"lead_id"` integers matching IDs in your database. Run `prospect export --format json` to see valid lead IDs.
