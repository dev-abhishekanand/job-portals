"""Open a job portal and conservatively prefill supported fields; never submit."""
from pathlib import Path
from urllib.parse import urlsplit

from .field_mapper import value_for_field


def _field_metadata(locator):
    return locator.evaluate("""el => ({
        tag: el.tagName.toLowerCase(),
        type: (el.getAttribute('type') || '').toLowerCase(),
        name: el.getAttribute('name') || '',
        id: el.id || '',
        placeholder: el.getAttribute('placeholder') || '',
        aria_label: el.getAttribute('aria-label') || '',
        label: el.labels ? Array.from(el.labels).map(x => x.innerText).join(' ') : ''
    })""")


def prepare_application(job_url: str, profile_path: str | Path):
    """Launch a visible browser, prefill unambiguous fields, then wait for user review."""
    parsed = urlsplit(job_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Provide a complete http(s) job application URL.")

    import json
    profile_file = Path(profile_path).expanduser().resolve()
    if not profile_file.is_file():
        raise FileNotFoundError(
            f"Applicant profile not found: {profile_file}. Copy config/applicant.example.json "
            "to config/applicant.json and fill in your details."
        )
    profile = json.loads(profile_file.read_text(encoding="utf-8"))
    resume_value = profile.get("resume_path")
    resume_path = None
    if resume_value:
        candidate = Path(resume_value).expanduser()
        resume_path = candidate if candidate.is_absolute() else (profile_file.parent.parent / candidate)
        resume_path = resume_path.resolve()
        if not resume_path.is_file():
            raise FileNotFoundError(f"Resume file not found: {resume_path}")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError(
            "Playwright is not installed. Run: pip install -r requirements-application.txt "
            "then python -m playwright install chromium"
        ) from error

    filled = []
    skipped = []
    uploaded_resume = False
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(job_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)

        fields = page.locator("input, textarea")
        for index in range(fields.count()):
            field = fields.nth(index)
            try:
                if not field.is_enabled():
                    continue
                metadata = _field_metadata(field)
                field_type = metadata.get("type", "")
                if field_type in ("hidden", "password", "submit", "button", "checkbox", "radio"):
                    continue
                if field_type == "file":
                    label = " ".join(str(metadata.get(k) or "") for k in ("label", "name", "id", "aria_label")).lower()
                    if resume_path and not uploaded_resume and any(word in label for word in ("resume", "cv")):
                        field.set_input_files(str(resume_path))
                        uploaded_resume = True
                        filled.append("Resume attachment")
                    else:
                        skipped.append(metadata.get("label") or metadata.get("name") or "File upload")
                    continue
                if not field.is_visible():
                    continue
                value = value_for_field(metadata, profile)
                if value is not None:
                    field.fill(value)
                    filled.append(metadata.get("label") or metadata.get("name") or metadata.get("id") or "Unlabelled field")
            except Exception as error:
                skipped.append(f"Field {index}: {type(error).__name__}")

        print("\n========== APPLICATION PREPARATION ==========")
        print(f"Portal: {page.url}")
        print(f"Fields filled: {len(filled)}")
        for name in filled:
            print(f"  FILLED: {name}")
        if resume_path and not uploaded_resume:
            print("  REVIEW: No clearly labelled resume upload field was found; attach it manually.")
        print(f"Fields left for your review: {len(skipped)}")
        print("\nComplete any remaining questions in the browser yourself.")
        print("CHECK every answer and attachment. This tool will NOT click Submit.")
        input("After you finish reviewing the form (and submit manually if you choose), return here and press Enter to close the browser...")
        browser.close()
    return {"filled": filled, "skipped": skipped, "resume_uploaded": uploaded_resume}
