"""WordPress-specific extraction: theme, plugins, blocks, REST API."""

from __future__ import annotations

import json
import logging
import re

from bs4 import BeautifulSoup

from site_blueprint.fetcher import Fetcher
from site_blueprint.models import WordPressData

logger = logging.getLogger("site_blueprint")


def detect_wordpress(soup: BeautifulSoup, headers: dict[str, str]) -> bool:
    """Detect if the site is running WordPress."""
    # Generator meta tag
    generator = soup.find("meta", attrs={"name": "generator"})
    if generator and "wordpress" in (generator.get("content", "") or "").lower():
        return True

    # wp-content or wp-includes in any resource
    html_str = str(soup)
    if "/wp-content/" in html_str or "/wp-includes/" in html_str:
        return True

    # wp-json link
    if soup.find("link", attrs={"rel": "https://api.w.org/"}):
        return True

    # X-Powered-By header
    if "wordpress" in headers.get("x-powered-by", "").lower():
        return True

    return False


def extract_wordpress(soup: BeautifulSoup, html: str) -> WordPressData:
    """Extract WordPress-specific data from the page."""
    wp = WordPressData()

    # Version
    generator = soup.find("meta", attrs={"name": "generator"})
    if generator:
        content = generator.get("content", "")
        version_match = re.search(r"WordPress\s+([\d.]+)", content or "")
        if version_match:
            wp.version = version_match.group(1)

    # Theme
    theme_match = re.search(r"/wp-content/themes/([\w-]+)/", html)
    if theme_match:
        wp.theme = theme_match.group(1)

    # Plugins
    plugin_matches = re.findall(r"/wp-content/plugins/([\w-]+)/", html)
    wp.plugins = sorted(set(plugin_matches))

    # Page builder detection
    wp.page_builder = _detect_page_builder(soup, html)

    # Gutenberg blocks
    wp.block_types = _extract_block_types(html)

    # REST API availability
    api_link = soup.find("link", attrs={"rel": "https://api.w.org/"})
    if api_link:
        wp.rest_api_available = True

    return wp


async def fetch_wp_rest_api(fetcher: Fetcher, base_url: str, wp: WordPressData) -> None:
    """Fetch data from WordPress REST API if available."""
    if not wp.rest_api_available:
        return

    api_base = f"{base_url}/wp-json/wp/v2"

    # Fetch pages
    result = await fetcher.fetch(f"{api_base}/pages?per_page=100")
    if result.ok and result.html:
        try:
            pages_data = json.loads(result.html)
            if isinstance(pages_data, list):
                wp.rest_api_data["pages"] = [
                    {
                        "id": p.get("id"),
                        "title": p.get("title", {}).get("rendered", ""),
                        "slug": p.get("slug", ""),
                        "status": p.get("status", ""),
                        "template": p.get("template", ""),
                        "parent": p.get("parent", 0),
                    }
                    for p in pages_data
                ]
        except json.JSONDecodeError:
            pass

    # Fetch posts
    result = await fetcher.fetch(f"{api_base}/posts?per_page=100")
    if result.ok and result.html:
        try:
            posts_data = json.loads(result.html)
            if isinstance(posts_data, list):
                wp.rest_api_data["posts"] = [
                    {
                        "id": p.get("id"),
                        "title": p.get("title", {}).get("rendered", ""),
                        "slug": p.get("slug", ""),
                        "categories": p.get("categories", []),
                        "tags": p.get("tags", []),
                    }
                    for p in posts_data
                ]
        except json.JSONDecodeError:
            pass

    # Fetch categories
    result = await fetcher.fetch(f"{api_base}/categories?per_page=100")
    if result.ok and result.html:
        try:
            cat_data = json.loads(result.html)
            if isinstance(cat_data, list):
                wp.rest_api_data["categories"] = [
                    {"id": c.get("id"), "name": c.get("name", ""), "slug": c.get("slug", "")}
                    for c in cat_data
                ]
        except json.JSONDecodeError:
            pass

    # Fetch menus (if available via plugin)
    result = await fetcher.fetch(f"{base_url}/wp-json/menus/v1/menus")
    if result.ok and result.html:
        try:
            wp.rest_api_data["menus"] = json.loads(result.html)
        except json.JSONDecodeError:
            pass


def _detect_page_builder(soup: BeautifulSoup, html: str) -> str:
    """Detect which page builder is used."""
    # Elementor
    if "elementor" in html.lower():
        if soup.select_one(".elementor"):
            return "Elementor"

    # Divi
    if "et_pb_" in html:
        return "Divi"

    # WPBakery
    if "vc_" in html and soup.select_one(".vc_row"):
        return "WPBakery"

    # Beaver Builder
    if "fl-builder" in html:
        return "Beaver Builder"

    # Oxygen
    if "oxy-" in html or "ct-section" in html:
        return "Oxygen"

    # Bricks
    if "brxe-" in html:
        return "Bricks"

    # Kadence
    if "kb-row" in html or "kadence" in html.lower():
        return "Kadence"

    return ""


def _extract_block_types(html: str) -> list[str]:
    """Extract Gutenberg block types from HTML comments."""
    blocks = re.findall(r"<!-- wp:(\S+?)(?:\s|/-->|-->)", html)
    return sorted(set(blocks))
