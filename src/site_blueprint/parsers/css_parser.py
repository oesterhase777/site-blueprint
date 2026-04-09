"""CSS parsing for design token extraction."""

from __future__ import annotations

import logging
import re

logger = logging.getLogger("site_blueprint")


def parse_css_file(css_text: str) -> dict:
    """Parse a CSS file and extract structured data."""
    result = {
        "custom_properties": {},
        "font_faces": [],
        "keyframes": [],
        "rules_count": 0,
    }

    if not css_text:
        return result

    # Extract @font-face declarations
    font_faces = re.findall(
        r"@font-face\s*\{([^}]+)\}",
        css_text,
        re.DOTALL,
    )
    for ff in font_faces:
        family_match = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", ff)
        src_match = re.search(r"src\s*:\s*([^;]+)", ff)
        if family_match:
            result["font_faces"].append({
                "family": family_match.group(1).strip(),
                "src": src_match.group(1).strip() if src_match else "",
            })

    # Extract :root custom properties
    root_match = re.search(r":root\s*\{([^}]+)\}", css_text, re.DOTALL)
    if root_match:
        root_content = root_match.group(1)
        for prop_match in re.finditer(r"(--[\w-]+)\s*:\s*([^;]+)", root_content):
            result["custom_properties"][prop_match.group(1)] = prop_match.group(2).strip()

    # Count rules (rough estimate)
    result["rules_count"] = css_text.count("{")

    return result
