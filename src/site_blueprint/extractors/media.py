"""Extract images, videos, and other media references."""

from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from site_blueprint.models import ImageRef, PageData

logger = logging.getLogger("site_blueprint")


def extract_media(soup: BeautifulSoup, page: PageData, base_url: str) -> list[str]:
    """Extract all media references. Returns list of image URLs to download."""
    image_urls: list[str] = []
    seen_srcs: set[str] = set()

    # <img> tags
    for img in soup.find_all("img"):
        src = img.get("src", "") or img.get("data-src", "") or img.get("data-lazy-src", "")
        if not src or src.startswith("data:"):
            continue

        src = urljoin(base_url, src)
        if src in seen_srcs:
            continue
        seen_srcs.add(src)

        ref = ImageRef(
            src=src,
            alt=img.get("alt", ""),
            srcset=img.get("srcset", ""),
        )

        # Try to get dimensions
        width = img.get("width", "")
        height = img.get("height", "")
        if width and width.isdigit():
            ref.width = int(width)
        if height and height.isdigit():
            ref.height = int(height)

        page.images.append(ref)
        image_urls.append(src)

    # Background images from inline styles
    for el in soup.find_all(style=re.compile(r"background")):
        style = el.get("style", "")
        bg_match = re.search(r"url\(['\"]?([^)'\"]+"r")['\"]?\)", style)
        if bg_match:
            bg_url = urljoin(base_url, bg_match.group(1))
            if bg_url not in seen_srcs:
                seen_srcs.add(bg_url)
                page.images.append(ImageRef(src=bg_url, alt="background-image"))
                image_urls.append(bg_url)

    # <figure> with <img>
    for figure in soup.find_all("figure"):
        figcaption = figure.find("figcaption")
        if figcaption:
            img = figure.find("img")
            if img:
                src = img.get("src", "")
                if src:
                    src = urljoin(base_url, src)
                    # Update alt with caption if empty
                    for ref in page.images:
                        if ref.src == src and not ref.alt:
                            ref.alt = figcaption.get_text(strip=True)

    # <source> in <picture>
    for picture in soup.find_all("picture"):
        for source in picture.find_all("source"):
            srcset = source.get("srcset", "")
            if srcset:
                # Parse first URL from srcset
                first_src = srcset.split(",")[0].strip().split(" ")[0]
                if first_src:
                    full_url = urljoin(base_url, first_src)
                    if full_url not in seen_srcs:
                        seen_srcs.add(full_url)
                        image_urls.append(full_url)

    # SVG icons (inline)
    svg_count = len(soup.find_all("svg"))
    if svg_count > 0:
        logger.debug(f"Found {svg_count} inline SVGs")

    # Videos and embeds (don't download, just reference)
    videos = []
    for video in soup.find_all("video"):
        source = video.find("source")
        src = video.get("src", "") or (source.get("src", "") if source else "")
        if src:
            videos.append({"type": "video", "src": urljoin(base_url, src)})

    for iframe in soup.find_all("iframe"):
        src = iframe.get("src", "") or iframe.get("data-src", "")
        if src:
            embed_type = "embed"
            if "youtube" in src or "youtu.be" in src:
                embed_type = "youtube"
            elif "vimeo" in src:
                embed_type = "vimeo"
            elif "maps.google" in src or "google.com/maps" in src:
                embed_type = "google-maps"
            videos.append({"type": embed_type, "src": src})

    return image_urls
