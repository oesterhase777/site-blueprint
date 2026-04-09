"""Extract design tokens: colors, fonts, spacing from CSS."""

from __future__ import annotations

import logging
import re
from collections import Counter
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from site_blueprint.models import DesignTokens

logger = logging.getLogger("site_blueprint")

# Regex patterns for CSS values
HEX_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3,4}){1,2}\b")
RGB_COLOR = re.compile(r"rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[\d.]+\s*)?\)")
HSL_COLOR = re.compile(r"hsla?\(\s*\d+\s*,\s*\d+%\s*,\s*\d+%\s*(?:,\s*[\d.]+\s*)?\)")
CSS_VAR = re.compile(r"--[\w-]+\s*:\s*([^;]+)")
FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;]+)")
FONT_SIZE = re.compile(r"font-size\s*:\s*([^;]+)")
MEDIA_QUERY = re.compile(r"@media[^{]*\(\s*(?:min|max)-width\s*:\s*([\d.]+(?:px|em|rem))\s*\)")
BORDER_RADIUS = re.compile(r"border-radius\s*:\s*([^;]+)")
BOX_SHADOW = re.compile(r"box-shadow\s*:\s*([^;]+)")
SPACING = re.compile(r"(?:margin|padding|gap)\s*:\s*([^;]+)")

# Common named colors to ignore
BORING_COLORS = {
    "#000000", "#000", "#ffffff", "#fff", "#333333", "#333",
    "#666666", "#666", "#999999", "#999", "#cccccc", "#ccc",
    "transparent", "inherit", "initial", "currentColor",
}


def extract_styles(soup: BeautifulSoup, base_url: str) -> tuple[DesignTokens, list[str]]:
    """Extract design tokens from inline styles and linked CSS.

    Returns (DesignTokens, list of CSS URLs to fetch).
    """
    tokens = DesignTokens()
    css_urls: list[str] = []

    # Collect all CSS sources
    all_css = ""

    # Inline <style> blocks
    for style in soup.find_all("style"):
        if style.string:
            all_css += style.string + "\n"

    # Linked stylesheets
    for link in soup.find_all("link", rel="stylesheet"):
        href = link.get("href", "")
        if href:
            css_urls.append(urljoin(base_url, href))

    # Inline styles on elements
    for el in soup.find_all(style=True):
        all_css += el.get("style", "") + ";\n"

    # Parse what we have so far (inline CSS)
    _parse_css_text(all_css, tokens)

    return tokens, css_urls


def merge_css_into_tokens(css_text: str, tokens: DesignTokens) -> None:
    """Parse fetched CSS text and merge into existing tokens."""
    _parse_css_text(css_text, tokens)


def _parse_css_text(css_text: str, tokens: DesignTokens) -> None:
    """Parse CSS text and extract design tokens."""
    if not css_text:
        return

    # CSS Custom Properties
    for match in CSS_VAR.finditer(css_text):
        full_match = match.group(0)
        var_name = full_match.split(":")[0].strip()
        var_value = match.group(1).strip()
        tokens.css_variables[var_name] = var_value

    # Colors
    all_colors: list[str] = []
    for pattern in [HEX_COLOR, RGB_COLOR, HSL_COLOR]:
        all_colors.extend(pattern.findall(css_text))

    # Normalize and count colors
    color_counter = Counter()
    for color in all_colors:
        normalized = _normalize_color(color)
        if normalized and normalized.lower() not in BORING_COLORS:
            color_counter[normalized] += 1

    # Build color palette (top 20 most used colors)
    tokens.color_palette = [color for color, _ in color_counter.most_common(20)]

    # Try to assign semantic color roles
    _assign_color_roles(css_text, tokens)

    # Fonts
    font_families: list[str] = []
    for match in FONT_FAMILY.finditer(css_text):
        family = match.group(1).strip().strip("'\"")
        # Take first font in stack
        first_font = family.split(",")[0].strip().strip("'\"")
        if first_font and first_font.lower() not in ("inherit", "initial", "sans-serif", "serif", "monospace"):
            font_families.append(first_font)

    font_counter = Counter(font_families)
    if font_counter:
        most_common_fonts = font_counter.most_common(3)
        tokens.fonts["primary"] = most_common_fonts[0][0]
        if len(most_common_fonts) > 1:
            tokens.fonts["secondary"] = most_common_fonts[1][0]

    # Detect heading vs body fonts from context
    heading_font_match = re.search(r"h[1-6][^{]*\{[^}]*font-family\s*:\s*([^;]+)", css_text)
    if heading_font_match:
        heading_font = heading_font_match.group(1).split(",")[0].strip().strip("'\"")
        tokens.fonts["heading"] = heading_font

    body_font_match = re.search(r"body[^{]*\{[^}]*font-family\s*:\s*([^;]+)", css_text)
    if body_font_match:
        body_font = body_font_match.group(1).split(",")[0].strip().strip("'\"")
        tokens.fonts["body"] = body_font

    # Font sizes
    sizes = set()
    for match in FONT_SIZE.finditer(css_text):
        size = match.group(1).strip()
        if size and size not in ("inherit", "initial"):
            sizes.add(size)
    tokens.font_sizes = sorted(sizes)

    # Breakpoints
    breakpoints = set()
    for match in MEDIA_QUERY.finditer(css_text):
        breakpoints.add(match.group(1))
    bp_list = sorted(breakpoints, key=lambda x: float(re.sub(r"[^\d.]", "", x) or 0))
    for i, bp in enumerate(bp_list):
        labels = ["xs", "sm", "md", "lg", "xl", "xxl"]
        label = labels[i] if i < len(labels) else f"bp{i}"
        tokens.breakpoints[label] = bp

    # Border radius
    radii = set()
    for match in BORDER_RADIUS.finditer(css_text):
        val = match.group(1).strip()
        if val and val not in ("0", "none", "inherit", "initial"):
            radii.add(val)
    tokens.border_radius = sorted(radii)

    # Box shadows
    shadows = set()
    for match in BOX_SHADOW.finditer(css_text):
        val = match.group(1).strip()
        if val and val not in ("none", "inherit", "initial"):
            shadows.add(val)
    tokens.shadows = list(shadows)[:10]


def _assign_color_roles(css_text: str, tokens: DesignTokens) -> None:
    """Heuristically assign semantic roles to colors."""
    # Background color from body
    body_bg = re.search(r"body[^{]*\{[^}]*background(?:-color)?\s*:\s*([^;]+)", css_text)
    if body_bg:
        color = _extract_first_color(body_bg.group(1))
        if color:
            tokens.colors["background"] = color

    # Text color from body
    body_color = re.search(r"body[^{]*\{[^}]*(?<!background-)color\s*:\s*([^;]+)", css_text)
    if body_color:
        color = _extract_first_color(body_color.group(1))
        if color:
            tokens.colors["text"] = color

    # Primary/accent from links and buttons
    link_color = re.search(r"a[^{]*\{[^}]*(?<!background-)color\s*:\s*([^;]+)", css_text)
    if link_color:
        color = _extract_first_color(link_color.group(1))
        if color and color.lower() not in BORING_COLORS:
            tokens.colors["primary"] = color

    btn_bg = re.search(r"\.btn|button[^{]*\{[^}]*background(?:-color)?\s*:\s*([^;]+)", css_text)
    if btn_bg:
        color = _extract_first_color(btn_bg.group(1))
        if color and color.lower() not in BORING_COLORS:
            tokens.colors["accent"] = color

    # Fill from palette if roles not found
    if tokens.color_palette:
        if "primary" not in tokens.colors:
            tokens.colors["primary"] = tokens.color_palette[0]
        if "accent" not in tokens.colors and len(tokens.color_palette) > 1:
            tokens.colors["accent"] = tokens.color_palette[1]


def _normalize_color(color: str) -> str:
    """Normalize a color value to a consistent format."""
    color = color.strip().lower()
    # Expand 3-char hex to 6-char
    if re.match(r"^#[0-9a-f]{3}$", color):
        color = f"#{color[1]*2}{color[2]*2}{color[3]*2}"
    return color


def _extract_first_color(value: str) -> str:
    """Extract the first color value from a CSS property value."""
    for pattern in [HEX_COLOR, RGB_COLOR, HSL_COLOR]:
        match = pattern.search(value)
        if match:
            return _normalize_color(match.group(0))
    return ""
