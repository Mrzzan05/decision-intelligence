import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Criteria, Product
from journal.models import DecisionEntry

User = get_user_model()


class VisualRegressionTests(TestCase):
    """Regression tests for problems found by reviewing real screenshots of the site."""

    def setUp(self) -> None:
        self.user = User.objects.create_user(username="vis", email="vis@example.com", password="Pass12345!x")
        self.cat = Category.objects.create(name="Phones", slug="phones")
        self.crit = Criteria.objects.create(category=self.cat, name="Camera")
        self.a = Product.objects.create(category=self.cat, brand="A", name="One", slug="a-one", price=1)
        self.b = Product.objects.create(category=self.cat, brand="B", name="Two", slug="b-two", price=2)

    def _compare(self, extra: str = ""):
        return self.client.get(f"{reverse('catalog:product_compare')}?p={self.a.slug}&p={self.b.slug}{extra}")

    def test_compare_page_defines_chart_renderer_only_once(self) -> None:
        """Two renderers fought over one <canvas> ('Canvas is already in use') and broke theme re-colouring."""
        html = self._compare().content.decode()
        self.assertEqual(len(re.findall(r"function renderCompareChart", html)), 1)

    def test_compare_hides_empty_priorities_section_with_neutral_weights(self) -> None:
        self.assertNotContains(self._compare(), "Your Priorities")

    def test_compare_shows_priorities_section_when_a_weight_is_high(self) -> None:
        self.assertContains(self._compare(f"&weight_{self.crit.id}=9"), "Your Priorities")

    def test_dashboard_shows_dash_not_zero_when_no_expectation_recorded(self) -> None:
        self.client.force_login(self.user)
        DecisionEntry.objects.create(
            user=self.user, category=self.cat, chosen_product=self.a, rationale="r", weights_snapshot={}
        )
        response = self.client.get(reverse("dashboard"))
        self.assertIsNone(response.context["avg_expected"])
        self.assertIsNone(response.context["avg_actual"])
        self.assertNotContains(response, "0.0<span")

    def test_journal_labels_priorities_and_uses_no_emoji(self) -> None:
        self.client.force_login(self.user)
        DecisionEntry.objects.create(
            user=self.user, category=self.cat, chosen_product=self.a, rationale="r",
            weights_snapshot={"Camera": 8},
        )
        html = self.client.get(reverse("journal_list")).content.decode()
        self.assertIn("Your priorities when you decided", html)
        self.assertIn("not set", html)
        for emoji in ("🎯", "🔍", "✏️"):
            self.assertNotIn(emoji, html)
