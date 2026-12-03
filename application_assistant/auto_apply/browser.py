"""Playwright helpers shared by the opt-in auto-apply workflows."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from pathlib import Path

from application_assistant.field_mapper import value_for_field


FIELD_METADATA_JS = """el => ({
    tag: el.tagName.toLowerCase(),
    type: (el.getAttribute('type') || '').toLowerCase(),
    name: el.getAttribute('name') || '',
    id: el.id || '',
    placeholder: el.getAttribute('placeholder') || '',
    aria_label: el.getAttribute('aria-label') || '',
    label: el.labels ? Array.from(el.labels).map(x => x.innerText).join(' ') : ''
})"""


def load_applicant(path: str | Path) -> dict:
    file_path = Path(path).expanduser().resolve()
    if not file_path.is_file():
        raise FileNotFoundError(
            f"Applicant profile not found: {file_path}. Copy "
            "config/applicant.example.json to config/applicant.json first."
        )
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Applicant profile must be a JSON object: {file_path}")
    return payload


def resume_path_for(applicant: dict, applicant_path: str | Path) -> Path | None:
    """Resolve the configured resume path relative to the project root."""
    value = applicant.get("resume_path")
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (Path(applicant_path).resolve().parent.parent / path).resolve()
    return path if path.is_file() else None


def _playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError(
            "Playwright is not installed. Run: pip install -r "
            "requirements-application.txt && python -m playwright install chromium"
        ) from error
    return sync_playwright().start()


@contextmanager
def persistent_page(user_data_dir: str | Path, *, headless: bool = False):
    """Open a persistent Chromium profile so the user only logs in once."""
    profile_dir = Path(user_data_dir).expanduser().resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)
    playwright = _playwright()
    context = None
    try:
        browser_context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
            viewport={"width": 1280, "height": 900},
        )
        context = browser_context
        page = context.pages[0] if context.pages else context.new_page()
        yield context, page
    finally:
        if context is not None:
            context.close()
        playwright.stop()


def page_text(page) -> str:
    try:
        return str(page.locator("body").inner_text(timeout=5000))
    except Exception:
        return ""


def _metadata(field) -> dict:
    try:
        return field.evaluate(FIELD_METADATA_JS)
    except Exception:
        return {}


def _label(metadata: dict) -> str:
    return (
        metadata.get("label")
        or metadata.get("aria_label")
        or metadata.get("name")
        or metadata.get("id")
        or metadata.get("placeholder")
        or "Unlabelled field"
    )


def fill_fields(page, applicant: dict, resume_path: Path | None) -> dict:
    """Fill only clearly-mapped fields; never guess answers."""
    filled: list[str] = []
    skipped: list[str] = []
    uploaded = False

    # When an application modal is open, only touch fields inside it.  This
    # avoids filling search boxes or filters on the page behind the modal.
    root = scope(page)
    fields = root.locator("input, textarea, select")
    for index in range(fields.count()):
        field = fields.nth(index)
        try:
            if not field.is_enabled() or not field.is_visible():
                continue
            metadata = _metadata(field)
            field_type = str(metadata.get("type") or "").lower()
            if field_type in (
                "hidden", "password", "submit", "button", "checkbox", "radio"
            ):
                continue

            if field_type == "file":
                label_text = " ".join(
                    str(metadata.get(key) or "")
                    for key in ("label", "name", "id", "aria_label")
                ).lower()
                if resume_path and not uploaded and (
                    "resume" in label_text or "cv" in label_text
                ):
                    field.set_input_files(str(resume_path))
                    uploaded = True
                    filled.append("Resume")
                else:
                    skipped.append(_label(metadata))
                continue

            value = value_for_field(metadata, applicant)
            if value is None:
                continue
            if metadata.get("tag") == "select":
                try:
                    field.select_option(label=value)
                except Exception:
                    try:
                        field.select_option(value=value)
                    except Exception:
                        skipped.append(_label(metadata))
                        continue
            else:
                field.fill(value)
            filled.append(_label(metadata))
        except Exception:
            skipped.append(f"Field {index}")

    return {
        "filled": filled,
        "skipped": skipped,
        "resume_uploaded": uploaded,
        "unresolved_required": unresolved_required(root, resume_path, uploaded),
    }


def unresolved_required(
    page,
    resume_path: Path | None,
    resume_uploaded: bool,
) -> list[str]:
    """List visible required fields the automation could not safely complete."""
    unresolved: list[str] = []
    required = page.locator(
        "input[required]:not([type=hidden]), textarea[required], select[required]"
    )
    for index in range(required.count()):
        field = required.nth(index)
        try:
            if not field.is_visible() or not field.is_enabled():
                continue
            metadata = _metadata(field)
            field_type = str(metadata.get("type") or "").lower()
            if field_type in ("checkbox", "radio"):
                unresolved.append(_label(metadata))
                continue
            if field_type == "file":
                if not resume_uploaded:
                    unresolved.append(_label(metadata))
                continue
            value = field.input_value()
            if not str(value or "").strip():
                unresolved.append(_label(metadata))
        except Exception:
            unresolved.append(f"Required field {index}")
    return unresolved


def scope(page):
    """Prefer the active modal/dialog so buttons outside it are not clicked."""
    modal = page.locator(
        "[role=dialog], .jobs-easy-apply-modal, .modal, [data-test-modal]"
    )
    try:
        if modal.count() and modal.last.is_visible():
            return modal.last
    except Exception:
        pass
    return page


def click_button(page, patterns: tuple[str, ...]) -> str | None:
    """Click the first matching visible button. Returns the matched label."""
    root = scope(page)
    buttons = root.get_by_role("button")
    for pattern in patterns:
        matcher = re.compile(pattern, re.IGNORECASE)
        for index in range(buttons.count()):
            button = buttons.nth(index)
            try:
                if not button.is_visible() or not button.is_enabled():
                    continue
                label = (button.inner_text() or "").strip()
                if matcher.search(label):
                    button.click(timeout=5000)
                    return label
            except Exception:
                continue
    return None
