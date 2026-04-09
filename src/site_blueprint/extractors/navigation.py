"""Extract navigation menus, header/footer links, breadcrumbs."""

from __future__ import annotations

import logging

from bs4 import BeautifulSoup, Tag

from site_blueprint.models import NavItem, NavigationData
from site_blueprint.utils import normalize_url

logger = logging.getLogger("site_blueprint")


def extract_navigation(soup: BeautifulSoup, base_url: str) -> NavigationData:
    """Extract all navigation structures from the page."""
    nav_data = NavigationData()

    # Primary navigation: look in <nav>, <header>
    nav_data.primary = _extract_primary_nav(soup, base_url)

    # Footer navigation
    nav_data.footer = _extract_footer_nav(soup, base_url)

    # Secondary nav (if different from primary)
    nav_data.secondary = _extract_secondary_nav(soup, base_url)

    # Breadcrumbs
    nav_data.breadcrumbs = _extract_breadcrumbs(soup, base_url)

    return nav_data


def _extract_primary_nav(soup: BeautifulSoup, base_url: str) -> list[NavItem]:
    """Extract the primary navigation menu."""
    # Try specific WordPress/common selectors first
    selectors = [
        "nav.main-navigation",
        "nav.primary-navigation",
        "nav#site-navigation",
        "nav.navbar",
        "#primary-menu",
        ".main-menu",
        "header nav",
        "nav",
    ]

    for selector in selectors:
        nav_el = soup.select_one(selector)
        if nav_el:
            items = _parse_nav_tree(nav_el, base_url)
            if items:
                return items

    return []


def _extract_footer_nav(soup: BeautifulSoup, base_url: str) -> list[NavItem]:
    """Extract footer navigation links."""
    footer = soup.find("footer")
    if not footer:
        footer = soup.select_one(".site-footer, #footer, .footer")
    if not footer:
        return []

    items = []
    for a in footer.find_all("a", href=True):
        text = a.get_text(strip=True)
        href = a.get("href", "")
        if text and href and not href.startswith("#"):
            url = normalize_url(href, base_url)
            if url:
                items.append(NavItem(label=text, url=url))

    return items


def _extract_secondary_nav(soup: BeautifulSoup, base_url: str) -> list[NavItem]:
    """Extract secondary/utility navigation (often in top bar)."""
    selectors = [
        ".secondary-navigation",
        ".top-bar nav",
        ".utility-nav",
        "nav.secondary",
        ".header-top nav",
    ]

    for selector in selectors:
        nav_el = soup.select_one(selector)
        if nav_el:
            items = _parse_nav_tree(nav_el, base_url)
            if items:
                return items
    return []


def _extract_breadcrumbs(soup: BeautifulSoup, base_url: str) -> list[NavItem]:
    """Extract breadcrumb navigation."""
    bc = soup.select_one(
        ".breadcrumb, .breadcrumbs, nav[aria-label*='breadcrumb'], "
        ".woocommerce-breadcrumb, .yoast-breadcrumbs, .rank-math-breadcrumb"
    )
    if not bc:
        return []

    items = []
    for a in bc.find_all("a", href=True):
        text = a.get_text(strip=True)
        href = a.get("href", "")
        if text and href:
            url = normalize_url(href, base_url)
            if url:
                items.append(NavItem(label=text, url=url))

    # Add current page (last non-link text)
    last_text = bc.find_all(["span", "li"])
    if last_text:
        last = last_text[-1]
        if not last.find("a"):
            text = last.get_text(strip=True)
            if text:
                items.append(NavItem(label=text, url=""))

    return items


def _parse_nav_tree(container: Tag, base_url: str) -> list[NavItem]:
    """Parse a nested <ul>/<li> menu into NavItem tree."""
    # Find the top-level <ul>
    ul = container.find("ul")
    if not ul:
        # No <ul> — just extract flat links
        items = []
        for a in container.find_all("a", href=True):
            text = a.get_text(strip=True)
            href = a.get("href", "")
            if text and href and not href.startswith("#"):
                url = normalize_url(href, base_url)
                if url:
                    items.append(NavItem(label=text, url=url))
        return items

    return _parse_ul(ul, base_url)


def _parse_ul(ul: Tag, base_url: str) -> list[NavItem]:
    """Recursively parse <ul> -> list of NavItems with children."""
    items = []
    for li in ul.find_all("li", recursive=False):
        a = li.find("a", recursive=False)
        if not a:
            # Check in immediate children (sometimes wrapped in spans)
            a = li.find("a")
        if not a:
            continue

        text = a.get_text(strip=True)
        href = a.get("href", "")
        url = normalize_url(href, base_url) if href and not href.startswith("#") else ""

        children = []
        sub_ul = li.find("ul")
        if sub_ul:
            children = _parse_ul(sub_ul, base_url)

        if text:
            items.append(NavItem(label=text, url=url, children=children))

    return items
