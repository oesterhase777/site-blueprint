"""Extract main page content and convert to markdown."""

from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup, Tag

from site_blueprint.models import Heading, PageData

logger = logging.getLogger("site_blueprint")

# Common content container selectors (ordered by specificity)
CONTENT_SELECTORS = [
    "main article",
    "article",
    "main",
    "[role='main']",
    ".entry-content",
    ".post-content",
    ".page-content",
    ".content-area",
    ".site-content",
    "#content",
    "#main-content",
    "#primary",
    ".elementor-widget-container",
]


def extract_content(soup: BeautifulSoup, page: PageData) -> None:
    """Extract main content, headings, and sections from the page."""
    # Find the main content container
    content_el = _find_content_container(soup)

    if content_el:
        # Remove script/style/nav elements from content
        for tag in content_el.find_all(["script", "style", "nav", "noscript"]):
            tag.decompose()

        page.content_html = str(content_el)
        page.headings = _extract_headings(content_el)
        page.sections = _extract_sections(content_el)
    else:
        # Fallback: use body
        body = soup.find("body")
        if body:
            for tag in body.find_all(["script", "style", "nav", "header", "footer", "noscript"]):
                tag.decompose()
            page.content_html = str(body)
            page.headings = _extract_headings(body)

    # Extract title
    if not page.title:
        h1 = soup.find("h1")
        if h1:
            page.title = h1.get_text(strip=True)
        else:
            title_tag = soup.find("title")
            if title_tag:
                page.title = title_tag.get_text(strip=True)


def _find_content_container(soup: BeautifulSoup) -> Tag | None:
    """Find the main content container using heuristic selectors."""
    for selector in CONTENT_SELECTORS:
        el = soup.select_one(selector)
        if el and len(el.get_text(strip=True)) > 100:
            return el
    # Fallback: find largest text block
    candidates = soup.find_all(["div", "section", "article"])
    if candidates:
        best = max(candidates, key=lambda x: len(x.get_text(strip=True)))
        if len(best.get_text(strip=True)) > 100:
            return best
    return None


def _extract_headings(container: Tag) -> list[Heading]:
    """Extract all headings from content."""
    headings = []
    for tag in container.find_all(re.compile(r"^h[1-6]$")):
        text = tag.get_text(strip=True)
        if text:
            level = int(tag.name[1])
            headings.append(Heading(level=level, text=text))
    return headings


def _extract_sections(container: Tag) -> list[dict]:
    """Extract logical sections from the page content."""
    sections = []
    for section in container.find_all(["section", "div"], recursive=False):
        classes = section.get("class", [])
        section_id = section.get("id", "")

        # Try to identify section type
        section_type = _classify_section(section, classes, section_id)
        heading = section.find(re.compile(r"^h[1-6]$"))

        section_data = {
            "type": section_type,
            "id": section_id,
            "classes": classes,
            "heading": heading.get_text(strip=True) if heading else "",
            "html": str(section)[:5000],  # Truncate very large sections
        }
        sections.append(section_data)

    return sections


def _classify_section(el: Tag, classes: list, section_id: str) -> str:
    """Classify a section based on its classes and content."""
    class_str = " ".join(classes).lower() if classes else ""
    id_str = section_id.lower()
    combined = f"{class_str} {id_str}"

    patterns = {
        "hero": ["hero", "banner", "jumbotron", "masthead", "slider"],
        "about": ["about", "uber-uns", "ueber-uns"],
        "services": ["service", "leistung", "angebot", "feature"],
        "testimonials": ["testimonial", "review", "bewertung", "erfahrung"],
        "team": ["team", "mitarbeiter", "staff"],
        "pricing": ["pricing", "preis", "price", "tarif"],
        "contact": ["contact", "kontakt", "cta", "call-to-action"],
        "faq": ["faq", "accordion", "question"],
        "gallery": ["gallery", "galerie", "portfolio"],
        "blog": ["blog", "news", "beitrag", "post"],
        "footer": ["footer", "bottom"],
        "header": ["header", "top-bar", "navbar"],
    }

    for section_type, keywords in patterns.items():
        if any(kw in combined for kw in keywords):
            return section_type

    return "generic"
