from config import (
    DEFAULT_LAT,
    DEFAULT_LON,
    DEFAULT_LOCATION,
    DEFAULT_PAGE_SIZE,
    DEFAULT_RADIUS,
)


def build_search_queries(icp_profiles, location=DEFAULT_LOCATION,
                         lat=DEFAULT_LAT, lon=DEFAULT_LON,
                         radius=DEFAULT_RADIUS):
    """Build search query pairs from ICP profiles.

    Returns a list of dicts, each containing:
        - icp_profile: the profile row
        - keyword: the specific keyword
        - request_body: the API request body
        - location_query: the location string (for search_history tracking)
    """
    queries = []
    for profile in icp_profiles:
        keywords = [k.strip() for k in profile["keywords"].split(",") if k.strip()]
        for keyword in keywords:
            request_body = {
                "textQuery": f"{keyword} {location}",
                "locationBias": {
                    "circle": {
                        "center": {
                            "latitude": lat,
                            "longitude": lon,
                        },
                        "radius": radius,
                    }
                },
                "languageCode": "es",
                "regionCode": "MX",
                "pageSize": DEFAULT_PAGE_SIZE,
            }
            queries.append({
                "icp_profile": profile,
                "keyword": keyword,
                "request_body": request_body,
                "location_query": location,
            })
    return queries
