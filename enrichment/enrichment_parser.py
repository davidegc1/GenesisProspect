"""Validate and import enrichment results from Claude browser JSON."""

import json
from pathlib import Path
from db.connection import get_db


REQUIRED_FIELDS = [
    "lead_id",
    "company_description",
    "services_offered",
    "email_addresses",
    "social_media",
    "has_ecommerce",
    "has_blog",
    "has_contact_form",
    "website_quality",
    "extraction_confidence",
]


def validate_enrichment_json(data):
    """Validate the enrichment JSON structure.

    Args:
        data: Parsed JSON dict

    Returns:
        (is_valid, errors) tuple
    """
    errors = []

    if "results" not in data:
        errors.append("Missing 'results' key in JSON")
        return False, errors

    if not isinstance(data["results"], list):
        errors.append("'results' must be a list")
        return False, errors

    for i, result in enumerate(data["results"]):
        for field in REQUIRED_FIELDS:
            if field not in result:
                errors.append(f"Result {i}: missing required field '{field}'")

        if "lead_id" in result and not isinstance(result["lead_id"], int):
            errors.append(f"Result {i}: 'lead_id' must be an integer")

        if "website_quality" in result:
            valid_qualities = {"professional", "basic", "outdated", "broken"}
            if result["website_quality"] and result["website_quality"] not in valid_qualities:
                errors.append(
                    f"Result {i}: 'website_quality' must be one of {valid_qualities}"
                )

        if "extraction_confidence" in result:
            valid_conf = {"high", "medium", "low"}
            if result["extraction_confidence"] and result["extraction_confidence"] not in valid_conf:
                errors.append(
                    f"Result {i}: 'extraction_confidence' must be one of {valid_conf}"
                )

    return len(errors) == 0, errors


def _to_json_str(value):
    """Convert a value to a JSON string if it's a list or dict, otherwise return as-is."""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value


def import_enrichment_results(filepath):
    """Import enrichment results from a JSON file.

    Args:
        filepath: Path to the JSON file

    Returns:
        dict with import statistics: {imported, skipped, errors}
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    raw_text = filepath.read_text(encoding="utf-8")

    # Handle case where JSON is wrapped in markdown code fences
    if "```json" in raw_text:
        start = raw_text.index("```json") + 7
        end = raw_text.index("```", start)
        raw_text = raw_text[start:end].strip()
    elif "```" in raw_text:
        start = raw_text.index("```") + 3
        end = raw_text.index("```", start)
        raw_text = raw_text[start:end].strip()

    data = json.loads(raw_text)

    is_valid, errors = validate_enrichment_json(data)
    if not is_valid:
        return {"imported": 0, "skipped": 0, "errors": errors}

    stats = {"imported": 0, "skipped": 0, "errors": []}

    with get_db() as conn:
        for result in data["results"]:
            lead_id = result["lead_id"]

            # Check lead exists
            lead = conn.execute(
                "SELECT id FROM leads WHERE id = ?", (lead_id,)
            ).fetchone()
            if not lead:
                stats["errors"].append(f"Lead ID {lead_id} not found in database")
                stats["skipped"] += 1
                continue

            # Upsert enrichment data
            conn.execute("""
                INSERT INTO enrichment_data (
                    lead_id, company_description, services_offered,
                    industries_served, employee_estimate, year_founded,
                    email_addresses, social_media,
                    has_ecommerce, has_blog, has_contact_form,
                    language, technology_signals, pain_point_indicators,
                    website_quality, last_updated_estimate,
                    extraction_confidence, raw_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(lead_id) DO UPDATE SET
                    company_description = excluded.company_description,
                    services_offered = excluded.services_offered,
                    industries_served = excluded.industries_served,
                    employee_estimate = excluded.employee_estimate,
                    year_founded = excluded.year_founded,
                    email_addresses = excluded.email_addresses,
                    social_media = excluded.social_media,
                    has_ecommerce = excluded.has_ecommerce,
                    has_blog = excluded.has_blog,
                    has_contact_form = excluded.has_contact_form,
                    language = excluded.language,
                    technology_signals = excluded.technology_signals,
                    pain_point_indicators = excluded.pain_point_indicators,
                    website_quality = excluded.website_quality,
                    last_updated_estimate = excluded.last_updated_estimate,
                    extraction_confidence = excluded.extraction_confidence,
                    raw_notes = excluded.raw_notes,
                    extracted_at = datetime('now')
            """, (
                lead_id,
                result.get("company_description"),
                _to_json_str(result.get("services_offered")),
                _to_json_str(result.get("industries_served")),
                result.get("employee_estimate"),
                result.get("year_founded"),
                _to_json_str(result.get("email_addresses")),
                _to_json_str(result.get("social_media")),
                1 if result.get("has_ecommerce") else 0,
                1 if result.get("has_blog") else 0,
                1 if result.get("has_contact_form") else 0,
                result.get("language"),
                _to_json_str(result.get("technology_signals")),
                _to_json_str(result.get("pain_point_indicators")),
                result.get("website_quality"),
                result.get("last_updated_estimate"),
                result.get("extraction_confidence"),
                result.get("raw_notes"),
            ))

            # Update lead enrichment status
            conn.execute("""
                UPDATE leads
                SET enrichment_status = 'completed',
                    enrichment_date = datetime('now')
                WHERE id = ?
            """, (lead_id,))

            stats["imported"] += 1

    return stats
