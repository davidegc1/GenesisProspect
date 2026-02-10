import os
from pathlib import Path

# Project paths
PROJECT_DIR = Path(__file__).parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = DATA_DIR / "prospect.db"
EXPORTS_DIR = DATA_DIR / "exports"
DEFAULT_ICP_PATH = PROJECT_DIR.parent / "ICP_table.MD"

# Google Places API (New)
PLACES_API_URL = "https://places.googleapis.com/v1/places:searchText"
PLACE_DETAILS_URL = "https://places.googleapis.com/v1/places/{place_id}"

# Default search location: Monterrey Metropolitan Area
DEFAULT_LAT = 25.6866
DEFAULT_LON = -100.3161
DEFAULT_RADIUS = 30000.0  # 30km covers metro area
DEFAULT_LOCATION = "Monterrey, Nuevo Leon, Mexico"

# API request defaults
DEFAULT_PAGE_SIZE = 20
DEFAULT_MAX_PAGES = 5  # 100 results max per query
DEFAULT_DELAY = 1.0  # seconds between API calls

# Enrichment defaults
DEFAULT_ENRICHMENT_BATCH_SIZE = 10

# Field mask for Google Places Text Search (Enterprise tier - all needed fields)
FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
    "places.nationalPhoneNumber",
    "places.internationalPhoneNumber",
    "places.websiteUri",
    "places.rating",
    "places.userRatingCount",
    "places.businessStatus",
    "places.primaryType",
    "places.types",
    "places.googleMapsUri",
    "nextPageToken",
])


def get_api_key():
    """Get Google API key from environment."""
    key = os.environ.get("GOOGLE_API_KEY", "")
    if not key:
        from dotenv import load_dotenv
        load_dotenv(PROJECT_DIR / ".env")
        key = os.environ.get("GOOGLE_API_KEY", "")
    return key
