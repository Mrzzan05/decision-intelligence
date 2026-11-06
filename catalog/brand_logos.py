"""
Brand logos for the product tiles.

One SVG per brand lives in ``static/brands/<slug>.svg`` (e.g. ``apple.svg``). They are fetched once with
``python manage.py fetch_brand_logos`` and committed, so the site never depends on a CDN at runtime.
A brand without a file simply falls back to the coloured initials tile.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static
from django.utils.text import slugify


def logo_dir() -> Path:
    return Path(settings.BASE_DIR) / "static" / "brands"


@lru_cache(maxsize=8)
def _available_slugs(directory: str) -> frozenset[str]:
    path = Path(directory)
    return frozenset(p.stem for p in path.glob("*.svg")) if path.is_dir() else frozenset()


def brand_logo_url(brand: str) -> str | None:
    """Static URL of the brand's logo, or None when no logo file exists."""
    slug = slugify(brand or "")
    if slug and slug in _available_slugs(str(logo_dir())):
        return static(f"brands/{slug}.svg")
    return None
