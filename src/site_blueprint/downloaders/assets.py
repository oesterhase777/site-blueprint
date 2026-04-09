"""Async asset downloader with deduplication."""

from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import aiofiles

from site_blueprint.config import CrawlConfig
from site_blueprint.fetcher import Fetcher

logger = logging.getLogger("site_blueprint")


class AssetDownloader:
    def __init__(self, config: CrawlConfig, fetcher: Fetcher) -> None:
        self.config = config
        self.fetcher = fetcher
        self._downloaded: dict[str, str] = {}  # url -> local path
        self._semaphore = asyncio.Semaphore(config.concurrency)
        self._output_dir = os.path.join(config.output_dir, "assets", "images")

    async def download_all(self, urls: list[str]) -> dict[str, str]:
        """Download all asset URLs. Returns mapping of URL -> local path."""
        os.makedirs(self._output_dir, exist_ok=True)

        # Deduplicate
        unique_urls = [u for u in dict.fromkeys(urls) if u not in self._downloaded]

        if not unique_urls:
            return self._downloaded

        logger.info(f"Downloading {len(unique_urls)} assets...")

        tasks = [self._download_one(url) for url in unique_urls]
        await asyncio.gather(*tasks, return_exceptions=True)

        return self._downloaded

    async def _download_one(self, url: str) -> None:
        """Download a single asset."""
        async with self._semaphore:
            try:
                data, content_type = await self.fetcher.fetch_binary(url)
                if not data:
                    return

                # Check size limit
                max_bytes = self.config.max_asset_size_mb * 1024 * 1024
                if len(data) > max_bytes:
                    logger.debug(f"Skipping {url} - too large ({len(data)} bytes)")
                    return

                # Determine filename
                filename = _url_to_filename(url)
                filepath = os.path.join(self._output_dir, filename)

                # Ensure unique filename
                if os.path.exists(filepath):
                    base, ext = os.path.splitext(filepath)
                    counter = 1
                    while os.path.exists(filepath):
                        filepath = f"{base}_{counter}{ext}"
                        counter += 1

                async with aiofiles.open(filepath, "wb") as f:
                    await f.write(data)

                # Store relative path from output root
                rel_path = os.path.relpath(filepath, self.config.output_dir)
                self._downloaded[url] = rel_path
                logger.debug(f"Downloaded: {url} -> {rel_path}")

            except Exception as e:
                logger.warning(f"Failed to download {url}: {e}")


def _url_to_filename(url: str) -> str:
    """Convert URL to a safe filename."""
    parsed = urlparse(url)
    path = parsed.path
    filename = os.path.basename(path)

    if not filename:
        filename = "asset"

    # Clean filename
    filename = re.sub(r"[^\w.\-]", "_", filename)

    # Ensure it has an extension
    if "." not in filename:
        filename += ".bin"

    # Truncate if too long
    if len(filename) > 100:
        name, ext = os.path.splitext(filename)
        filename = name[:96] + ext

    return filename
