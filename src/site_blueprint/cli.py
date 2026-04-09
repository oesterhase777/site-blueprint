"""CLI entry point for site-blueprint."""

from __future__ import annotations

import asyncio
import sys
import time

import click

from site_blueprint import __version__
from site_blueprint.config import CrawlConfig
from site_blueprint.crawler import crawl
from site_blueprint.output.writer import write_blueprint
from site_blueprint.utils import setup_logging


@click.command()
@click.argument("url")
@click.option("-o", "--output", default="", help="Output directory (default: blueprint_{domain})")
@click.option("--depth", default=50, help="Max crawl depth", show_default=True)
@click.option("--max-pages", default=500, help="Max pages to crawl", show_default=True)
@click.option("--concurrency", default=5, help="Concurrent requests", show_default=True)
@click.option("--delay", default=0.3, help="Delay between requests (seconds)", show_default=True)
@click.option("--no-assets", is_flag=True, help="Skip downloading images/assets")
@click.option("--max-asset-size", default=10, help="Max asset size in MB", show_default=True)
@click.option("--user-agent", default="", help="Custom User-Agent string")
@click.option("--auth", default="", help="Basic auth as user:pass")
@click.option("--no-robots", is_flag=True, help="Ignore robots.txt")
@click.option("--timeout", default=30.0, help="Request timeout in seconds", show_default=True)
@click.option("-v", "--verbose", is_flag=True, help="Verbose output")
@click.version_option(version=__version__)
def main(
    url: str,
    output: str,
    depth: int,
    max_pages: int,
    concurrency: int,
    delay: float,
    no_assets: bool,
    max_asset_size: int,
    user_agent: str,
    auth: str,
    no_robots: bool,
    timeout: float,
    verbose: bool,
) -> None:
    """Crawl a website and generate an AI-ready blueprint.

    URL is the website to crawl (e.g., https://example.com).

    The blueprint includes page content (markdown), navigation structure,
    design tokens (colors, fonts), images, and WordPress-specific data.

    Output is optimized for rebuilding the site with AI tools like
    Claude, v0.dev, or any modern framework.
    """
    # Ensure URL has scheme
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    setup_logging(verbose)

    # Parse auth
    auth_tuple = None
    if auth:
        parts = auth.split(":", 1)
        if len(parts) == 2:
            auth_tuple = (parts[0], parts[1])
        else:
            click.echo("Error: --auth must be in format user:pass", err=True)
            sys.exit(1)

    config = CrawlConfig(
        start_url=url,
        output_dir=output,
        max_depth=depth,
        max_pages=max_pages,
        concurrency=concurrency,
        delay=delay,
        download_assets=not no_assets,
        max_asset_size_mb=max_asset_size,
        user_agent=user_agent or CrawlConfig.user_agent,
        auth=auth_tuple,
        respect_robots=not no_robots,
        timeout=timeout,
        verbose=verbose,
    )

    click.echo(f"\n  Site Blueprint v{__version__}")
    click.echo(f"  Target: {url}")
    click.echo(f"  Output: {config.output_dir}")
    click.echo(f"  Max pages: {max_pages} | Concurrency: {concurrency} | Delay: {delay}s")
    click.echo()

    start_time = time.time()

    try:
        blueprint = asyncio.run(crawl(config))
    except KeyboardInterrupt:
        click.echo("\nCrawl interrupted by user.")
        sys.exit(1)
    except Exception as e:
        click.echo(f"\nError during crawl: {e}", err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)

    # Write output
    write_blueprint(blueprint, config.output_dir)

    elapsed = time.time() - start_time

    click.echo(f"\n  Done in {elapsed:.1f}s")
    click.echo(f"  Pages: {blueprint.total_pages}")
    click.echo(f"  Assets: {len(blueprint.asset_manifest)}")
    if blueprint.wordpress:
        click.echo(f"  WordPress: {blueprint.wordpress.theme} (v{blueprint.wordpress.version})")
    click.echo(f"  Output: {config.output_dir}/")
    click.echo()


if __name__ == "__main__":
    main()
