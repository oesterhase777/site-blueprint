"""Extract page metadata: title, description, OG tags, JSON-LD, etc."""

from __future__ import annotations

import json
import logging

from bs4 import BeautifulSoup

from site_blueprint.models import GlobalMetadata, PageData, PageMetadata

logger = logging.getLogger("site_blueprint")


def extract_metadata(soup: BeautifulSoup, page: PageData) -> None:
    """Extract all metadata from the page head."""
    meta = PageMetadata()

    # Title
    title_tag = soup.find("title")
    if title_tag:
        meta.title = title_tag.get_text(strip=True)
        if not page.title:
            page.title = meta.title

    # Meta description
    desc = soup.find("meta", attrs={"name": "description"})
    if desc:
        meta.description = desc.get("content", "")
        if not page.description:
            page.description = meta.description

    # Meta keywords
    keywords = soup.find("meta", attrs={"name": "keywords"})
    if keywords:
        meta.keywords = [k.strip() for k in keywords.get("content", "").split(",") if k.strip()]

    # Open Graph
    for prop in ["og:title", "og:description", "og:image"]:
        tag = soup.find("meta", attrs={"property": prop})
        if tag:
            value = tag.get("content", "")
            if prop == "og:title":
                meta.og_title = value
            elif prop == "og:description":
                meta.og_description = value
            elif prop == "og:image":
                meta.og_image = value

    # Canonical
    canonical = soup.find("link", attrs={"rel": "canonical"})
    if canonical:
        meta.canonical = canonical.get("href", "")

    # Favicon
    favicon = soup.find("link", attrs={"rel": lambda x: x and "icon" in x.lower() if isinstance(x, str) else False})
    if not favicon:
        favicon = soup.find("link", attrs={"rel": ["icon", "shortcut icon"]})
    if favicon:
        meta.favicon = favicon.get("href", "")

    # JSON-LD structured data
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "{}")
            if isinstance(data, list):
                meta.json_ld.extend(data)
            else:
                meta.json_ld.append(data)
        except (json.JSONDecodeError, TypeError):
            pass

    page.metadata = meta


def extract_global_metadata(soup: BeautifulSoup) -> GlobalMetadata:
    """Extract site-wide metadata from the homepage."""
    gm = GlobalMetadata()

    # Site name from OG
    og_site = soup.find("meta", attrs={"property": "og:site_name"})
    if og_site:
        gm.site_name = og_site.get("content", "")

    # Language
    html_tag = soup.find("html")
    if html_tag:
        gm.language = html_tag.get("lang", "")

    # Try JSON-LD for site info
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "{}")
            if isinstance(data, dict):
                if data.get("@type") in ("WebSite", "Organization"):
                    gm.site_name = gm.site_name or data.get("name", "")
                    gm.tagline = data.get("description", "")
        except (json.JSONDecodeError, TypeError):
            pass

    # Logo
    logo = soup.select_one(".custom-logo, .site-logo img, .logo img, header img[src*='logo']")
    if logo:
        gm.logo = logo.get("src", "")

    # Favicon
    favicon = soup.find("link", attrs={"rel": lambda x: x and "icon" in str(x).lower() if x else False})
    if favicon:
        gm.favicon = favicon.get("href", "")

    return gm
