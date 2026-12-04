import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from server import canonical_url, is_duplicate

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUEUE_PATH = os.path.join(BASE_DIR, "action_queue.json")
APPLIED_PATH = os.path.join(BASE_DIR, "applied_jobs.json")
FOLLOWUP_PATH = os.path.join(BASE_DIR, "followup_queue.json")
CLOSED_PATH = os.path.join(BASE_DIR, "closed_jobs.json")

INCLUDE_KEYWORDS = [
    "react",
    "next.js",
    "nextjs",
    "frontend",
    "front-end",
    "front end",
    "ui engineer",
    "ui developer",
    "typescript",
    "full stack",
    "fullstack",
    "javascript",
    "mern",
]

EXCLUDE_KEYWORDS = [
    "staff ",
    "principal ",
    "director",
    "vp ",
    "head of",
    "intern",
    "internship",
    "angular",
    "vue",
    "ios ",
    "android",
    "flutter",
    "python developer",
    "java developer",
    ".net",
    "php",
    "ruby",
    "golang",
    "qa ",
    "sdet",
    "devops",
    "data scientist",
    "machine learning",
]

GREENHOUSE_BOARDS = [
    ("Groww", "groww"),
    ("Vercel", "vercel"),
    ("GitLab", "gitlab"),
    ("Figma", "figma"),
    ("Stripe", "stripe"),
    ("Coinbase", "coinbase"),
    ("Cloudflare", "cloudflare"),
    ("Databricks", "databricks"),
    ("Airtable", "airtable"),
    ("Discord", "discord"),
    ("Robinhood", "robinhood"),
]

LEVER_BOARDS = [
    ("Meesho", "meesho"),
    ("CRED", "cred"),
    ("Zeta", "zeta"),
    ("Spotify", "spotify"),
    ("Wealthfront", "wealthfront"),
]

ASHBY_BOARDS = [
    ("PostHog", "posthog"),
    ("Linear", "linear"),
    ("Supabase", "supabase"),
    ("Resend", "resend"),
    ("Cal.com", "cal"),
    ("Clerk", "clerk"),
]


def load_json(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fetch_text(url, timeout=10):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_json(url, timeout=10):
    raw = fetch_text(url, timeout=timeout)
    return json.loads(raw)


def matches_profile(title: str, extra_text: str = "") -> bool:
    t = (title or "").lower()
    if any(bad in t for bad in EXCLUDE_KEYWORDS):
        return False
    combined = f"{t} {(extra_text or '').lower()}"
    return any(kw in t for kw in INCLUDE_KEYWORDS) or (
        any(r in t for r in ["software engineer", "software developer", "sde", "web developer"])
        and any(kw in combined for kw in ["react", "next.js", "nextjs", "typescript", "frontend"])
    )


def location_ok(loc: str) -> bool:
    if not loc:
        return True
    l = loc.lower()
    if any(x in l for x in ["india", "bengaluru", "bangalore", "noida", "gurgaon", "gurugram", "delhi", "ncr", "hyderabad", "pune", "mumbai", "remote", "anywhere", "worldwide", "apac"]):
        return True
    # Filter out strict US/EU-only onsite roles
    if any(x in l for x in ["united states", "usa", "san francisco", "new york", "uk only", "london", "europe only", "canada only"]):
        return False
    return True


def make_item(item_id, portal, title, company, location, url, pitch=""):
    return {
        "id": item_id,
        "type": "apply",
        "portal": portal,
        "title": title.strip()[:120],
        "company": company.strip()[:80],
        "location": (location or "Remote / India").strip()[:60],
        "url": canonical_url(url) or url,
        "pitch": pitch or f"Matched profile (3.5+ yrs React.js, Next.js, TypeScript, 0-day notice) on {portal}.",
        "done": False,
    }


def scrape_remoteok(limit=8):
    items = []
    try:
        data = fetch_json("https://remoteok.com/api?tag=react")
        for row in data[1:]:
            if not isinstance(row, dict):
                continue
            title = row.get("position", "")
            company = row.get("company", "")
            loc = row.get("location", "Remote") or "Remote"
            tags = " ".join(row.get("tags") or [])
            url = row.get("url") or row.get("apply_url") or ""
            if not url or not title or not company:
                continue
            if matches_profile(title, tags) and location_ok(loc):
                items.append(make_item(f"remoteok-{row.get('id', len(items))}", "RemoteOK", title, company, loc, url))
                if len(items) >= limit:
                    break
    except Exception as e:
        print(f"[RemoteOK] error: {e}")
    return items


def scrape_himalayas(limit=8):
    items = []
    try:
        for offset in (0, 50):
            if len(items) >= limit:
                break
            data = fetch_json(f"https://himalayas.app/jobs/api?limit=50&offset={offset}")
            for row in data.get("jobs", []):
                title = row.get("title", "")
                company = row.get("companyName", "")
                locs = ", ".join(row.get("locationRestrictions") or []) or "Remote"
                extra = " ".join(row.get("categories") or []) + " " + (row.get("excerpt") or "")
                url = row.get("applicationLink") or row.get("guid") or ""
                if not url or not title or not company:
                    continue
                if matches_profile(title, extra) and location_ok(locs):
                    slug = re.sub(r"[^a-z0-9]+", "-", f"{company}-{title}".lower())[:40]
                    items.append(make_item(f"himalayas-{slug}", "Himalayas", title, company, locs, url))
                    if len(items) >= limit:
                        break
    except Exception as e:
        print(f"[Himalayas] error: {e}")
    return items


def scrape_greenhouse(limit=10):
    items = []
    for company, slug in GREENHOUSE_BOARDS:
        if len(items) >= limit:
            break
        try:
            data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", timeout=6)
            for job in data.get("jobs", []):
                title = job.get("title", "")
                loc = (job.get("location") or {}).get("name", "")
                url = job.get("absolute_url", "")
                if url and matches_profile(title) and location_ok(loc):
                    items.append(make_item(f"gh-{slug}-{job.get('id')}", "Greenhouse", title, company, loc, url))
                    if len(items) >= limit:
                        break
        except Exception:
            continue
    return items


def scrape_lever(limit=8):
    items = []
    for company, slug in LEVER_BOARDS:
        if len(items) >= limit:
            break
        try:
            data = fetch_json(f"https://api.lever.co/v0/postings/{slug}?mode=json", timeout=6)
            for job in data:
                title = job.get("text", "")
                loc = (job.get("categories") or {}).get("location", "")
                url = job.get("hostedUrl", "")
                desc = job.get("descriptionPlain", "")[:1200]
                if url and matches_profile(title, desc) and location_ok(loc):
                    items.append(make_item(f"lever-{slug}-{job.get('id')}", "Lever", title, company, loc, url))
                    if len(items) >= limit:
                        break
        except Exception:
            continue
    return items


def scrape_ashby(limit=8):
    items = []
    for company, slug in ASHBY_BOARDS:
        if len(items) >= limit:
            break
        try:
            data = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", timeout=6)
            for job in data.get("jobs", []):
                title = job.get("title", "")
                loc = job.get("location", "") or ("Remote" if job.get("isRemote") else "")
                url = job.get("jobUrl", "")
                desc = (job.get("descriptionPlain") or "")[:1200]
                if url and matches_profile(title, desc) and location_ok(loc):
                    items.append(make_item(f"ashby-{slug}-{job.get('id', len(items))}", "Ashby", title, company, loc, url))
                    if len(items) >= limit:
                        break
        except Exception:
            continue
    return items


def scrape_yc(limit=8):
    items = []
    try:
        # Hacker News / YC startup hiring comments with React/Frontend roles + direct founder emails
        data = fetch_json(
            "https://hn.algolia.com/api/v1/search_by_date?query=React%20Frontend%20Remote&tags=comment&hitsPerPage=25",
            timeout=10,
        )
        for hit in data.get("hits", []):
            raw = re.sub(r"<[^>]+>", " ", hit.get("comment_text") or "")
            raw = re.sub(r"\s+", " ", raw).strip()
            if len(raw) < 60 or not any(k in raw.lower() for k in ["react", "frontend", "next.js", "typescript"]):
                continue
            if not any(h in raw.lower() for h in ["hiring", "apply", "role", "engineer", "developer"]):
                continue
            email_m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw)
            url_m = re.search(r"https?://[^\s<>\"')]+", raw)
            company = raw.split("|")[0].strip()[:45] if "|" in raw[:60] else "YC / Startup Hiring Post"
            obj_id = hit.get("objectID")
            hn_url = url_m.group(0) if url_m else f"https://news.ycombinator.com/item?id={obj_id}"
            item = make_item(
                f"yc-hn-{obj_id}",
                "YC Startups",
                "Frontend / React Engineer",
                company,
                "Remote / Startup",
                hn_url,
                pitch=raw[:190],
            )
            if email_m:
                item["type"] = "outreach"
                item["email"] = email_m.group(0)
            items.append(item)
            if len(items) >= limit:
                break
    except Exception as e:
        print(f"[YC Startups] error: {e}")
    return items


def scrape_arc(limit=6):
    items = []
    try:
        data = fetch_json("https://remotive.com/api/remote-jobs?category=software-dev&search=react", timeout=10)
        for job in data.get("jobs", []):
            title = job.get("title", "")
            company = job.get("company_name", "")
            loc = job.get("candidate_required_location", "Remote") or "Remote"
            url = job.get("url", "")
            if url and matches_profile(title) and location_ok(loc):
                items.append(make_item(f"remote-react-{job.get('id')}", "Arc.dev / Remote", title, company, loc, url))
                if len(items) >= limit:
                    break
    except Exception as e:
        print(f"[Arc.dev / Remote] error: {e}")
    return items


SCRAPERS = {
    "remoteok": scrape_remoteok,
    "himalayas": scrape_himalayas,
    "greenhouse": scrape_greenhouse,
    "lever": scrape_lever,
    "ashby": scrape_ashby,
    "yc": scrape_yc,
    "arc": scrape_arc,
}


def run_scrape(portal="all"):
    queue = load_json(QUEUE_PATH)
    applied = load_json(APPLIED_PATH)
    followups = load_json(FOLLOWUP_PATH)
    closed = load_json(CLOSED_PATH)
    all_existing = queue + applied + followups + closed

    targets = SCRAPERS.keys() if portal == "all" else [portal]
    fetched_by_portal = {}
    added_items = []

    for key in targets:
        fn = SCRAPERS.get(key)
        if not fn:
            continue
        candidates = fn()
        kept = 0
        for item in candidates:
            if not is_duplicate(item, all_existing + added_items):
                added_items.append(item)
                kept += 1
        fetched_by_portal[key] = {"found": len(candidates), "added": kept}

    if added_items:
        # Insert new scraped jobs after existing Gmail/Outreach priority items or at top
        queue = added_items + queue
        save_json(QUEUE_PATH, queue)

    summary = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "added_total": len(added_items),
        "by_portal": fetched_by_portal,
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    target = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    run_scrape(target)
