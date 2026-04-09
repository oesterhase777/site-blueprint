"""HTML to Markdown conversion with WordPress-aware handling."""

from __future__ import annotations

import re

from markdownify import MarkdownConverter, markdownify


class BlueprintConverter(MarkdownConverter):
    """Custom markdown converter with better handling of common patterns."""

    def convert_table(self, el, text, convert_as_inline):
        """Preserve tables as markdown tables."""
        return super().convert_table(el, text, convert_as_inline)

    def convert_figure(self, el, text, convert_as_inline):
        """Handle <figure> with figcaption."""
        img = el.find("img")
        figcaption = el.find("figcaption")
        if img:
            src = img.get("src", "")
            alt = img.get("alt", "")
            if figcaption:
                alt = figcaption.get_text(strip=True) or alt
            return f"\n\n![{alt}]({src})\n\n"
        return text

    def convert_iframe(self, el, text, convert_as_inline):
        """Handle embedded content."""
        src = el.get("src", "")
        if "youtube" in src or "youtu.be" in src:
            return f"\n\n[YouTube Video]({src})\n\n"
        if "vimeo" in src:
            return f"\n\n[Vimeo Video]({src})\n\n"
        return f"\n\n[Embed]({src})\n\n"


def html_to_markdown(html: str) -> str:
    """Convert HTML content to clean Markdown."""
    if not html:
        return ""

    # Pre-clean: remove WordPress block comments
    html = re.sub(r"<!--\s*/?wp:\S+.*?-->", "", html, flags=re.DOTALL)

    md = markdownify(
        html,
        heading_style="ATX",
        bullets="-",
        strip=["script", "style", "noscript"],
        convert=["p", "h1", "h2", "h3", "h4", "h5", "h6",
                 "a", "img", "strong", "em", "ul", "ol", "li",
                 "blockquote", "code", "pre", "table", "thead",
                 "tbody", "tr", "th", "td", "br", "hr",
                 "figure", "figcaption"],
    )

    # Post-clean
    # Remove excessive blank lines
    md = re.sub(r"\n{4,}", "\n\n\n", md)
    # Remove trailing whitespace
    md = "\n".join(line.rstrip() for line in md.splitlines())
    # Strip leading/trailing whitespace
    md = md.strip()

    return md
