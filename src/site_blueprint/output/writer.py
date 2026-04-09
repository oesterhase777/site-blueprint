"""Write the blueprint output directory."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime

from site_blueprint.models import SiteBlueprint
from site_blueprint.utils import extract_domain_name, url_to_filepath

logger = logging.getLogger("site_blueprint")


def write_blueprint(blueprint: SiteBlueprint, output_dir: str) -> None:
    """Write the complete blueprint to the output directory."""
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.join(output_dir, "pages"), exist_ok=True)

    # 1. Write individual page markdown files
    _write_pages(blueprint, output_dir)

    # 2. Write navigation.json
    _write_json(
        os.path.join(output_dir, "navigation.json"),
        blueprint.navigation.model_dump(),
    )

    # 3. Write styles.json
    _write_json(
        os.path.join(output_dir, "styles.json"),
        blueprint.styles.model_dump(),
    )

    # 4. Write sitemap.json
    if blueprint.sitemap:
        _write_json(
            os.path.join(output_dir, "sitemap.json"),
            blueprint.sitemap.model_dump(),
        )

    # 5. Write forms.json
    all_forms = []
    for page in blueprint.pages:
        for form in page.forms:
            all_forms.append({
                "page_url": page.url,
                "page_title": page.title,
                **form.model_dump(),
            })
    if all_forms:
        _write_json(os.path.join(output_dir, "forms.json"), all_forms)

    # 6. Write wordpress.json (if applicable)
    if blueprint.wordpress:
        _write_json(
            os.path.join(output_dir, "wordpress.json"),
            blueprint.wordpress.model_dump(),
        )

    # 7. Write asset manifest
    if blueprint.asset_manifest:
        _write_json(
            os.path.join(output_dir, "assets", "images", "_manifest.json"),
            blueprint.asset_manifest,
        )

    # 8. Write master site_blueprint.json
    _write_master_blueprint(blueprint, output_dir)

    # 9. Write README
    _write_readme(blueprint, output_dir)

    logger.info(f"Blueprint written to: {output_dir}")


def _write_pages(blueprint: SiteBlueprint, output_dir: str) -> None:
    """Write individual page markdown files with YAML frontmatter."""
    pages_dir = os.path.join(output_dir, "pages")

    for page in blueprint.pages:
        filepath = url_to_filepath(page.url, blueprint.domain)
        if not filepath:
            filepath = "index"

        md_path = os.path.join(pages_dir, f"{filepath}.md")
        os.makedirs(os.path.dirname(md_path), exist_ok=True)

        # Build frontmatter
        frontmatter = {
            "url": page.url,
            "title": page.title,
            "page_type": page.page_type,
            "description": page.description,
        }

        if page.images:
            frontmatter["images"] = [
                {"src": img.local_path or img.src, "alt": img.alt}
                for img in page.images[:20]  # Limit to first 20
            ]

        if page.ctas:
            frontmatter["ctas"] = [
                {"text": cta.text, "url": cta.url, "style": cta.style}
                for cta in page.ctas
            ]

        if page.metadata.json_ld:
            frontmatter["structured_data"] = page.metadata.json_ld

        # Write markdown with frontmatter
        content = _format_frontmatter(frontmatter)
        content += "\n\n"
        content += page.content_markdown or f"# {page.title}\n\n*(No content extracted)*"

        with open(md_path, "w", encoding="utf-8") as f:
            f.write(content)


def _write_master_blueprint(blueprint: SiteBlueprint, output_dir: str) -> None:
    """Write the master site_blueprint.json."""
    master = {
        "_meta": {
            "tool": "site-blueprint",
            "version": "1.0.0",
            "description": (
                "Complete structural blueprint of a website for AI-assisted rebuilding. "
                "Use this file together with the pages/ directory, styles.json, and navigation.json "
                "to recreate this website with any modern framework."
            ),
            "crawled_at": blueprint.crawled_at.isoformat(),
            "source_url": blueprint.source_url,
            "total_pages": blueprint.total_pages,
            "instructions": (
                "To rebuild this site:\n"
                "1. Use styles.json for design tokens (colors, fonts, spacing)\n"
                "2. Use navigation.json for menu structure\n"
                "3. Use pages/ directory for content (markdown with frontmatter)\n"
                "4. Use sitemap.json for page hierarchy\n"
                "5. Use assets/images/ for visual content\n"
                "6. If wordpress.json exists, it contains CMS-specific structure data"
            ),
        },
        "site": {
            "domain": blueprint.domain,
            "name": blueprint.global_metadata.site_name,
            "tagline": blueprint.global_metadata.tagline,
            "language": blueprint.global_metadata.language,
            "logo": blueprint.global_metadata.logo,
            "favicon": blueprint.global_metadata.favicon,
        },
        "pages_summary": [
            {
                "url": p.url,
                "title": p.title,
                "page_type": p.page_type,
                "description": p.description,
                "headings": [h.model_dump() for h in p.headings],
                "images_count": len(p.images),
                "forms_count": len(p.forms),
                "ctas": [c.model_dump() for c in p.ctas],
                "sections": [
                    {"type": s.get("type", ""), "heading": s.get("heading", "")}
                    for s in p.sections
                ],
            }
            for p in blueprint.pages
        ],
        "navigation": blueprint.navigation.model_dump(),
        "styles": blueprint.styles.model_dump(),
        "sitemap": blueprint.sitemap.model_dump() if blueprint.sitemap else None,
        "wordpress": blueprint.wordpress.model_dump() if blueprint.wordpress else None,
        "assets_count": len(blueprint.asset_manifest),
    }

    _write_json(os.path.join(output_dir, "site_blueprint.json"), master)


def _write_readme(blueprint: SiteBlueprint, output_dir: str) -> None:
    """Write a human-readable README for the blueprint."""
    domain = extract_domain_name(blueprint.source_url)
    wp_info = ""
    if blueprint.wordpress:
        wp_info = f"""
## WordPress Info
- **Theme:** {blueprint.wordpress.theme}
- **Page Builder:** {blueprint.wordpress.page_builder or 'None detected'}
- **Plugins:** {', '.join(blueprint.wordpress.plugins[:10]) or 'None detected'}
- **Gutenberg Blocks:** {', '.join(blueprint.wordpress.block_types[:10]) or 'None'}
- **REST API:** {'Available' if blueprint.wordpress.rest_api_available else 'Not available'}
"""

    colors_info = ""
    if blueprint.styles.colors:
        colors_info = "\n".join(f"  - **{k}:** `{v}`" for k, v in blueprint.styles.colors.items())

    fonts_info = ""
    if blueprint.styles.fonts:
        fonts_info = "\n".join(f"  - **{k}:** {v}" for k, v in blueprint.styles.fonts.items())

    page_types = {}
    for p in blueprint.pages:
        page_types[p.page_type] = page_types.get(p.page_type, 0) + 1
    page_type_info = "\n".join(f"  - {t}: {c}" for t, c in sorted(page_types.items()))

    readme = f"""# Site Blueprint: {domain}

> Generated by [site-blueprint](https://github.com/felge/site-blueprint) on {blueprint.crawled_at.strftime('%Y-%m-%d %H:%M')}

## Overview
- **Source:** {blueprint.source_url}
- **Pages crawled:** {blueprint.total_pages}
- **Assets downloaded:** {len(blueprint.asset_manifest)}
- **Language:** {blueprint.global_metadata.language or 'Not detected'}

## Page Types
{page_type_info}
{wp_info}
## Design Tokens

### Colors
{colors_info or '  No semantic colors detected'}

### Fonts
{fonts_info or '  No fonts detected'}

## Directory Structure
```
{os.path.basename(output_dir)}/
├── site_blueprint.json    # Master file with all data
├── pages/                 # Page content as Markdown
├── assets/images/         # Downloaded images
├── styles.json            # Design tokens
├── navigation.json        # Menu structures
├── sitemap.json          # Page hierarchy
├── forms.json            # Extracted forms
└── README.md             # This file
```

## How to Use This Blueprint

### With Claude / Opus
Feed `site_blueprint.json` along with the pages/ content to Claude and ask it to rebuild
the site using your preferred framework (Next.js, Astro, etc.).

### With v0.dev
Upload `site_blueprint.json` and reference specific pages from the pages/ directory.
The design tokens in `styles.json` help maintain visual consistency.

### Manual Rebuild
1. Start with `navigation.json` for site structure
2. Use `styles.json` for your CSS/design system
3. Convert each page from `pages/*.md` to your template format
4. Reference `assets/images/` for media content
"""

    with open(os.path.join(output_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)


def _write_json(path: str, data: dict | list) -> None:
    """Write JSON data to a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def _format_frontmatter(data: dict) -> str:
    """Format a dict as YAML-like frontmatter."""
    lines = ["---"]
    for key, value in data.items():
        if isinstance(value, list):
            if not value:
                continue
            lines.append(f"{key}:")
            for item in value:
                if isinstance(item, dict):
                    first = True
                    for k, v in item.items():
                        prefix = "  - " if first else "    "
                        lines.append(f"{prefix}{k}: {_yaml_escape(v)}")
                        first = False
                else:
                    lines.append(f"  - {_yaml_escape(item)}")
        elif isinstance(value, dict):
            if not value:
                continue
            lines.append(f"{key}:")
            for k, v in value.items():
                lines.append(f"  {k}: {_yaml_escape(v)}")
        else:
            if value:
                lines.append(f"{key}: {_yaml_escape(value)}")
    lines.append("---")
    return "\n".join(lines)


def _yaml_escape(value) -> str:
    """Escape a value for YAML frontmatter."""
    if value is None:
        return ""
    s = str(value)
    if any(c in s for c in (":", "#", "'", '"', "\n", "[", "]", "{", "}")):
        return f'"{s}"'
    return s
