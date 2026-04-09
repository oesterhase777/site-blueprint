"""Extract forms, CTAs, and interactive elements."""

from __future__ import annotations

import logging

from bs4 import BeautifulSoup, Tag

from site_blueprint.models import CTAData, FormData, FormField, PageData
from site_blueprint.utils import normalize_url

logger = logging.getLogger("site_blueprint")


def extract_forms(soup: BeautifulSoup, page: PageData, base_url: str) -> None:
    """Extract all forms and CTAs from the page."""
    # Forms
    for form_el in soup.find_all("form"):
        form = _parse_form(form_el, base_url)
        if form.fields:
            page.forms.append(form)

    # CTAs (buttons and prominent links)
    page.ctas = _extract_ctas(soup, base_url)


def _parse_form(form_el: Tag, base_url: str) -> FormData:
    """Parse a single form element."""
    action = form_el.get("action", "")
    if action:
        action = normalize_url(action, base_url)

    form = FormData(
        action=action,
        method=form_el.get("method", "GET").upper(),
        purpose=_classify_form(form_el),
    )

    # Extract fields
    for input_el in form_el.find_all(["input", "textarea", "select"]):
        field_type = input_el.get("type", "text")
        if field_type in ("hidden", "submit", "button"):
            continue

        name = input_el.get("name", "")
        placeholder = input_el.get("placeholder", "")

        # Find label
        label = ""
        label_el = None
        input_id = input_el.get("id", "")
        if input_id:
            label_el = form_el.find("label", attrs={"for": input_id})
        if not label_el:
            parent = input_el.parent
            if parent and parent.name == "label":
                label_el = parent
        if label_el:
            label = label_el.get_text(strip=True)

        # Select options
        options = []
        if input_el.name == "select":
            field_type = "select"
            for opt in input_el.find_all("option"):
                opt_text = opt.get_text(strip=True)
                if opt_text:
                    options.append(opt_text)

        if input_el.name == "textarea":
            field_type = "textarea"

        form.fields.append(FormField(
            name=name,
            field_type=field_type,
            label=label,
            placeholder=placeholder,
            required=input_el.has_attr("required"),
            options=options,
        ))

    return form


def _classify_form(form_el: Tag) -> str:
    """Classify form purpose based on fields and attributes."""
    html_str = str(form_el).lower()
    classes = " ".join(form_el.get("class", [])).lower()
    action = form_el.get("action", "").lower()

    if any(kw in html_str for kw in ["search", "suche"]):
        return "search"
    if any(kw in html_str for kw in ["login", "signin", "anmeld"]):
        return "login"
    if any(kw in html_str for kw in ["register", "signup", "registrier"]):
        return "registration"
    if any(kw in html_str for kw in ["newsletter", "subscribe", "abonnieren"]):
        return "newsletter"
    if any(kw in html_str for kw in ["contact", "kontakt", "message", "nachricht"]):
        return "contact"
    if any(kw in html_str for kw in ["comment", "kommentar"]):
        return "comment"
    if any(kw in classes for kw in ["wpcf7", "contact-form", "wpforms"]):
        return "contact"

    return "unknown"


def _extract_ctas(soup: BeautifulSoup, base_url: str) -> list[CTAData]:
    """Extract call-to-action buttons and prominent links."""
    ctas = []
    seen_texts: set[str] = set()

    # Button-like elements
    selectors = [
        "a.btn", "a.button", "a.wp-block-button__link",
        "a.elementor-button", "a.cta",
        "button[type='submit']",
        ".wp-block-button a",
        ".call-to-action a",
        ".cta-button",
    ]

    for selector in selectors:
        for el in soup.select(selector):
            text = el.get_text(strip=True)
            if not text or text.lower() in seen_texts:
                continue
            seen_texts.add(text.lower())

            url = ""
            href = el.get("href", "")
            if href and not href.startswith("#"):
                url = normalize_url(href, base_url)

            # Determine style
            classes = " ".join(el.get("class", [])).lower()
            style = "primary"
            if "secondary" in classes or "outline" in classes:
                style = "secondary"
            elif "ghost" in classes or "text" in classes:
                style = "text"

            # Determine location
            location = _determine_location(el)

            ctas.append(CTAData(
                text=text,
                url=url,
                style=style,
                location=location,
            ))

    return ctas


def _determine_location(el: Tag) -> str:
    """Determine where on the page the element is located."""
    for parent in el.parents:
        if not parent or not parent.name:
            break
        classes = " ".join(parent.get("class", [])).lower()
        parent_id = (parent.get("id", "") or "").lower()
        combined = f"{parent.name} {classes} {parent_id}"

        if "hero" in combined or "banner" in combined:
            return "hero"
        if parent.name == "header" or "header" in combined:
            return "header"
        if parent.name == "footer" or "footer" in combined:
            return "footer"
        if "sidebar" in combined:
            return "sidebar"
    return "content"
