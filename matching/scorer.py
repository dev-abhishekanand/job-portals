
import re


SKILL_ALIASES = {
    "react": ["react", "react js", "reactjs"],
    "next js": ["next js", "nextjs"],
    "javascript": ["javascript", "java script", "js", "ecmascript", "es6"],
    "typescript": ["typescript", "type script", "ts"],
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    "redux": ["redux", "redux toolkit", "rtk"],
    "context api": ["context api", "react context"],
    "tanstack query": ["tanstack query", "react query"],
    "rest api": ["rest api", "rest apis", "restful api", "restful apis"],
    "graphql": ["graphql", "graph ql"],
    "websockets": ["websocket", "websockets", "web socket", "web sockets"],
    "ssr": ["ssr", "server side rendering"],
    "ssg": ["ssg", "static site generation"],
    "tailwind css": ["tailwind", "tailwind css"],
    "material ui": ["material ui", "mui"],
    "bootstrap": ["bootstrap"],
    "git": ["git", "git version control"],
    "ci/cd": [
        "ci cd",
        "continuous integration",
        "continuous delivery",
        "continuous deployment"
    ]
}


EXCLUDED_TITLE_PHRASES = [
    "react native",
    "flutter developer",
    "android developer",
    "ios developer",
    "mobile developer",
    "mobile engineer",
    "engineering manager",
    "project manager",
    "product manager",
    "technical lead",
    "team lead",
    "tech lead",
    "principal engineer",
    "staff engineer",
    "staff software engineer",
    "staff frontend engineer",
    "staff front end engineer",
    "director",
    "vice president",
    "vp engineering",
    "head of engineering",
    "head of frontend",
    "frontend architect",
    "software architect"
]


def normalize(value: str) -> str:
    """Convert text to lowercase words with consistent spacing."""
    if not isinstance(value, str):
        return ""

    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def contains_phrase(text: str, phrase: str) -> bool:
    """Match complete words or phrases."""
    normalized_text = f" {normalize(text)} "
    normalized_phrase = f" {normalize(phrase)} "

    return bool(normalized_phrase.strip()) and (
        normalized_phrase in normalized_text
    )


def is_mobile_focused_title(title: str) -> bool:
    """
    Detect mobile-first job titles without rejecting ordinary
    frontend jobs that merely mention mobile responsiveness.
    """
    normalized = normalize(title)

    if not normalized:
        return False

    mobile_patterns = [
        r"^(senior |junior |lead |associate )*mobile\b",
        r"\bmobile (app|application|apps|applications)\b",
        r"\bmobile (developer|engineer)\b",
        r"\b(android|ios) (developer|engineer)\b",
        r"\b(react native|flutter|ionic) developer\b"
    ]

    return any(
        re.search(pattern, normalized)
        for pattern in mobile_patterns
    )


def find_matched_skills(description: str, profile_skills: list) -> list:
    """Return canonical profile skills found in the job description."""
    matched = []

    for skill in profile_skills:
        canonical = normalize(skill)
        aliases = SKILL_ALIASES.get(canonical, [skill])

        if any(contains_phrase(description, alias) for alias in aliases):
            matched.append(skill)

    return matched


def calculate_title_score(title: str, target_roles: list) -> int:
    """Calculate job title relevance out of 30."""
    normalized_title = normalize(title)

    if not normalized_title:
        return 0

    normalized_roles = [normalize(role) for role in target_roles]

    if normalized_title in normalized_roles:
        return 30

    if any(
        contains_phrase(normalized_title, role)
        for role in normalized_roles if role
    ):
        return 27

    has_frontend = (
        contains_phrase(normalized_title, "frontend")
        or contains_phrase(normalized_title, "front end")
    )

    has_react = contains_phrase(normalized_title, "react")
    has_next = contains_phrase(normalized_title, "next js")

    has_ui = (
        contains_phrase(normalized_title, "ui developer")
        or contains_phrase(normalized_title, "ui engineer")
    )

    if has_frontend or has_react or has_next:
        return 25

    if has_ui:
        return 22

    if (
        contains_phrase(normalized_title, "web developer")
        or contains_phrase(normalized_title, "web engineer")
    ):
        return 16

    return 0


def check_experience_compatibility(
    job_min: float | None,
    job_max: float | None,
    candidate_experience: float,
    preferred_min: float = 0,
    preferred_max: float = 99
) -> tuple[int, bool]:
    """
    Compare job requirements with actual candidate experience.

    Full score:
        Candidate meets the stated minimum requirement.

    Partial score:
        Job asks for up to one year more than candidate experience.

    Rejection:
        Job requires more than one additional year, or the
        stated maximum is below the candidate's preferred range.
    """

    if job_min is None and job_max is None:
        return 10, True

    if job_min is not None:
        if job_min > candidate_experience + 1:
            return 0, False

        if job_min > candidate_experience:
            return 12, True

    if job_max is not None and job_max < preferred_min:
        return 0, False

    return 20, True



def calculate_location_compatibility(
    location: str,
    workplace: str,
    profile: dict
) -> tuple[int, bool, str]:
    """Return location score, eligibility and an explanatory message."""

    normalized_location = normalize(location)
    normalized_workplace = normalize(workplace)

    preferred_locations = [
        normalize(item)
        for item in profile.get("preferred_locations", [])
    ]

    remote_preferred = "remote" in preferred_locations

    remote_in_location = any(
        contains_phrase(normalized_location, phrase)
        for phrase in ("remote", "work from home", "wfh")
    )

    workplace_is_remote = normalized_workplace in (
        "remote",
        "work from home",
        "wfh"
    )

    is_remote = remote_in_location or workplace_is_remote

    location_matches = any(
        contains_phrase(normalized_location, preferred)
        for preferred in preferred_locations
        if preferred and preferred not in ("remote", "india")
    )

    # Explicit India-based remote roles.
    if is_remote and contains_phrase(normalized_location, "india"):
        return 10, True, "Remote role explicitly located in India"

    # Remote does not automatically mean worldwide. Detect common explicit
    # country labels so roles restricted to another country are not shortlisted.
    country_aliases = {
        "united states": ("united states", "united states of america", "usa", "us only"),
        "united kingdom": ("united kingdom", "uk only", "great britain"),
        "canada": ("canada",), "australia": ("australia",),
        "mexico": ("mexico",), "spain": ("spain",), "poland": ("poland",),
        "germany": ("germany",), "france": ("france",), "italy": ("italy",),
        "netherlands": ("netherlands", "the netherlands"),
        "ireland": ("ireland",), "singapore": ("singapore",),
        "united arab emirates": ("united arab emirates", "uae", "dubai"),
        "japan": ("japan",), "new zealand": ("new zealand",),
        "south africa": ("south africa",), "brazil": ("brazil",),
        "sweden": ("sweden",), "switzerland": ("switzerland",)
    }
    remote_country = next(
        (
            country for country, aliases in country_aliases.items()
            if any(contains_phrase(normalized_location, alias) for alias in aliases)
        ),
        None
    )

    if is_remote and remote_country:
        return 0, False, (
            f"Remote role explicitly restricted to/located in {remote_country}; "
            "India eligibility not established"
        )

    # Preferred city or location.
    if location_matches:
        return 10, True, "Preferred location"

    # India-wide listings are eligible for manual review, not a confirmed
    # preferred-city match.
    if contains_phrase(normalized_location, "india"):
        return 6, True, "India-wide location; confirm eligible city and work arrangement"

    # Remote roles with unclear geographic eligibility.
    if is_remote and remote_preferred:
        if contains_phrase(normalized_location, "anywhere"):
            return 4, True, "Remote role; verify whether India is eligible"
        return 4, True, "Remote country eligibility needs verification"

    if not normalized_location:
        return 4, True, "Location not specified"

    return 0, False, "Location outside preferred locations"

def calculate_job_score(job: dict, profile: dict) -> dict:
    """
    Score and classify a job.

    strong:
        Relevant title, skills, known compatible experience,
        and preferred location.

    potential:
        Relevant role with missing or slightly uncertain information.

    rejected:
        Fails an important eligibility check.
    """

    title = job.get("title", "")
    description = job.get("description", "")
    location = job.get("location", "")
    workplace = job.get("workplace_type", "")

    candidate = profile.get("candidate", {})

    # 1. Title relevance: 30 points
    title_score = calculate_title_score(
        title,
        profile.get("target_roles", [])
    )

    normalized_title = normalize(title)

    # 2. Technical skills: 35 points
    profile_skills = profile.get("skills", [])

    matched_skills = find_matched_skills(
        f"{title} {description}",
        profile_skills
    )

    skill_score = (
        round(len(matched_skills) / len(profile_skills) * 35)
        if profile_skills else 0
    )

    # 3. Experience compatibility: 20 points
    candidate_experience = candidate.get("experience_years", 3.5)
    preferred_min = candidate.get("minimum_job_experience", 0)
    preferred_max = candidate.get("maximum_job_experience", 99)

    job_min = job.get("min_experience")
    job_max = job.get("max_experience")

    experience_score, experience_compatible = (
        check_experience_compatibility(
            job_min,
            job_max,
            candidate_experience,
            preferred_min,
            preferred_max
        )
    )

    experience_is_known = job_min is not None or job_max is not None

    # 4. Location compatibility: 10 points
    location_score, location_eligible, location_reason = (
        calculate_location_compatibility(
            location,
            workplace,
            profile
        )
    )

    # 5. Workplace preference: 5 points
    normalized_workplace = normalize(workplace)

    workplace_preferences = [
        normalize(item)
        for item in profile.get("workplace_preferences", [])
    ]

    if not normalized_workplace:
        workplace_score = 2
    elif normalized_workplace in workplace_preferences:
        workplace_score = 5
    elif (
        normalized_workplace == "work from home"
        and "remote" in workplace_preferences
    ):
        workplace_score = 5
    else:
        workplace_score = 0

    # Eligibility checks
    rejection_reasons = []
    match_reasons = []

    if title_score == 0:
        rejection_reasons.append("Unrelated job title")

    excluded_title = next(
        (
            phrase for phrase in EXCLUDED_TITLE_PHRASES
            if contains_phrase(normalized_title, phrase)
        ),
        None
    )

    if excluded_title:
        rejection_reasons.append(
            f"Excluded role category: {excluded_title}"
        )

    if is_mobile_focused_title(title):
        rejection_reasons.append(
            "Excluded role category: mobile-focused position"
        )

    # Keep internships out of experienced-developer shortlists.
    employment_text = normalize(job.get("employment_type", ""))
    if (
        re.search(r"\bintern(ship)?\b", normalized_title)
        or re.search(r"\bintern(ship)?\b", employment_text)
    ):
        rejection_reasons.append("Excluded role category: internship")

    if not experience_compatible:
        rejection_reasons.append(
            "Required experience exceeds candidate's compatible range"
        )

    if not location_eligible:
        rejection_reasons.append(location_reason)

    # Classification
    if rejection_reasons:
        status = "rejected"

    elif (
        title_score >= 22
        and len(matched_skills) >= 2
        and experience_is_known
        and experience_score == 20
        and location_score == 10
    ):
        status = "strong"

    else:
        status = "potential"

    # Explain the match
    if title_score >= 22:
        match_reasons.append("Relevant frontend/React job title")

    if matched_skills:
        match_reasons.append(
            f"{len(matched_skills)} matching technical skills"
        )
    else:
        match_reasons.append("No explicit matching skills found")

    if not experience_is_known:
        match_reasons.append("Experience requirement not specified")
    elif experience_score == 12:
        match_reasons.append(
            "Job asks for slightly more experience than the candidate has"
        )
    elif experience_score == 20:
        match_reasons.append("Experience requirement is compatible")

    if location_reason in (
        "Remote eligibility needs verification",
        "Remote country eligibility needs verification",
        "Remote role; verify whether India is eligible"
    ):
        match_reasons.append(
            "Check whether the remote role accepts candidates in India"
        )
    elif location_reason == "Location not specified":
        match_reasons.append("Job location needs verification")
    elif location_reason.startswith("India-wide location"):
        match_reasons.append(
            "India-wide listing; confirm the actual city and work arrangement"
        )

    total_score = (
        title_score
        + skill_score
        + experience_score
        + location_score
        + workplace_score
    )

    return {
        "score": min(total_score, 100),
        "status": status,
        "matched": status != "rejected",
        "matched_skills": matched_skills,
        "rejection_reasons": rejection_reasons,
        "match_reasons": match_reasons,
        "breakdown": {
            "title": title_score,
            "skills": skill_score,
            "experience": experience_score,
            "location": location_score,
            "workplace": workplace_score
        }
    }
