"""
Download brand logos (SVG) from the Simple Icons CDN into static/brands/.

    uv run python manage.py fetch_brand_logos            # every brand found in the catalog
    uv run python manage.py fetch_brand_logos --brand Apple --brand HP
    uv run python manage.py fetch_brand_logos --force    # overwrite existing files

Run it once with internet access and commit the files: afterwards the site needs no network.
Logos are trademarks of their owners and are used only to identify the brand
(Simple Icons: https://simpleicons.org, CC0 icon files).
"""
from __future__ import annotations

import urllib.error
import urllib.request

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from catalog import brand_logos
from catalog.models import Product

CDN_URL = "https://cdn.simpleicons.org/{slug}"
MAX_BYTES = 20_000
# brand slug -> Simple Icons slug, only for brands whose names differ
ALIASES: dict[str, str] = {}


def validate_svg(text: str) -> bool:
    """Accept only small, plain SVG files (no scripts, no external references)."""
    body = text.strip()
    lowered = body.lower()
    if not (lowered.startswith("<svg") or lowered.startswith("<?xml")):
        return False
    if "</svg>" not in lowered or len(body.encode("utf-8")) > MAX_BYTES:
        return False
    forbidden = ("<script", "javascript:", "onload=", "onerror=", "<foreignobject", "<iframe", "xlink:href=\"http")
    return not any(token in lowered for token in forbidden)


def fetch_svg(slug: str, timeout: int = 15) -> str:
    request = urllib.request.Request(
        CDN_URL.format(slug=ALIASES.get(slug, slug)),
        headers={"User-Agent": "decision-intelligence-logo-fetcher/1.0"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (fixed https URL)
        return response.read(MAX_BYTES + 1).decode("utf-8", errors="replace")


class Command(BaseCommand):
    help = "Download brand logos (SVG) for every product brand into static/brands/."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--brand", action="append", help="Only this brand (repeatable).")
        parser.add_argument("--force", action="store_true", help="Overwrite files that already exist.")

    def handle(self, *args, **options) -> None:
        brands = options["brand"] or sorted(set(Product.objects.values_list("brand", flat=True)))
        target = brand_logos.logo_dir()
        target.mkdir(parents=True, exist_ok=True)
        saved, skipped, failed = [], [], []

        for brand in brands:
            slug = slugify(brand)
            destination = target / f"{slug}.svg"
            if destination.exists() and not options["force"]:
                skipped.append(brand)
                continue
            try:
                svg = fetch_svg(slug)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                failed.append(f"{brand} ({exc})")
                continue
            if not validate_svg(svg):
                failed.append(f"{brand} (not a valid small SVG)")
                continue
            destination.write_text(svg.strip() + "\n", encoding="utf-8", newline="\n")
            saved.append(brand)

        brand_logos._available_slugs.cache_clear()
        self.stdout.write(self.style.SUCCESS(f"Saved {len(saved)}: {', '.join(saved) or '-'}"))
        if skipped:
            self.stdout.write(f"Already present ({len(skipped)}): {', '.join(skipped)}")
        if failed:
            self.stdout.write(self.style.WARNING(
                f"No logo for {len(failed)}: {'; '.join(failed)}  -> these brands keep the initials tile."
            ))
