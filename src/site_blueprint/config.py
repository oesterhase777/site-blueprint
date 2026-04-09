"""Configuration for crawl sessions."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class CrawlConfig:
    start_url: str
    output_dir: str = ""
    max_depth: int = 50
    max_pages: int = 500
    concurrency: int = 5
    delay: float = 0.3
    download_assets: bool = True
    wp_mode: bool = True  # auto-detect by default
    user_agent: str = (
        "Mozilla/5.0 (compatible; SiteBlueprintBot/1.0; +https://github.com/felge/site-blueprint)"
    )
    auth: tuple[str, str] | None = None
    max_asset_size_mb: int = 10
    respect_robots: bool = True
    verbose: bool = False
    include_external_assets: bool = False
    timeout: float = 30.0
    _headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.output_dir:
            domain = urlparse(self.start_url).netloc.replace(":", "_")
            self.output_dir = f"blueprint_{domain}"
        self._headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }

    @property
    def domain(self) -> str:
        return urlparse(self.start_url).netloc

    @property
    def base_url(self) -> str:
        parsed = urlparse(self.start_url)
        return f"{parsed.scheme}://{parsed.netloc}"
