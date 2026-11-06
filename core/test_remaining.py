import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Criteria, Product
from reviews.models import Review, ReviewScore

User = get_user_model()


class RemainingImprovementsTests(TestCase):
    def setUp(self) -> None:
        self.cat = Category.objects.create(name="Phones", slug="phones")
        self.crit = Criteria.objects.create(category=self.cat, name="Camera")
        self.a = Product.objects.create(category=self.cat, brand="Apple", name="One", slug="a-one", price=1)
        self.b = Product.objects.create(category=self.cat, brand="Bolt", name="Two", slug="b-two", price=2)
        self.c = Product.objects.create(category=self.cat, brand="Cura", name="Three", slug="c-three", price=3)
        for i, (prod, score) in enumerate(((self.a, 9), (self.b, 8), (self.c, 7))):
            user = User.objects.create_user(username=f"u{i}", email=f"u{i}@example.com", password="Pass12345!x")
            review = Review.objects.create(user=user, product=prod, overall_rating=score, pros="fine")
            ReviewScore.objects.create(review=review, criteria=self.crit, score=score)

    def _compare(self, query: str):
        return self.client.get(f"{reverse('catalog:product_compare')}?{query}")

    # ---- compare page ----
    def test_weights_survive_the_slot_picker_form(self) -> None:
        """Regression: the form read `weight_params`, which the view never supplied -> weights were lost."""
        html = self._compare(f"p={self.a.slug}&p={self.b.slug}&weight_{self.crit.id}=9").content.decode()
        self.assertRegex(html, rf'<input type="hidden" name="weight_{self.crit.id}" value="9"')

    def test_suggested_comparisons_shown_only_on_empty_state(self) -> None:
        empty = self._compare("")
        self.assertContains(empty, "Try one of these comparisons")
        self.assertContains(empty, f"p={self.a.slug}")
        filled = self._compare(f"p={self.a.slug}&p={self.b.slug}")
        self.assertNotContains(filled, "Try one of these comparisons")

    def test_submit_button_logic_and_zoom_toggle_present(self) -> None:
        html = self._compare("").content.decode()
        self.assertEqual(html.count("function updateSubmitState"), 1)
        self.assertIn('id="chart_zoom_toggle"', self._compare(f"p={self.a.slug}&p={self.b.slug}").content.decode())

    # ---- product visuals ----
    def test_placeholder_tile_uses_brand_initials_and_is_stable(self) -> None:
        self.assertEqual(self.a.initials, "AP")
        self.assertEqual(self.a.brand_hue, self.a.brand_hue)
        self.assertTrue(0 <= self.a.brand_hue < 360)
        html = self.client.get(reverse("catalog:product_search")).content.decode()
        self.assertIn('class="product-visual"', html)
        # "Bolt" has no logo file, so it shows the initials tile (Apple now has a real logo)
        self.assertIn("<span>BO</span>", html)

    def test_real_image_is_rendered_when_image_url_is_set(self) -> None:
        self.a.image_url = "https://example.com/apple.png"
        self.a.save()
        html = self.client.get(reverse("catalog:product_detail", args=[self.a.slug])).content.decode()
        self.assertIn('<img src="https://example.com/apple.png"', html)
        self.assertIn('alt="Apple One"', html)

    # ---- review pagination ----
    def test_reviews_are_paginated_ten_per_page_with_real_total(self) -> None:
        for i in range(11):  # 1 existing + 11 = 12 reviews for product A
            user = User.objects.create_user(username=f"extra{i}", email=f"extra{i}@example.com", password="Pass12345!x")
            Review.objects.create(user=user, product=self.a, overall_rating=8, comment=f"comment-{i}")
        url = reverse("catalog:product_detail", args=[self.a.slug])
        page1 = self.client.get(url).content.decode()
        self.assertIn("Community reviews (12)", page1)
        self.assertEqual(page1.count('class="card review-card'), 10)
        self.assertIn("rpage=2", page1)
        page2 = self.client.get(url, {"rpage": "2", f"weight_{self.crit.id}": "9"}).content.decode()
        self.assertEqual(page2.count('class="card review-card'), 2)
        self.assertIn("Page 2 of 2", page2)
        self.assertIn(f"weight_{self.crit.id}=9", page2)  # other query params are kept in the pager links
        self.assertEqual(self.client.get(url, {"rpage": "abc"}).status_code, 200)
        self.assertEqual(self.client.get(url, {"rpage": "999"}).status_code, 200)

    # ---- navbar ----
    def test_mobile_menu_toggle_is_accessible(self) -> None:
        html = self.client.get("/").content.decode()
        self.assertIn('id="nav_toggle"', html)
        self.assertIn('aria-controls="nav_links"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('id="nav_links"', html)
        self.assertIn('classList.add("js")', html)
