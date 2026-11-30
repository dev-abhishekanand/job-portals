
import html
import re


def parse_experience(text: str) -> dict:
    """
    Extract minimum and maximum experience from job text.

    Examples:
        3-5 years        -> min 3, max 5
        4+ years        -> min 4, max None
        minimum 3 years -> min 3, max None
        up to 5 years   -> min None, max 5
    """

    text = text.lower().replace("–", "-").replace("—", "-")

    number = r"(\d+(?:\.\d+)?)"
    unit = r"(?:years?|yrs?)"

    # 1. Experience range: 3-5 years or 3 to 5 years
    range_match = re.search(
        rf"\b{number}\s*(?:-|to)\s*{number}\s*{unit}\b",
        text
    )

    if range_match:
        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))

        if minimum <= maximum:
            return {
                "min_experience": minimum,
                "max_experience": maximum
            }

    # 2. Experience such as 4+ years
    plus_match = re.search(
        rf"\b{number}\s*\+\s*{unit}\b",
        text
    )

    if plus_match:
        return {
            "min_experience": float(plus_match.group(1)),
            "max_experience": None
        }

    # 3. Minimum or at least 3 years
    minimum_match = re.search(
        rf"\b(?:minimum(?:\s+of)?|at\s+least)\s+{number}\s*{unit}\b",
        text
    )

    if minimum_match:
        return {
            "min_experience": float(minimum_match.group(1)),
            "max_experience": None
        }

    # 4. Up to or maximum 5 years
    maximum_match = re.search(
        rf"\b(?:up\s+to|maximum(?:\s+of)?)\s+{number}\s*{unit}\b",
        text
    )

    if maximum_match:
        return {
            "min_experience": None,
            "max_experience": float(maximum_match.group(1))
        }

    # 5. Plain wording: 3 years of experience
    plain_match = re.search(
        rf"\b{number}\s*{unit}\s+(?:of\s+)?(?:relevant\s+)?experience\b",
        text
    )

    if plain_match:
        return {
            "min_experience": float(plain_match.group(1)),
            "max_experience": None
        }

    return {
        "min_experience": None,
        "max_experience": None
    }


def normalize_job(raw_job: dict) -> dict:
    """
    Convert different source job formats into one standard structure.
    """

    title = (
        raw_job.get("title")
        or raw_job.get("job_title")
        or ""
    )

    raw_description = (
        raw_job.get("description")
        or raw_job.get("job_description")
        or ""
    )

    # Decode HTML entities and remove HTML tags.
    description = html.unescape(str(raw_description))
    description = re.sub(r"<[^>]+>", " ", description)
    description = html.unescape(description)
    description = re.sub(r"\s+", " ", description).strip()

    location = (
        raw_job.get("location")
        or raw_job.get("location_name")
        or ""
    )

    workplace_type = (
        raw_job.get("workplace_type")
        or raw_job.get("workplace")
        or ""
    )

    # Infer workplace type from location only.
    if not workplace_type:
        location_text = str(location).lower()

        if re.search(r"\b(remote|work from home|wfh)\b", location_text):
            workplace_type = "Remote"
        elif re.search(r"\bhybrid\b", location_text):
            workplace_type = "Hybrid"
        elif re.search(r"\b(onsite|on-site|office based)\b", location_text):
            workplace_type = "Onsite"

    # Use source-provided experience when available.
    min_exp = raw_job.get("min_experience")
    max_exp = raw_job.get("max_experience")

    if min_exp is None and max_exp is None:
        experience = parse_experience(f"{title} {description}")
        min_exp = experience["min_experience"]
        max_exp = experience["max_experience"]

    return {
        "source_id": str(
            raw_job.get("source_id")
            or raw_job.get("id")
            or ""
        ),
        "company": raw_job.get("company", ""),
        "title": str(title).strip(),
        "description": description,
        "location": location,
        "workplace_type": workplace_type,
        "min_experience": min_exp,
        "max_experience": max_exp,
        "employment_type": raw_job.get("employment_type", ""),
        "job_url": (
            raw_job.get("job_url")
            or raw_job.get("url")
            or ""
        ),
        "published_at": raw_job.get("published_at", ""),
        "source": raw_job.get("source", "")
    }
