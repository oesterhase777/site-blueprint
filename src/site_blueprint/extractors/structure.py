"""Detect page types and build site hierarchy."""

from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from site_blueprint.models import PageData, SitemapNode

logger = logging.getLogger("site_blueprint")


def classify_page(soup: BeautifulSoup, url: str, depth: int) -> str:
    """Classify a page type based on URL, content, and HTML structure."""
    path = urlparse(url).path.strip("/").lower()
    body_classes = " ".join(soup.find("body", class_=True).get("class", [])).lower() if soup.find("body", class_=True) else ""
    html_str = str(soup)[:5000].lower()

    # Homepage
    if depth == 0 or not path:
        return "homepage"

    # WordPress body classes
    if "blog" in body_classes or "archive" in body_classes:
        return "archive"
    if "single-post" in body_classes:
        return "post"
    if "page" in body_classes and "page-template" in body_classes:
        return "page"
    if "search" in body_classes:
        return "search"
    if "error404" in body_classes:
        return "404"
    if "category" in body_classes:
        return "category"
    if "tag" in body_classes:
        return "tag"

    # URL-based classification
    url_patterns = {
        "blog": r"blog|news|beitr|artikel",
        "post": r"blog/.+|news/.+|\d{4}/\d{2}/.+",
        "category": r"category|kategorie",
        "tag": r"tag|schlagwort",
        "archive": r"archive|archiv",
        "contact": r"contact|kontakt",
        "about": r"about|ueber-uns|uber-uns",
        "privacy": r"privacy|datenschutz|impressum",
        "legal": r"legal|agb|terms|nutzungsbedingungen",
        "faq": r"faq|haeufige-fragen",
        "product": r"product|produkt|shop",
    }

    for page_type, pattern in url_patterns.items():
        if re.search(pattern, path):
            return page_type

    # Content-based classification
    if soup.find("article") and soup.find("time"):
        return "post"

    return "page"


def build_sitemap(pages: list[PageData], root_url: str) -> SitemapNode:
    """Build a hierarchical sitemap from crawled pages."""
    root = SitemapNode(url=root_url, title="Home", page_type="homepage")

    # Sort pages by URL path depth
    sorted_pages = sorted(pages, key=lambda p: p.path.count("/"))

    node_map: dict[str, SitemapNode] = {"": root, "/": root}

    for page in sorted_pages:
        path = urlparse(page.url).path.strip("/")
        if not path:
            root.title = page.title or "Home"
            root.page_type = page.page_type
            continue

        node = SitemapNode(
            url=page.url,
            title=page.title,
            page_type=page.page_type,
        )

        # Find parent
        parts = path.split("/")
        parent_path = "/".join(parts[:-1])
        parent = node_map.get(parent_path, root)
        parent.children.append(node)
        node_map[path] = node

    return root
