"""HTTP client wrapper with retry, rate limiting, and robots.txt support."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from site_blueprint.config import CrawlConfig

logger = logging.getLogger("site_blueprint")


@dataclass
class FetchResult:
    url: str
    status_code: int
    html: str = ""
    content_type: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    error: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400 and not self.error


class Fetcher:
    def __init__(self, config: CrawlConfig) -> None:
        self.config = config
        self._client: httpx.AsyncClient | None = None
        self._semaphore = asyncio.Semaphore(config.concurrency)
        self._robots: RobotFileParser | None = None
        self._robots_checked = False
        self._last_request_time = 0.0

    async def __aenter__(self) -> Fetcher:
        auth = None
        if self.config.auth:
            auth = httpx.BasicAuth(*self.config.auth)
        self._client = httpx.AsyncClient(
            headers=self.config._headers,
            auth=auth,
            timeout=httpx.Timeout(self.config.timeout),
            follow_redirects=True,
            http2=True,
            limits=httpx.Limits(
                max_connections=self.config.concurrency + 5,
                max_keepalive_connections=self.config.concurrency,
            ),
        )
        return self

    async def __aexit__(self, *args: object) -> None:
        if self._client:
            await self._client.aclose()

    async def _init_robots(self) -> None:
        if self._robots_checked or not self.config.respect_robots:
            return
        self._robots_checked = True
        robots_url = f"{self.config.base_url}/robots.txt"
        try:
            assert self._client is not None
            resp = await self._client.get(robots_url, timeout=10)
            if resp.status_code == 200:
                self._robots = RobotFileParser()
                self._robots.parse(resp.text.splitlines())
                logger.debug("Loaded robots.txt")
        except Exception:
            logger.debug("No robots.txt found or error fetching it")

    def _can_fetch(self, url: str) -> bool:
        if not self._robots or not self.config.respect_robots:
            return True
        return self._robots.can_fetch(self.config.user_agent, url)

    async def _rate_limit(self) -> None:
        if self.config.delay > 0:
            now = asyncio.get_event_loop().time()
            elapsed = now - self._last_request_time
            if elapsed < self.config.delay:
                await asyncio.sleep(self.config.delay - elapsed)
            self._last_request_time = asyncio.get_event_loop().time()

    async def fetch(self, url: str, max_retries: int = 3) -> FetchResult:
        await self._init_robots()

        if not self._can_fetch(url):
            logger.debug(f"Blocked by robots.txt: {url}")
            return FetchResult(url=url, status_code=403, error="Blocked by robots.txt")

        async with self._semaphore:
            await self._rate_limit()
            for attempt in range(max_retries):
                try:
                    assert self._client is not None
                    resp = await self._client.get(url)
                    content_type = resp.headers.get("content-type", "")

                    html = ""
                    if "text/html" in content_type or "application/xhtml" in content_type:
                        html = resp.text

                    return FetchResult(
                        url=str(resp.url),
                        status_code=resp.status_code,
                        html=html,
                        content_type=content_type,
                        headers=dict(resp.headers),
                    )
                except httpx.TimeoutException:
                    logger.warning(f"Timeout fetching {url} (attempt {attempt + 1})")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)
                except httpx.HTTPError as e:
                    logger.warning(f"HTTP error fetching {url}: {e} (attempt {attempt + 1})")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)
                except Exception as e:
                    logger.error(f"Unexpected error fetching {url}: {e}")
                    return FetchResult(url=url, status_code=0, error=str(e))

        return FetchResult(url=url, status_code=0, error="Max retries exceeded")

    async def fetch_binary(self, url: str) -> tuple[bytes, str]:
        """Fetch binary content (for assets). Returns (data, content_type)."""
        async with self._semaphore:
            await self._rate_limit()
            try:
                assert self._client is not None
                resp = await self._client.get(url)
                if resp.status_code == 200:
                    return resp.content, resp.headers.get("content-type", "")
            except Exception as e:
                logger.warning(f"Failed to fetch asset {url}: {e}")
        return b"", ""

    async def fetch_css(self, url: str) -> str:
        """Fetch CSS content."""
        async with self._semaphore:
            await self._rate_limit()
            try:
                assert self._client is not None
                resp = await self._client.get(url)
                if resp.status_code == 200:
                    return resp.text
            except Exception as e:
                logger.debug(f"Failed to fetch CSS {url}: {e}")
        return ""
