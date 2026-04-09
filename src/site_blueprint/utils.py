"""Shared utilities for URL handling, logging, etc."""

from __future__ import annotations

import logging
import re
from urllib.parse import urljoin, urlparse, urlunparse

logger = logging.getLogger("site_blueprint")

SKIP_EXTENSIONS = {
    ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".mp3", ".mp4", ".avi", ".mov", ".wmv", ".flv",
    ".exe", ".dmg", ".iso", ".bin",
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp", ".avif"}

ASSET_EXTENSIONS = IMAGE_EXTENSIONS | {".css", ".js", ".woff", ".woff2", ".ttf", ".eot", ".otf"}


def normalize_url(url: str, base_url: str = "") -> str:
    """Normalize a URL: resolve relative, strip fragment, lowercase scheme/host."""
    if base_url:
        url = urljoin(base_url, url)
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return ""
    # Strip fragment, normalize
    normalized = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/") or "/",
        parsed.params,
        parsed.query,
        "",  # no fragment
    ))
    return normalized


def is_same_domain(url: str, domain: str) -> bool:
    """Check if URL belongs to the same domain."""
    parsed = urlparse(url)
    url_domain = parsed.netloc.lower()
    domain = domain.lower()
    return url_domain == domain or url_domain.endswith("." + domain)


def should_skip_url(url: str) -> bool:
    """Check if URL should be skipped based on extension."""
    parsed = urlparse(url)
    path = parsed.path.lower()
    return any(path.endswith(ext) for ext in SKIP_EXTENSIONS)


def is_image_url(url: str) -> bool:
    """Check if URL points to an image."""
    parsed = urlparse(url)
    path = parsed.path.lower()
    return any(path.endswith(ext) for ext in IMAGE_EXTENSIONS)


def url_to_filepath(url: str, domain: str) -> str:
    """Convert a URL to a relative file path for output."""
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        return "index"
    # Clean up path
    path = re.sub(r"[^\w/\-.]", "_", path)
    path = path.rstrip("/")
    return path


def setup_logging(verbose: bool = False) -> None:
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def clean_text(text: str) -> str:
    """Clean whitespace from extracted text."""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_domain_name(url: str) -> str:
    """Extract readable domain name from URL."""
    parsed = urlparse(url)
    domain = parsed.netloc
    # Remove www prefix
    if domain.startswith("www."):
        domain = domain[4:]
    return domain
