"""Generate and publish one domain-related LinkedIn post per day."""

from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta

from .auto_apply.browser import page_text, persistent_page
from .auto_apply.guards import classify_page_state, is_login_url
from .auto_apply.settings import load_json, load_settings
from .auto_apply.state import AutomationStore, local_today

TEMPLATES = (
    (
        "{topic} note from frontend work: the useful improvements usually "
        "come from clear component boundaries, predictable state, and measuring "
        "before optimising. The tools change, but those fundamentals keep "
        "paying off. What is one {topic} practice you rely on?"
    ),
    (
        "Today I am revisiting {topic}. My checklist is simple: make the happy "
        "path obvious, handle loading and error states deliberately, and keep "
        "the next change easy to reason about. What would you add for {topic}?"
    ),
    (
        "One {topic} idea worth sharing: readability is a performance feature "
        "for the team. Small components, explicit data flow, and consistent "
        "patterns make reviews faster and bugs easier to trace. How do you keep "
        "{topic} maintainable?"
    ),
    (
        "Practical {topic} reminder: ship the accessible version, test the "
        "slow network, and check the small screens before calling it done. "
        "Those details are part of the feature, not polish. What is your "
        "go-to {topic} check?"
    ),
)


def topics_for(profile: dict, posting: dict) -> list[str]:
    """Use configured topics or derive only from the candidate's domain."""
    configured = [
        str(item).strip()
        for item in (posting.get("topics") or [])
        if str(item).strip()
    ]
    if configured:
        return list(dict.fromkeys(configured))

    # Prefer concrete skills.  A role title makes an awkward topic sentence
    # ("A Frontend Engineer note..."), so use roles only when no skills exist.
    for key in ("skills", "target_roles"):
        values = [
            str(item).strip()
            for item in (profile.get(key) or [])
            if str(item).strip() and len(str(item).strip()) > 2
        ]
        if values:
            return list(dict.fromkeys(values))
    return []


def choose_topic(
    topics: list[str],
    history: list[dict],
    *,
    today: str | None = None,
    cooldown_days: int = 7,
) -> str | None:
    """Pick a topic that has not appeared in the last *cooldown_days*."""
    if not topics:
        return None
    today_date = date.fromisoformat(today or local_today())
    cutoff = today_date - timedelta(days=max(1, int(cooldown_days)))
    last_used: dict[str, date] = {}
    for row in history:
        if row.get("status") != "published":
            continue
        topic = str(row.get("topic") or "").strip()
        if not topic:
            continue
        try:
            day = date.fromisoformat(str(row.get("day") or ""))
        except ValueError:
            continue
        if topic not in last_used or day > last_used[topic]:
            last_used[topic] = day

    recent = {topic for topic, day in last_used.items() if day > cutoff}
    for topic in topics:
        if topic not in recent:
            return topic

    # If every topic is inside the cooldown, repeat the least recently used
    # one. This is what makes a small topic list rotate after a week.
    return min(
        topics,
        key=lambda item: (last_used.get(item, date.min), topics.index(item)),
    )


def _hashtag(value: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", value)
    cleaned = "".join(word[:1].upper() + word[1:] for word in words)
    return f"#{cleaned}" if cleaned else ""


def build_post(
    profile: dict,
    topic: str,
    posting: dict | None = None,
    *,
    variant: int = 0,
) -> str:
    """Build deterministic, domain-only copy without invented achievements."""
    posting = posting or {}
    index = (sum(ord(char) for char in topic) + int(variant)) % len(TEMPLATES)
    template = TEMPLATES[index]
    body = template.format(topic=topic)

    configured = [
        _hashtag(str(item))
        for item in (posting.get("hashtags") or [])
        if str(item).strip()
    ]
    derived = [
        _hashtag(topic),
        *(_hashtag(str(item)) for item in (profile.get("target_roles") or [])[:2]),
        "#Frontend",
    ]
    hashtags = []
    for tag in [*configured, *derived]:
        if tag and tag not in hashtags:
            hashtags.append(tag)
    text = f"{body}\n\n{' '.join(hashtags[:5])}".strip()
    return text[:3000]


def publish_linkedin_post(page, text: str, *, submit: bool = False) -> dict:
    """Open the LinkedIn composer and publish, or stop before clicking Post."""
    try:
        page.goto(
            "https://www.linkedin.com/feed/",
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_timeout(1200)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__}

    state = classify_page_state(page_text(page))
    if is_login_url(getattr(page, "url", "")):
        return {"status": "login_required", "reason": "redirected to login"}
    if state in ("challenge", "login_required"):
        return {"status": state, "reason": state}

    try:
        start = page.get_by_role(
            "button", name=re.compile(r"start a post", re.IGNORECASE)
        )
        if not start.count():
            return {"status": "failed", "reason": "Start a post button not found"}
        start.first.click(timeout=5000)
        page.wait_for_timeout(800)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__}

    try:
        composer = page.locator(
            '[role="dialog"] [contenteditable="true"], '
            '[role="dialog"] [role="textbox"], '
            'div[contenteditable="true"]'
        )
        if not composer.count():
            return {"status": "failed", "reason": "post editor not found"}
        composer.last.fill(text)
        page.wait_for_timeout(500)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__}

    if not submit:
        return {"status": "dry_run", "reason": "post prepared; publishing disabled"}

    from .auto_apply.browser import click_button

    clicked = click_button(page, (r"^\s*post\s*$",))
    if not clicked:
        return {"status": "failed", "reason": "Post button not found"}

    page.wait_for_timeout(1800)
    state = classify_page_state(page_text(page))
    if state in ("challenge", "login_required"):
        return {"status": state, "reason": state}
    if re.search(r"post is live|post was shared|view your post", page_text(page), re.I):
        return {"status": "published", "reason": "LinkedIn confirmation detected"}

    # The composer disappearing after a successful click is the usual signal
    # when LinkedIn does not show a dedicated confirmation toast.
    try:
        editor = page.locator(
            '[role="dialog"] [contenteditable="true"], '
            '[role="dialog"] [role="textbox"]'
        )
        if not editor.count() or not editor.last.is_visible():
            return {"status": "published", "reason": "post composer closed"}
    except Exception:
        return {"status": "published", "reason": "post composer closed"}
    return {"status": "unverified", "reason": "Post clicked; confirmation not detected"}


def run_daily_post(
    *,
    settings: dict | None = None,
    submit: bool = False,
    page=None,
    store: AutomationStore | None = None,
    publish_fn=None,
    today: str | None = None,
    topic: str | None = None,
) -> dict:
    """Run today's post at most once; dry-run never records a publication."""
    settings = settings or load_settings()
    posting = settings.get("posting") or {}
    if not posting.get("enabled", True):
        return {"status": "skipped", "reason": "posting disabled"}

    profile = load_json(settings["matching_profile"])
    store = store or AutomationStore(settings["automation_db"])
    today = today or local_today()
    if store.published_on(today):
        return {"status": "skipped", "reason": "already posted today"}

    topics = topics_for(profile, posting)
    chosen = topic or choose_topic(
        topics,
        store.post_history(200),
        today=today,
        cooldown_days=int(posting.get("cooldown_days") or 7),
    )
    if not chosen:
        return {"status": "skipped", "reason": "no domain topics configured"}

    variant = date.fromisoformat(today).toordinal()
    text = build_post(profile, chosen, posting, variant=variant)
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if not submit:
        return {
            "status": "dry_run",
            "topic": chosen,
            "text": text,
            "content_hash": content_hash,
        }

    publish_fn = publish_fn or publish_linkedin_post

    def execute(active_page):
        return publish_fn(active_page, text, submit=True)

    if page is not None:
        result = execute(page)
    else:
        with persistent_page(posting["user_data_dir"], headless=False) as (_, active_page):
            result = execute(active_page)

    status = str(result.get("status") or "failed")
    store.record_post(
        today,
        chosen,
        content_hash,
        status=status if status in ("published", "unverified") else "failed",
    )
    return {
        "status": status,
        "topic": chosen,
        "text": text,
        "content_hash": content_hash,
        "reason": result.get("reason", ""),
    }
