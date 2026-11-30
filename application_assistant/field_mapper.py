"""Conservative mapping from known profile fields to common application fields."""
import re


def normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def value_for_field(metadata: dict, profile: dict):
    """Return a value only when the field label clearly identifies a known field."""
    label = normalise(" ".join(str(metadata.get(key) or "") for key in (
        "label", "name", "id", "placeholder", "aria_label"
    )))
    rules = (
        (r"\b(first name|given name|forename)\b", "first_name"),
        (r"\b(last name|surname|family name)\b", "last_name"),
        (r"\b(email|e mail|email address)\b", "email"),
        (r"\b(phone|mobile|telephone|contact number)\b", "phone"),
        (r"\b(city|current location|location|address)\b", "location"),
        (r"\b(linkedin)( url| profile)?\b", "linkedin_url"),
        (r"\b(portfolio)( url| website)?\b", "portfolio_url"),
        (r"\b(personal website|website url|website)\b", "website_url"),
        (r"\b(cover letter|message to the hiring team)\b", "cover_letter"),
        (r"\b(years? of experience|total experience|work experience years)\b", "experience_years"),
        (r"\b(notice period|availability to join)\b", "notice_period"),
        (r"\b(current company|current employer)\b", "current_company"),
        (r"\b(current job title|current designation)\b", "current_title"),
    )
    for pattern, key in rules:
        if re.search(pattern, label) and profile.get(key) not in (None, ""):
            return str(profile[key])
    if re.search(r"\b(full name|candidate name)\b", label):
        full_name = profile.get("full_name") or " ".join(
            part for part in (profile.get("first_name"), profile.get("last_name")) if part
        )
        return str(full_name).strip() or None
    return None
