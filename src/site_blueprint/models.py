"""Data models for the site blueprint."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Heading(BaseModel):
    level: int
    text: str


class ImageRef(BaseModel):
    src: str
    alt: str = ""
    width: int | None = None
    height: int | None = None
    srcset: str = ""
    local_path: str = ""


class FormField(BaseModel):
    name: str = ""
    field_type: str = "text"
    label: str = ""
    placeholder: str = ""
    required: bool = False
    options: list[str] = Field(default_factory=list)


class FormData(BaseModel):
    action: str = ""
    method: str = "GET"
    purpose: str = ""  # contact, newsletter, search, login
    fields: list[FormField] = Field(default_factory=list)


class CTAData(BaseModel):
    text: str
    url: str = ""
    style: str = ""  # primary, secondary, outline
    location: str = ""  # hero, sidebar, footer


class PageMetadata(BaseModel):
    title: str = ""
    description: str = ""
    keywords: list[str] = Field(default_factory=list)
    og_title: str = ""
    og_description: str = ""
    og_image: str = ""
    canonical: str = ""
    json_ld: list[dict[str, Any]] = Field(default_factory=list)
    favicon: str = ""


class NavItem(BaseModel):
    label: str
    url: str
    children: list[NavItem] = Field(default_factory=list)


class NavigationData(BaseModel):
    primary: list[NavItem] = Field(default_factory=list)
    secondary: list[NavItem] = Field(default_factory=list)
    footer: list[NavItem] = Field(default_factory=list)
    breadcrumbs: list[NavItem] = Field(default_factory=list)


class DesignTokens(BaseModel):
    colors: dict[str, str] = Field(default_factory=dict)
    color_palette: list[str] = Field(default_factory=list)
    fonts: dict[str, str] = Field(default_factory=dict)
    font_sizes: list[str] = Field(default_factory=list)
    breakpoints: dict[str, str] = Field(default_factory=dict)
    spacing: list[str] = Field(default_factory=list)
    border_radius: list[str] = Field(default_factory=list)
    shadows: list[str] = Field(default_factory=list)
    css_variables: dict[str, str] = Field(default_factory=dict)


class WordPressData(BaseModel):
    version: str = ""
    theme: str = ""
    plugins: list[str] = Field(default_factory=list)
    page_builder: str = ""
    block_types: list[str] = Field(default_factory=list)
    custom_post_types: list[str] = Field(default_factory=list)
    rest_api_available: bool = False
    rest_api_data: dict[str, Any] = Field(default_factory=dict)


class PageData(BaseModel):
    url: str
    path: str
    title: str = ""
    description: str = ""
    page_type: str = "page"  # homepage, post, page, category, archive, 404
    content_markdown: str = ""
    content_html: str = ""
    headings: list[Heading] = Field(default_factory=list)
    metadata: PageMetadata = Field(default_factory=PageMetadata)
    images: list[ImageRef] = Field(default_factory=list)
    forms: list[FormData] = Field(default_factory=list)
    ctas: list[CTAData] = Field(default_factory=list)
    navigation: NavigationData = Field(default_factory=NavigationData)
    template_type: str = ""
    sections: list[dict[str, Any]] = Field(default_factory=list)
    depth: int = 0
    status_code: int = 200
    internal_links: list[str] = Field(default_factory=list)


class SitemapNode(BaseModel):
    url: str
    title: str = ""
    page_type: str = ""
    children: list[SitemapNode] = Field(default_factory=list)


class GlobalMetadata(BaseModel):
    site_name: str = ""
    tagline: str = ""
    language: str = ""
    favicon: str = ""
    logo: str = ""


class SiteBlueprint(BaseModel):
    domain: str
    source_url: str
    crawled_at: datetime = Field(default_factory=datetime.now)
    tool_version: str = "1.0.0"
    total_pages: int = 0
    pages: list[PageData] = Field(default_factory=list)
    navigation: NavigationData = Field(default_factory=NavigationData)
    styles: DesignTokens = Field(default_factory=DesignTokens)
    sitemap: SitemapNode | None = None
    wordpress: WordPressData | None = None
    global_metadata: GlobalMetadata = Field(default_factory=GlobalMetadata)
    asset_manifest: dict[str, str] = Field(default_factory=dict)
