"""Location eligibility rules for India / Indian-subcontinent job discovery.

Global ATS boards expose jobs from every country, so a post-fetch gate is
required instead of relying only on each connector's query parameters.

Rules:
* India, Indian cities/states and the Indian subcontinent are eligible.
* An unrestricted remote role (for example "Remote", "Remote - Worldwide")
  is eligible.
* A remote role tied to another country ("Remote - United States",
  "Remote, Toronto") is not eligible.
* A non-empty location that is not recognised as India/subcontinent/remote is
  rejected.  Empty locations can be allowed explicitly because some boards do
  not expose one.
"""

from __future__ import annotations

from matching.scorer import contains_phrase, normalize


INDIA_TERMS = (
    "india", "indian", "bharat", "ind",
    # Cities / metros
    "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "navi mumbai",
    "thane", "delhi", "new delhi", "delhi ncr", "ncr", "noida", "greater noida",
    "gurugram", "gurgaon", "faridabad", "ghaziabad", "chennai", "kolkata",
    "ahmedabad", "jaipur", "kochi", "cochin", "coimbatore", "indore",
    "chandigarh", "mohali", "mysore", "mysuru", "trivandrum",
    "thiruvananthapuram", "bhubaneswar", "visakhapatnam", "vizag", "nagpur",
    "nashik", "surat", "vadodara", "lucknow", "dehradun", "goa", "patna",
    "ranchi", "guwahati", "kozhikode", "calicut", "madurai",
    "tiruchirappalli", "trichy", "vijayawada", "warangal", "jodhpur", "udaipur",
    "kanpur", "secunderabad", "hubli", "belgaum", "mangalore", "udaipur",
    # States / regions
    "karnataka", "telangana", "maharashtra", "haryana", "uttar pradesh",
    "tamil nadu", "west bengal", "gujarat", "rajasthan", "kerala", "punjab",
    "odisha", "assam", "uttarakhand", "andhra pradesh", "madhya pradesh",
    "himachal pradesh", "jammu", "kashmir", "chhattisgarh", "jharkhand",
    "bihar", "manipur", "meghalaya", "tripura", "nagaland", "mizoram",
    "arunachal pradesh", "sikkim",
)

SUBCONTINENT_TERMS = (
    "indian subcontinent", "south asia", "south asian",
    "nepal", "kathmandu", "pokhara",
    "sri lanka", "colombo", "kandy",
    "bangladesh", "dhaka", "chittagong",
    "bhutan", "thimphu",
    "maldives", "male",
    "pakistan", "karachi", "lahore", "islamabad", "rawalpindi",
)

REMOTE_TERMS = (
    "remote", "work from home", "wfh", "work from anywhere", "wfa",
    "anywhere", "worldwide", "world wide", "global", "distributed",
    "telecommute", "telework",
)

# Remote regions that include India.  They are accepted only when the location
# does not also name a specific non-Indian country.
REMOTE_REGION_TERMS = (
    "apac", "asia pacific", "asia-pacific", "asia",
)

# Countries, regions and cities that indicate the role is not open to India.
# This list matters most for remote-labelled roles; non-remote foreign
# locations are rejected by the allow-list logic even without a match here.
NON_INDIA_TERMS = (
    # Countries / country aliases
    "united states", "united states of america", "usa", "u s a", "us only",
    "u.s.", "u.s", "us", "america", "americas", "north america",
    "south america", "latin america", "latam", "canada", "mexico", "brazil",
    "argentina", "chile", "colombia", "peru", "uruguay", "united kingdom",
    "uk", "great britain", "england", "scotland", "wales", "ireland",
    "germany", "france", "spain", "portugal", "italy", "netherlands",
    "belgium", "luxembourg", "switzerland", "austria", "sweden", "norway",
    "denmark", "finland", "iceland", "poland", "czech republic", "czechia",
    "slovakia", "slovenia", "hungary", "romania", "bulgaria", "greece",
    "croatia", "serbia", "estonia", "latvia", "lithuania", "ukraine",
    "russia", "turkey", "israel", "saudi arabia", "united arab emirates",
    "uae", "qatar", "kuwait", "bahrain", "oman", "jordan", "lebanon",
    "egypt", "morocco", "nigeria", "kenya", "ghana", "south africa",
    "australia", "new zealand", "japan", "south korea", "korea", "china",
    "hong kong", "taiwan", "singapore", "malaysia", "indonesia", "thailand",
    "vietnam", "philippines", "cambodia", "laos", "myanmar", "mongolia",
    "kazakhstan", "uzbekistan", "georgia", "armenia", "azerbaijan",
    "europe", "european union", "eu only", "emea", "middle east", "africa",
    # Frequently exposed cities / regions
    "toronto", "vancouver", "montreal", "ottawa", "calgary", "edmonton",
    "new york", "san francisco", "seattle", "austin", "boston", "chicago",
    "los angeles", "denver", "atlanta", "dallas", "houston", "miami",
    "washington", "philadelphia", "portland", "san diego", "san jose",
    "mountain view", "menlo park", "palo alto", "sunnyvale", "cupertino",
    "indianapolis", "columbus", "charlotte", "nashville", "detroit",
    "minneapolis", "phoenix", "las vegas", "orlando", "tampa", "saint louis",
    "california", "texas", "new jersey", "ohio", "illinois", "massachusetts",
    "london", "manchester", "edinburgh", "dublin", "berlin", "munich",
    "hamburg", "frankfurt", "paris", "lyon", "madrid", "barcelona", "lisbon",
    "amsterdam", "rotterdam", "brussels", "zurich", "geneva", "vienna",
    "stockholm", "oslo", "copenhagen", "helsinki", "warsaw", "krakow",
    "prague", "budapest", "bucharest", "athens", "istanbul", "dubai",
    "abu dhabi", "riyadh", "doha", "tel aviv", "cairo", "lagos", "nairobi",
    "cape town", "johannesburg", "sao paulo", "rio de janeiro",
    "buenos aires", "santiago", "lima", "bogota", "mexico city", "sydney",
    "melbourne", "brisbane", "perth", "auckland", "wellington", "tokyo",
    "osaka", "seoul", "shanghai", "beijing", "shenzhen", "taipei",
    "kuala lumpur", "jakarta", "bangkok", "manila", "ho chi minh", "hanoi",
    "phnom penh", "yangon",
    # Remote restrictions that exclude India
    "us based", "us-based", "canada only", "uk only", "eu only",
)


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(contains_phrase(text, term) for term in terms if term)


def is_india_location(location: str) -> bool:
    """Return True when *location* names India or an Indian city/state."""
    normalized = normalize(location)
    if not normalized:
        return False
    return _has_any(normalized, INDIA_TERMS)


def is_subcontinent_location(location: str) -> bool:
    normalized = normalize(location)
    return bool(normalized) and _has_any(normalized, SUBCONTINENT_TERMS)


def is_unrestricted_remote(location: str) -> bool:
    """True for remote roles without an explicit non-Indian country."""
    normalized = normalize(location)
    if not normalized:
        return False
    if not _has_any(normalized, REMOTE_TERMS):
        return False
    return not _has_any(normalized, NON_INDIA_TERMS)


def _location_text(job: dict) -> str:
    location = job.get("location") if isinstance(job, dict) else ""
    country = job.get("country") if isinstance(job, dict) else ""
    return " ".join(str(part).strip() for part in (location, country) if part).strip()


def is_location_in_region(
    location: str,
    *,
    country: str = "India",
    allow_remote: bool = True,
    allow_unknown: bool = True,
) -> bool:
    """Check whether a free-text location is eligible for the target country.

    The default target is India and its subcontinent.  Explicit foreign
    locations are rejected even when they also contain the word "remote".
    """
    text = str(location or "").strip()
    if not text:
        return allow_unknown

    normalized = normalize(text)
    if not normalized:
        return allow_unknown

    # Prefer any Indian / subcontinent evidence.  A multi-location listing
    # such as "Bengaluru, India; Remote, United States" is still eligible.
    if is_india_location(normalized) or is_subcontinent_location(normalized):
        return True

    foreign = _has_any(normalized, NON_INDIA_TERMS)

    if allow_remote and _has_any(normalized, REMOTE_TERMS):
        return not foreign

    if country and contains_phrase(normalized, country):
        return True

    # A broad APAC/Asia label is acceptable when no foreign country is named.
    if allow_remote and _has_any(normalized, REMOTE_REGION_TERMS) and not foreign:
        return True

    # Unknown non-empty locations are rejected so a global board cannot leak
    # foreign roles into the India-first queue.
    return False


def is_job_in_region(
    job: dict,
    *,
    country: str = "India",
    allow_remote: bool = True,
    allow_unknown: bool = True,
) -> bool:
    """Apply :func:`is_location_in_region` to a normalized job dict."""
    return is_location_in_region(
        _location_text(job),
        country=country,
        allow_remote=allow_remote,
        allow_unknown=allow_unknown,
    )


def filter_jobs_by_region(
    jobs: list[dict],
    *,
    country: str = "India",
    allow_remote: bool = True,
    allow_unknown: bool = True,
) -> tuple[list[dict], int]:
    """Return ``(eligible_jobs, excluded_count)``."""
    eligible = [
        job for job in jobs
        if is_job_in_region(
            job,
            country=country,
            allow_remote=allow_remote,
            allow_unknown=allow_unknown,
        )
    ]
    return eligible, len(jobs) - len(eligible)
