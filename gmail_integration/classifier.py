"""Rule-based classification of job-search emails; never changes application state."""

import re

RULES = (
    ("interview_invitation", "interview", ("interview invitation", "schedule an interview", "interview availability", "technical interview", "onsite interview", "on-site interview", "virtual interview", "hiring manager interview")),
    ("assessment", "assessment", ("coding assessment", "coding challenge", "online assessment", "technical assessment", "take-home assignment", "take home assignment", "hackerrank", "codility", "test link", "complete the assessment")),
    ("rejection", "rejected", ("we regret to inform", "not moving forward", "not be moving forward", "decided to move forward with other", "unsuccessful in your application", "will not be proceeding", "position has been filled")),
    ("application_confirmation", "applied", ("application received", "successfully applied", "thank you for applying", "application confirmation", "received your application", "application has been submitted", "your application for")),
    # Sent emails (for example "resume sent via Gmail") also count as an
    # application, not only inbound confirmations.
    ("application_sent", "applied", ("please find my resume", "please find attached my resume", "attached is my resume", "attached my resume", "resume attached", "sharing my resume", "sending my resume", "find attached my resume", "my resume is attached")),
    ("offer", "offer", ("offer of employment", "pleased to offer you", "employment offer", "job offer")),
)


def classify_email(subject: str = "", sender: str = "", snippet: str = "", body: str = "") -> dict:
    text = " ".join((subject or "", sender or "", snippet or "", body or "")).casefold()
    compact = re.sub(r"\s+", " ", text)
    for category, proposed_status, phrases in RULES:
        matched = next((phrase for phrase in phrases if phrase in compact), None)
        if matched:
            return {"category": category, "proposed_status": proposed_status,
                    "confidence": "high" if category in ("interview_invitation", "assessment", "rejection", "offer") else "medium",
                    "reason": f"Matched email phrase: {matched}"}
    recruiter_terms = ("recruiter", "talent acquisition", "hr team", "hiring team", "application update", "regarding your application")
    if any(term in compact for term in recruiter_terms):
        return {"category": "recruiter_response", "proposed_status": None, "confidence": "low", "reason": "Recruiter-related wording; review manually"}
    return {"category": "other", "proposed_status": None, "confidence": "low", "reason": "No supported job-search email pattern found"}
