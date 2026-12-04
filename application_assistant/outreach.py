"""Generate referral, recruiter and follow-up messages for a tracked job.

Messages only use details supplied by the applicant profile, the matching
profile and the saved job record. Nothing is invented about the candidate's
achievements, and the generator never sends anything by itself.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from tracking.store import (
    OUTREACH_FOLLOW_UP_DAYS,
    OUTREACH_NEXT_STAGE,
    OUTREACH_STAGES,
)

CHANNELS = ("linkedin_connection", "linkedin_message", "email", "referral")
LINKEDIN_CONNECTION_LIMIT = 300


def _text(value, default="") -> str:
    return str(value or "").strip() or default


def _first_name(value) -> str:
    cleaned = _text(value)
    return cleaned.split()[0] if cleaned else ""


def _years_phrase(value) -> str:
    if value in (None, ""):
        return "several years of"
    if isinstance(value, (int, float)):
        return f"{value:g} years of"
    text = str(value).strip()
    if "year" in text.lower():
        return f"{text} of"
    return f"{text} years of"


def _skill_phrase(profile) -> str:
    skills = [
        _text(skill) for skill in (profile or {}).get("skills", [])
        if _text(skill)
    ]
    # Prefer the core frontend stack when it is present.
    preferred = [
        skill for skill in skills
        if skill.lower() in (
            "react", "react.js", "next.js", "typescript", "javascript",
            "redux", "tailwind css", "node.js",
        )
    ]
    chosen = (preferred or skills)[:3]
    if not chosen:
        return ""
    if len(chosen) == 1:
        return chosen[0]
    return ", ".join(chosen[:-1]) + " and " + chosen[-1]


def _signature(applicant) -> str:
    name = _text(applicant.get("full_name")) or _text(applicant.get("first_name"))
    lines = [name] if name else []
    portfolio = _text(applicant.get("portfolio_url")) or _text(applicant.get("website_url"))
    linkedin = _text(applicant.get("linkedin_url"))
    if portfolio:
        lines.append(portfolio)
    if linkedin:
        lines.append(linkedin)
    return "\n".join(lines)


def _contact_context(contact_role: str) -> str:
    role = _text(contact_role).lower()
    if any(term in role for term in ("recruit", "talent", "hiring")):
        return "recruiter"
    if any(term in role for term in ("manager", "lead", "head", "director", "founder")):
        return "manager"
    return "teammate"


def _subject(stage: str, title: str, company: str) -> str:
    if stage == "initial":
        return f"Quick question about the {title} role at {company}"
    if stage == "follow_up_1":
        return f"Following up: {title} at {company}"
    if stage == "follow_up_2":
        return f"Portfolio and follow-up: {title} at {company}"
    return f"Closing the loop: {title} at {company}"


def _opening(stage: str, first: str) -> str:
    if stage == "initial":
        return f"Hi {first},"
    if stage == "final":
        return f"Hi {first},"
    return f"Hi {first},\n\nFollowing up on my earlier note."


def _connection_note(name, years, title, company, first, skills) -> str:
    stack = f" in {skills}" if skills else ""
    primary = (
        f"Hi {first}, I'm {name}, a frontend engineer with "
        f"{years} experience{stack}. I'm interested in the {title} role at "
        f"{company} and would value your perspective. Would you be open to connecting?"
    )
    if len(primary) <= LINKEDIN_CONNECTION_LIMIT:
        return primary
    shorter = (
        f"Hi {first}, I'm {name}, a frontend engineer with {years} "
        f"experience{stack}. I'm exploring the {title} role at {company}. "
        "Would you be open to connecting?"
    )
    if len(shorter) <= LINKEDIN_CONNECTION_LIMIT:
        return shorter
    minimal = (
        f"Hi {first}, I'm {name}, a frontend engineer interested in the "
        f"{title} role at {company}. Would you be open to connecting?"
    )
    return minimal[:LINKEDIN_CONNECTION_LIMIT].rstrip()


def build_outreach(
    job: dict,
    profile: dict | None = None,
    applicant: dict | None = None,
    *,
    channel: str = "linkedin_message",
    stage: str = "initial",
    contact_name: str = "",
    contact_role: str = "",
) -> dict:
    """Return a ready-to-edit outreach message.

    The caller is responsible for reviewing and sending it. No network or
    browser action happens here.
    """
    if channel not in CHANNELS:
        raise ValueError(
            f"Invalid channel. Choose one of: {', '.join(CHANNELS)}"
        )
    if stage not in OUTREACH_STAGES:
        raise ValueError(
            f"Invalid stage. Choose one of: {', '.join(OUTREACH_STAGES)}"
        )

    profile = profile if isinstance(profile, dict) else {}
    applicant = applicant if isinstance(applicant, dict) else {}
    job = job if isinstance(job, dict) else {}

    company = _text(job.get("company"), "the company")
    title = _text(job.get("title"), "the role")
    location = _text(job.get("location"))
    first = _first_name(contact_name) or "there"
    contact_kind = _contact_context(contact_role)

    name = (
        _text(applicant.get("first_name"))
        or _first_name(applicant.get("full_name"))
        or "a frontend engineer"
    )
    years = _years_phrase(
        applicant.get("experience_years")
        or (profile.get("candidate") or {}).get("experience_years")
    )
    skills = _skill_phrase(profile)
    signature = _signature(applicant)
    stack = f" in {skills}" if skills else ""
    location_line = f" I'm based in {location} and open to the team's working model." if location else ""

    subject = _subject(stage, title, company)
    opening = _opening(stage, first)

    if channel == "linkedin_connection":
        message = _connection_note(name, years, title, company, first, skills)
    elif channel == "referral":
        if stage == "initial":
            message = (
                f"{opening}\n\n"
                f"I'm {name}, a frontend engineer with {years} experience{stack}. "
                f"I'm applying for the {title} role at {company} and noticed "
                f"you're on the team. Would you be comfortable referring me, "
                f"or pointing me to the right person? I'm happy to share my "
                f"resume and a short summary of relevant work.{location_line}"
                f"\n\nThanks,\n{signature}"
            )
        elif stage == "follow_up_1":
            message = (
                f"{opening}\n\n"
                f"I wanted to check whether you had a chance to look at my note "
                f"about the {title} role at {company}. If a referral isn't "
                f"possible, a pointer to the right person would still help."
                f"\n\nThanks again,\n{signature}"
            )
        elif stage == "follow_up_2":
            portfolio = _text(applicant.get("portfolio_url")) or _text(
                applicant.get("website_url")
            )
            portfolio_line = (
                f" For context, my portfolio is {portfolio}."
                if portfolio else ""
            )
            message = (
                f"{opening}\n\n"
                f"I'm still very interested in the {title} role at {company}."
                f"{portfolio_line} If the team has already filled the role, "
                f"I'd appreciate knowing so I can focus elsewhere."
                f"\n\nThanks,\n{signature}"
            )
        else:
            message = (
                f"{opening}\n\n"
                f"I understand things are busy, so I'll stop following up here. "
                f"If the {title} role at {company} is still open and my "
                f"background could help, I'd be glad to reconnect."
                f"\n\nThanks for your time,\n{signature}"
            )
    elif channel == "email":
        if stage == "initial":
            ask = (
                "Could you share what the team is prioritising in the hiring "
                "process?"
                if contact_kind == "recruiter"
                else "Would you be open to a short conversation about the team, "
                     "or pointing me to the right person?"
            )
            message = (
                f"{opening}\n\n"
                f"I'm {name}, a frontend engineer with {years} experience{stack}. "
                f"I recently applied for the {title} role at {company} and wanted "
                f"to reach out directly. {ask}{location_line}"
                f"\n\nThanks,\n{signature}"
            )
        elif stage == "follow_up_1":
            message = (
                f"{opening}\n\n"
                f"I applied for the {title} role at {company} and wanted to "
                f"check whether there is an update on the process or timeline."
                f"\n\nThanks,\n{signature}"
            )
        elif stage == "follow_up_2":
            portfolio = _text(applicant.get("portfolio_url")) or _text(
                applicant.get("website_url")
            )
            portfolio_line = f"\n\nPortfolio: {portfolio}" if portfolio else ""
            message = (
                f"{opening}\n\n"
                f"I'm still interested in the {title} role at {company}. "
                f"If it helps your review, I'm happy to walk through relevant "
                f"work or answer any questions.{portfolio_line}"
                f"\n\nThanks,\n{signature}"
            )
        else:
            message = (
                f"{opening}\n\n"
                f"I'll close the loop from my side. If the {title} role at "
                f"{company} reopens or another suitable role comes up, I'd be "
                f"glad to hear from you."
                f"\n\nThanks for your time,\n{signature}"
            )
    else:  # linkedin_message
        if stage == "initial":
            ask = (
                "Could you share what the team is prioritising in the hiring "
                "process?"
                if contact_kind == "recruiter"
                else "Would you be open to a short conversation about the team, "
                     "or pointing me to the right person?"
            )
            message = (
                f"{opening}\n\n"
                f"I'm {name}, a frontend engineer with {years} experience{stack}. "
                f"I recently applied for the {title} role at {company} and wanted "
                f"to reach out directly. {ask}{location_line}"
                f"\n\nThanks,\n{signature}"
            )
        elif stage == "follow_up_1":
            message = (
                f"{opening}\n\n"
                f"I applied for the {title} role at {company}. Is there any "
                f"update on the process or timeline? I'm happy to share more "
                f"detail about my experience if useful."
                f"\n\nThanks,\n{signature}"
            )
        elif stage == "follow_up_2":
            portfolio = _text(applicant.get("portfolio_url")) or _text(
                applicant.get("website_url")
            )
            portfolio_line = (
                f" For context, my portfolio is {portfolio}."
                if portfolio else ""
            )
            message = (
                f"{opening}\n\n"
                f"I'm still interested in the {title} role at {company}."
                f"{portfolio_line} If the role has been filled, I'd appreciate "
                f"knowing so I can focus elsewhere."
                f"\n\nThanks,\n{signature}"
            )
        else:
            message = (
                f"{opening}\n\n"
                f"I understand things are busy, so I'll stop following up here. "
                f"If the {title} role at {company} is still open and my "
                f"background could help, I'd be glad to reconnect."
                f"\n\nThanks for your time,\n{signature}"
            )

    message = message.strip()
    next_stage = OUTREACH_NEXT_STAGE.get(stage)
    return {
        "channel": channel,
        "stage": stage,
        "subject": subject if channel == "email" else "",
        "message": message,
        "char_count": len(message),
        "limit": LINKEDIN_CONNECTION_LIMIT if channel == "linkedin_connection" else None,
        "within_limit": (
            len(message) <= LINKEDIN_CONNECTION_LIMIT
            if channel == "linkedin_connection" else True
        ),
        "next_stage": next_stage,
        "next_follow_up_days": OUTREACH_FOLLOW_UP_DAYS.get(stage),
    }


def next_follow_up_date(stage: str, sent_on: date | None = None) -> str | None:
    """Return the next follow-up date after sending ``stage``."""
    days = OUTREACH_FOLLOW_UP_DAYS.get(stage)
    if days is None:
        return None
    base = sent_on or datetime.now().date()
    return (base + timedelta(days=days)).isoformat()
