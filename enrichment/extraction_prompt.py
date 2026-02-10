"""Prompt templates for Claude browser website analysis."""

ENRICHMENT_HEADER = """=== ENRICHMENT BATCH: {count} leads ===
Batch ID: {batch_id}

For each website below, please:
1. Navigate to the website URL
2. Read the main page, then visit the About/Contact pages if available
3. Extract the information listed below
4. After processing ALL websites, output a single JSON block with all results

### Information to extract per website:
- **company_description**: What the company does (1-2 sentences in Spanish if site is in Spanish)
- **services_offered**: List of services or products (JSON array of strings)
- **industries_served**: Industries they serve (JSON array of strings)
- **employee_estimate**: Estimated size from team/about page signals (e.g., "5-10", "10-50", "50-100", "100+", or "unknown")
- **year_founded**: Year founded if mentioned (string or null)
- **email_addresses**: Email addresses found on contact page (JSON array of strings)
- **social_media**: Social media links (JSON object with keys: linkedin, facebook, instagram, twitter, youtube, whatsapp — use null for not found)
- **has_ecommerce**: Does the site have e-commerce/online store? (true/false)
- **has_blog**: Does the site have a blog or news section? (true/false)
- **has_contact_form**: Does the site have a contact form? (true/false)
- **language**: Primary website language (e.g., "es", "en", "es/en")
- **technology_signals**: Technology mentions observed — ERP, CRM, software tools, certifications like ISO (JSON array of strings)
- **pain_point_indicators**: Signals of potential pain points — manual processes, outdated tech, growth indicators, hiring signals (JSON array of strings)
- **website_quality**: Assessment of the website ("professional", "basic", "outdated", or "broken")
- **last_updated_estimate**: Rough estimate of when content was last updated (e.g., "2025", "2024", "unknown")
- **extraction_confidence**: Your confidence in the data extracted ("high", "medium", "low")
- **raw_notes**: Any additional observations relevant for B2B sales outreach (free text)

If a website is unreachable or broken, set website_quality to "broken", extraction_confidence to "low", and fill other fields with null/empty values.
"""

LEAD_TEMPLATE = """
--- Lead {index} of {total} ---
ID: {lead_id}
Name: {display_name}
Website: {website_uri}
Sub-industry: {sub_industries}
Google Rating: {rating} ({review_count} reviews)
Phone: {phone}
Address: {address}
"""

ENRICHMENT_FOOTER = """
=== END OF BATCH ===

After visiting ALL websites above, please provide results in this exact JSON format.
Output ONLY the JSON block — no extra text before or after:

```json
{{
  "batch_id": "{batch_id}",
  "results": [
    {{
      "lead_id": <integer>,
      "company_description": "<string or null>",
      "services_offered": ["<string>", ...],
      "industries_served": ["<string>", ...],
      "employee_estimate": "<string or null>",
      "year_founded": "<string or null>",
      "email_addresses": ["<string>", ...],
      "social_media": {{"linkedin": "<url or null>", "facebook": "<url or null>", "instagram": "<url or null>", "twitter": "<url or null>", "youtube": "<url or null>", "whatsapp": "<url or null>"}},
      "has_ecommerce": <true/false>,
      "has_blog": <true/false>,
      "has_contact_form": <true/false>,
      "language": "<string>",
      "technology_signals": ["<string>", ...],
      "pain_point_indicators": ["<string>", ...],
      "website_quality": "<professional|basic|outdated|broken>",
      "last_updated_estimate": "<string or null>",
      "extraction_confidence": "<high|medium|low>",
      "raw_notes": "<string or null>"
    }}
  ]
}}
```
"""
