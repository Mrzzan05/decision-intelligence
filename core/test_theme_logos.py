import tempfile
import urllib.error
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog import brand_logos
from catalog.models import Category, Product
from core.management.commands.fetch_brand_logos import validate_svg

GOOD_SVG = '<svg role="img" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><title>X</title><path d="M0 0h24v24H0z"/></svg>'


class ThemeToggleTests(TestCase):
    def test_theme_is_an_icon_button_with_three_modes_and_no_select(self) -> None:
        html = self.client.get("/").content.decode()
        self.assertIn('id="theme_toggle"', html)
        self.assertIn('onclick="cycleThemeMode()"', html)
        for icon in ("monitor", "sun", "moon"):
            self.assertIn(f'data-lucide="{icon}"', html)
        self.assertNotIn("theme_switcher", html)
        self.assertNotIn('<select id="theme_switcher"', html)

    def test_label_is_refreshed_on_load_and_on_every_change(self) -> None:
        """Regression: the on-load call was skipped, so the label said 'System' until the first click."""
        html = self.client.get("/").content.decode()
        self.assertGreaterEqual(html.count("updateThemeToggleLabel();"), 2)
        self.assertEqual(html.count("function cycleThemeMode"), 1)


class BrandLogoTests(TestCase):
    def setUp(self) -> None:
        brand_logos._available_slugs.cache_clear()
        self.addCleanup(brand_logos._available_slugs.cache_clear)
        cat = Category.objects.create(name="Phones", slug="phones")
        self.apple = Product.objects.create(category=cat, brand="Apple", name="One", slug="a-one", price=1)
        self.nothing = Product.objects.create(category=cat, brand="Nothing", name="Two", slug="n-two", price=2)

    def _brands_dir(self, root: str) -> Path:
        directory = Path(root) / "static" / "brands"
        directory.mkdir(parents=True)
        return directory

    def test_logo_is_used_when_file_exists_otherwise_initials_tile(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            (self._brands_dir(root) / "apple.svg").write_text(GOOD_SVG, encoding="utf-8")
            with override_settings(BASE_DIR=root):
                brand_logos._available_slugs.cache_clear()
                self.assertTrue(self.apple.logo_url.endswith("brands/apple.svg"))
                self.assertIsNone(self.nothing.logo_url)
                html = self.client.get(reverse("catalog:product_search")).content.decode()
        self.assertIn('class="brand-logo"', html)
        self.assertIn("brands/apple.svg", html)
        self.assertIn("<span>NO</span>", html)  # no logo file -> initials fallback, nothing breaks

    def test_no_brands_directory_means_no_logo_and_no_error(self) -> None:
        with tempfile.TemporaryDirectory() as root, override_settings(BASE_DIR=root):
            brand_logos._available_slugs.cache_clear()
            self.assertIsNone(brand_logos.brand_logo_url("Apple"))
            self.assertEqual(self.client.get(reverse("catalog:product_search")).status_code, 200)

    def test_real_photo_still_wins_over_logo(self) -> None:
        self.apple.image_url = "https://example.com/photo.png"
        self.apple.save()
        html = self.client.get(reverse("catalog:product_detail", args=[self.apple.slug])).content.decode()
        self.assertIn('<img src="https://example.com/photo.png"', html)


class FetchBrandLogosCommandTests(TestCase):
    def setUp(self) -> None:
        brand_logos._available_slugs.cache_clear()
        self.addCleanup(brand_logos._available_slugs.cache_clear)
        cat = Category.objects.create(name="Phones", slug="phones")
        for brand in ("Apple", "Evil", "Offline"):
            Product.objects.create(category=cat, brand=brand, name="X", slug=f"{brand.lower()}-x", price=1)

    def test_validate_svg_rejects_scripts_and_non_svg(self) -> None:
        self.assertTrue(validate_svg(GOOD_SVG))
        self.assertFalse(validate_svg(GOOD_SVG.replace("<title>", "<script>alert(1)</script><title>")))
        self.assertFalse(validate_svg("<html>404</html>"))
        self.assertFalse(validate_svg("<svg>" + "a" * 30_000 + "</svg>"))

    def test_command_saves_valid_logos_and_reports_failures_without_crashing(self) -> None:
        def fake_fetch(slug: str, timeout: int = 15) -> str:
            if slug == "apple":
                return GOOD_SVG
            if slug == "evil":
                return "<svg><script>alert(1)</script></svg>"
            raise urllib.error.URLError("offline")

        out = StringIO()
        with tempfile.TemporaryDirectory() as root, override_settings(BASE_DIR=root):
            with mock.patch("core.management.commands.fetch_brand_logos.fetch_svg", side_effect=fake_fetch):
                call_command("fetch_brand_logos", stdout=out)
            saved = sorted(p.name for p in (Path(root) / "static" / "brands").glob("*.svg"))
            # second run must not overwrite or refetch existing files
            with mock.patch("core.management.commands.fetch_brand_logos.fetch_svg", side_effect=AssertionError("refetched")):
                call_command("fetch_brand_logos", "--brand", "Apple", stdout=StringIO())
        self.assertEqual(saved, ["apple.svg"])
        text = out.getvalue()
        self.assertIn("Saved 1: Apple", text)
        self.assertIn("No logo for 2", text)
        self.assertIn("initials tile", text)
