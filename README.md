# Site Blueprint

> Crawl any website and generate an AI-ready blueprint for rebuilding it with Claude, v0.dev, or any modern framework.

Site Blueprint is a comprehensive web crawler that extracts **everything** from a website -- content, images, navigation, design tokens, forms, and WordPress-specific data -- and outputs it in a structured format optimized for AI-assisted site rebuilding.

## Features

- **Full Content Extraction** -- Pages converted to clean Markdown with YAML frontmatter
- **Navigation & Menu Structure** -- Primary, secondary, footer menus as nested JSON trees
- **Design Token Extraction** -- Colors, fonts, spacing, breakpoints, CSS variables
- **Image & Asset Download** -- All images downloaded with URL-to-path manifest
- **WordPress-Specific** -- Theme, plugins, page builder detection, Gutenberg blocks, REST API data
- **Form & CTA Extraction** -- Contact forms, newsletter signups, call-to-action buttons
- **Site Architecture** -- Page type classification, sitemap hierarchy, internal link mapping
- **Async & Fast** -- Concurrent crawling with configurable rate limiting
- **Respectful** -- Honors robots.txt, configurable delays, polite user agent

## Installation

```bash
pip install -e .
```

Or with uv:
```bash
uv pip install -e .
```

## Quick Start

```bash
# Crawl a website
site-blueprint https://example.com

# With custom options
site-blueprint https://example.com -o ./my-blueprint --max-pages 100 --concurrency 3

# Skip image downloads (faster)
site-blueprint https://example.com --no-assets

# Verbose output for debugging
site-blueprint https://example.com -v
```

## Output Structure

```
blueprint_example.com/
├── site_blueprint.json    # Master file -- complete structured data
├── pages/                 # Individual pages as Markdown
│   ├── index.md          # Homepage
│   ├── about.md
│   ├── blog/
│   │   ├── first-post.md
│   │   └── second-post.md
│   └── contact.md
├── assets/
│   └── images/           # Downloaded images
│       ├── logo.png
│       ├── hero.jpg
│       └── _manifest.json # URL -> local path mapping
├── styles.json           # Design tokens (colors, fonts, spacing)
├── navigation.json       # Menu structures (primary, footer, breadcrumbs)
├── sitemap.json          # Page hierarchy tree
├── forms.json            # All extracted forms
├── wordpress.json        # WordPress-specific data (if detected)
└── README.md             # Human-readable summary
```

## Using the Blueprint with AI

### With Claude / Opus

```
I want to rebuild this website using Next.js and Tailwind CSS.
Here is the complete site blueprint:

[Paste site_blueprint.json]

Start with the homepage and use the design tokens from styles.json.
The navigation structure is in navigation.json.
```

### With v0.dev

Upload `site_blueprint.json` and reference specific pages:

```
Create a landing page based on this site blueprint.
Use these colors: [paste from styles.json colors]
Navigation structure: [paste from navigation.json]
Homepage content: [paste from pages/index.md]
```

### Manual Rebuild

1. Start with `navigation.json` for site structure
2. Use `styles.json` to configure your CSS/design system
3. Convert each `pages/*.md` to your template format
4. Drop in images from `assets/images/`

## CLI Options

| Option | Default | Description |
|--------|---------|-------------|
| `URL` | (required) | Website to crawl |
| `-o, --output` | `blueprint_{domain}` | Output directory |
| `--depth` | 50 | Max crawl depth |
| `--max-pages` | 500 | Max pages to crawl |
| `--concurrency` | 5 | Concurrent requests |
| `--delay` | 0.3 | Delay between requests (seconds) |
| `--no-assets` | false | Skip image/asset downloads |
| `--max-asset-size` | 10 | Max asset file size (MB) |
| `--user-agent` | SiteBlueprintBot | Custom User-Agent |
| `--auth` | | Basic auth (user:pass) |
| `--no-robots` | false | Ignore robots.txt |
| `--timeout` | 30 | Request timeout (seconds) |
| `-v, --verbose` | false | Verbose debug output |

## WordPress Features

When a WordPress site is detected, Site Blueprint automatically:

- Extracts theme name and version
- Detects installed plugins from resource URLs
- Identifies page builders (Elementor, Divi, WPBakery, Beaver Builder, etc.)
- Parses Gutenberg block types
- Fetches data from the WP REST API (pages, posts, categories, menus)
- Maps page templates and custom post types

## Design Token Extraction

The `styles.json` file contains:

```json
{
  "colors": {
    "primary": "#2563eb",
    "accent": "#f59e0b",
    "background": "#ffffff",
    "text": "#1f2937"
  },
  "color_palette": ["#2563eb", "#f59e0b", "#10b981", ...],
  "fonts": {
    "heading": "Inter",
    "body": "system-ui",
    "primary": "Inter"
  },
  "breakpoints": {
    "sm": "640px",
    "md": "768px",
    "lg": "1024px"
  },
  "css_variables": {
    "--primary-color": "#2563eb",
    "--font-size-base": "16px"
  }
}
```

## License

MIT
