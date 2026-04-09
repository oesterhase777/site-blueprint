"""Core async crawler - the heart of site-blueprint."""

from __future__ import annotations

import asyncio
import logging
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from tqdm import tqdm

from site_blueprint.config import CrawlConfig
from site_blueprint.downloaders.assets import AssetDownloader
from site_blueprint.extractors.content import extract_content
from site_blueprint.extractors.forms import extract_forms
from site_blueprint.extractors.media import extract_media
from site_blueprint.extractors.metadata import extract_global_metadata, extract_metadata
from site_blueprint.extractors.navigation import extract_navigation
from site_blueprint.extractors.structure import build_sitemap, classify_page
from site_blueprint.extractors.styles import extract_styles, merge_css_into_tokens
from site_blueprint.extractors.wordpress import (
    detect_wordpress,
    extract_wordpress,
    fetch_wp_rest_api,
)
from site_blueprint.fetcher import Fetcher
from site_blueprint.models import PageData, SiteBlueprint
from site_blueprint.parsers.html_to_md import html_to_markdown
from site_blueprint.utils import (
    extract_domain_name,
    is_same_domain,
    normalize_url,
    should_skip_url,
)

logger = logging.getLogger("site_blueprint")


async def crawl(config: CrawlConfig) -> SiteBlueprint:
    """Crawl a website and return a complete SiteBlueprint."""
    blueprint = SiteBlueprint(
        domain=config.domain,
        source_url=config.start_url,
    )

    seen_urls: set[str] = set()
    queue: asyncio.Queue[tuple[str, int]] = asyncio.Queue()
    all_image_urls: list[str] = []
    all_css_urls: list[str] = []
    css_fetched: set[str] = set()
    is_wordpress = False
    pages_crawled = 0

    # Start with the root URL
    start_normalized = normalize_url(config.start_url)
    queue.put_nowait((start_normalized, 0))
    seen_urls.add(start_normalized)

    pbar = tqdm(desc="Crawling pages", unit="page", dynamic_ncols=True)

    async with Fetcher(config) as fetcher:
        while not queue.empty() and pages_crawled < config.max_pages:
            url, depth = await queue.get()

            if depth > config.max_depth:
                queue.task_done()
                continue

            # Fetch the page
            result = await fetcher.fetch(url)
            if not result.ok:
                logger.debug(f"Failed: {url} ({result.status_code})")
                queue.task_done()
                pbar.update(1)
                continue

            if not result.html:
                queue.task_done()
                pbar.update(1)
                continue

            # Parse HTML
            soup = BeautifulSoup(result.html, "lxml")

            # Create page data
            parsed = urlparse(url)
            page = PageData(
                url=url,
                path=parsed.path or "/",
                depth=depth,
                status_code=result.status_code,
            )

            # Run all extractors
            extract_metadata(soup, page)
            extract_content(soup, page)
            extract_forms(soup, page, config.base_url)

            # Media extraction
            image_urls = extract_media(soup, page, config.base_url)
            all_image_urls.extend(image_urls)

            # Style extraction (collect CSS URLs for later)
            tokens, css_urls = extract_styles(soup, config.base_url)
            for css_url in css_urls:
                if css_url not in css_fetched:
                    all_css_urls.append(css_url)
                    css_fetched.add(css_url)

            # Merge inline style tokens into blueprint
            if tokens.color_palette or tokens.css_variables:
                _merge_tokens(blueprint.styles, tokens)

            # Navigation (extract from first page / homepage)
            if depth == 0:
                blueprint.navigation = extract_navigation(soup, config.base_url)
                blueprint.global_metadata = extract_global_metadata(soup)

            # Also extract page-level nav for breadcrumbs
            page_nav = extract_navigation(soup, config.base_url)
            page.navigation = page_nav

            # WordPress detection (on first page)
            if depth == 0:
                is_wordpress = detect_wordpress(soup, result.headers)
                if is_wordpress:
                    logger.info("WordPress detected!")
                    blueprint.wordpress = extract_wordpress(soup, result.html)

            # Classify page type
            page.page_type = classify_page(soup, url, depth)

            # Convert content to markdown
            page.content_markdown = html_to_markdown(page.content_html)

            # Discover internal links
            for a_tag in soup.find_all("a", href=True):
                href = a_tag.get("href", "")
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue

                link_url = normalize_url(href, url)
                if not link_url:
                    continue

                if not is_same_domain(link_url, config.domain):
                    continue

                if should_skip_url(link_url):
                    continue

                if link_url not in seen_urls:
                    seen_urls.add(link_url)
                    queue.put_nowait((link_url, depth + 1))

                page.internal_links.append(link_url)

            blueprint.pages.append(page)
            pages_crawled += 1
            pbar.set_postfix(queued=queue.qsize())
            pbar.update(1)

            queue.task_done()

        pbar.close()

        # Fetch CSS files for design token extraction
        if all_css_urls:
            logger.info(f"Fetching {len(all_css_urls)} CSS files for design analysis...")
            for css_url in all_css_urls:
                css_text = await fetcher.fetch_css(css_url)
                if css_text:
                    merge_css_into_tokens(css_text, blueprint.styles)

        # WordPress REST API data
        if is_wordpress and blueprint.wordpress:
            logger.info("Fetching WordPress REST API data...")
            await fetch_wp_rest_api(fetcher, config.base_url, blueprint.wordpress)

        # Download assets
        if config.download_assets and all_image_urls:
            downloader = AssetDownloader(config, fetcher)
            blueprint.asset_manifest = await downloader.download_all(all_image_urls)

            # Update image references with local paths
            for page in blueprint.pages:
                for img in page.images:
                    if img.src in blueprint.asset_manifest:
                        img.local_path = blueprint.asset_manifest[img.src]

    # Build sitemap
    blueprint.sitemap = build_sitemap(blueprint.pages, config.start_url)
    blueprint.total_pages = len(blueprint.pages)

    logger.info(f"Crawl complete: {blueprint.total_pages} pages, {len(blueprint.asset_manifest)} assets")

    return blueprint


def _merge_tokens(target, source):
    """Merge source design tokens into target."""
    for color in source.color_palette:
        if color not in target.color_palette:
            target.color_palette.append(color)
    target.colors.update(source.colors)
    target.fonts.update(source.fonts)
    target.css_variables.update(source.css_variables)
    for size in source.font_sizes:
        if size not in target.font_sizes:
            target.font_sizes.append(size)
    target.breakpoints.update(source.breakpoints)
    for r in source.border_radius:
        if r not in target.border_radius:
            target.border_radius.append(r)
    for s in source.shadows:
        if s not in target.shadows:
            target.shadows.append(s)
