from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import UserPreference
from catalog.models import Category, Criteria, Product
from journal.models import DecisionEntry
from recommendations.services import build_category_comparison_matrix
from reviews.models import Review, ReviewScore

User = get_user_model()


class BugFixAndUpgradeTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user(
            username="student_a",
            email="student_a@example.com",
            password="StrongPassword123!",
        )
        self.other = User.objects.create_user(
            username="student_b",
            email="student_b@example.com",
            password="StrongPassword123!",
        )
        self.laptops = Category.objects.create(
            name="Laptops",
            slug="laptops",
            spec_schema=[
                {"key": "ram_gb", "label": "RAM", "unit": "GB", "higher_is_better": True, "group": "Memory"},
                {"key": "optional_note", "label": "Optional", "unit": "", "higher_is_better": None, "group": "Extra"},
            ],
        )
        self.phones = Category.objects.create(name="Phones", slug="phones")
        self.c_cooling = Criteria.objects.create(category=self.laptops, name="Cooling")
        self.c_display = Criteria.objects.create(category=self.laptops, name="Display")
        self.c_fan = Criteria.objects.create(
            category=self.laptops, name="Fan Noise", parent=self.c_cooling
        )
        self.p_cam = Criteria.objects.create(category=self.phones, name="Camera")

        self.products = []
        for idx in range(1, 6):
            prod = Product.objects.create(
                category=self.laptops,
                brand=f"Brand{idx}",
                name=f"Model {idx}",
                slug=f"brand-{idx}-model",
                price=Decimal(str(800 + idx * 100)),
                specs={"ram_gb": 16},
            )
            self.products.append(prod)

        self.phone = Product.objects.create(
            category=self.phones,
            brand="Pixel",
            name="Phone 9",
            slug="pixel-phone-9",
            price=Decimal("799.00"),
        )

    def test_profile_displays_validation_errors_and_success_message(self) -> None:
        self.client.force_login(self.user)
        # Duplicate username + negative budget must display visible errors
        resp = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Ali",
                "last_name": "Test",
                "username": self.other.username,
                "default_budget": "-50",
                "theme_mode": "dark",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Please correct the errors below:")
        self.assertContains(resp, "field-error")

        # Valid submission redirects and renders flash success message
        ok = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Ali",
                "last_name": "Test",
                "username": self.user.username,
                "default_budget": "1200.00",
                "theme_mode": "dark",
            },
            follow=True,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertContains(ok, "Your profile and preferences have been saved.")

    def test_dashboard_omits_broken_pending_slash_10_and_shows_budget_without_category(self) -> None:
        UserPreference.objects.create(user=self.user, default_budget=Decimal("1350.00"))
        for i in range(6):
            DecisionEntry.objects.create(
                user=self.user,
                category=self.laptops,
                chosen_product=self.products[0],
                rationale=f"Choice #{i}",
            )
        self.client.force_login(self.user)
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "Pending/10")
        self.assertNotContains(resp, "-/10")
        self.assertContains(resp, "1350.00")
        self.assertEqual(len(resp.context["recent_decisions"]), 5)
        self.assertEqual(resp.context["decision_count"], 6)

    def test_journal_delete_enforces_ownership_and_post_only(self) -> None:
        entry = DecisionEntry.objects.create(
            user=self.user,
            category=self.laptops,
            chosen_product=self.products[0],
            rationale="Testing delete flow.",
            weights_snapshot={"Cooling": 8.0},
        )
        delete_url = reverse("delete_decision", kwargs={"entry_id": entry.id})

        # Owner sees formatted weights (8/10 not 8.0/10) and clickable product link
        self.client.force_login(self.user)
        jlist = self.client.get(reverse("journal_list"))
        self.assertContains(jlist, "8/10")
        self.assertNotContains(jlist, "8.0/10")
        self.assertContains(jlist, reverse("catalog:product_detail", args=[self.products[0].slug]))

        # GET must return 405
        self.assertEqual(self.client.get(delete_url).status_code, 405)

        # Other user cannot delete someone else's entry
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(delete_url).status_code, 404)
        self.assertTrue(DecisionEntry.objects.filter(pk=entry.pk).exists())

        # Owner deletes successfully
        self.client.force_login(self.user)
        resp = self.client.post(delete_url, follow=True)
        self.assertRedirects(resp, reverse("journal_list"))
        self.assertFalse(DecisionEntry.objects.filter(pk=entry.pk).exists())
        self.assertContains(resp, "Deleted decision entry")

    def test_review_form_orders_subcriteria_directly_under_parent(self) -> None:
        self.client.force_login(self.user)
        resp = self.client.get(
            reverse("reviews:write_review", kwargs={"product_slug": self.products[0].slug})
        )
        self.assertEqual(resp.status_code, 200)
        names = [c.name for c in resp.context["criteria_list"]]
        self.assertEqual(names.index("Fan Noise"), names.index("Cooling") + 1)
        self.assertLess(names.index("Fan Noise"), names.index("Display"))

    def test_compare_deduplicates_slugs_and_fixes_cross_category_and_stale_weights(self) -> None:
        url = reverse("catalog:product_compare")

        # Duplicate slug only renders once
        dup_resp = self.client.get(url, {"p": [self.products[0].slug, self.products[0].slug]})
        self.assertEqual(len(dup_resp.context["compared_products"]), 1)

        # 5 products from the SAME category caps at 4 without false cross_category_warning
        five_resp = self.client.get(url, {"p": [p.slug for p in self.products]})
        self.assertEqual(len(five_resp.context["compared_products"]), 4)
        self.assertFalse(five_resp.context["matrix"]["cross_category_warning"])

        # Passing a Phone criterion weight while comparing Laptops must NOT trigger has_custom_weights
        stale_resp = self.client.get(
            url,
            {
                "p": [self.products[0].slug, self.products[1].slug],
                f"weight_{self.p_cam.id}": "10",
            },
        )
        self.assertFalse(stale_resp.context["has_custom_weights"])
        self.assertEqual(stale_resp.context["weight_params"], {})

        # All-None spec row is treated as identical
        matrix = build_category_comparison_matrix([self.products[0], self.products[1]])
        self.assertEqual(matrix["identical_spec_count"], 2)  # ram_gb=16 and optional_note=None

    def test_product_detail_preserves_weights_on_decision_and_matrix_links(self) -> None:
        url = reverse("catalog:product_detail", kwargs={"product_slug": self.products[0].slug})
        resp = self.client.get(url, {f"weight_{self.c_cooling.id}": "9"})
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn(f"?weight_{self.c_cooling.id}=9", html)

    def test_search_pagination_urlencodes_special_characters(self) -> None:
        # Create enough matching products to trigger page 2
        for i in range(13):
            Product.objects.create(
                category=self.laptops,
                brand="Dev",
                name=f"C++ & AI Rig {i}",
                slug=f"dev-cpp-ai-{i}",
                price=Decimal("1000.00"),
            )
        resp = self.client.get(reverse("catalog:product_search"), {"q": "C++ & AI"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "q=C%2B%2B+%26+AI")
        self.assertTrue(resp.context["has_active_filters"])

    def test_home_builds_dynamic_sample_comparison_without_hardcoded_slugs(self) -> None:
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "lenovo-loq-15irh8")
        self.assertContains(resp, f"p={self.products[0].slug}")

    def test_model_validators_and_constraints(self) -> None:
        # Negative product price rejected
        bad_prod = Product(category=self.laptops, brand="X", name="Y", slug="x-y", price=Decimal("-10.00"))
        with self.assertRaises(ValidationError):
            bad_prod.full_clean()

        # Negative user budget rejected
        bad_pref = UserPreference(user=self.user, default_budget=Decimal("-1.00"))
        with self.assertRaises(ValidationError):
            bad_pref.full_clean()

        # Cross-category parent criterion rejected
        bad_crit = Criteria(category=self.phones, name="Bad Sub", parent=self.c_cooling)
        with self.assertRaises(ValidationError):
            bad_crit.full_clean()

        # Self-parent criterion rejected
        self.c_cooling.parent = self.c_cooling
        with self.assertRaises(ValidationError):
            self.c_cooling.full_clean()
        self.c_cooling.parent = None

        # Invalid category presets rejected
        bad_cat = Category(name="Broken", slug="broken", presets=["not-a-dict"])
        with self.assertRaises(ValidationError):
            bad_cat.full_clean()

        # DB CheckConstraint on Review.overall_rating
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Review.objects.create(user=self.user, product=self.products[0], overall_rating=15)

        # DB CheckConstraint on DecisionEntry.expected_rating
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DecisionEntry.objects.create(
                    user=self.user,
                    category=self.laptops,
                    chosen_product=self.products[0],
                    rationale="Out of bounds expected rating",
                    expected_rating=11,
                )

    @override_settings(DEBUG=True)
    def test_expanded_seed_data_and_reset_and_idempotency(self) -> None:
        out = StringIO()
        call_command("seed_data", stdout=out)
        self.assertGreaterEqual(Category.objects.count(), 4)
        self.assertGreaterEqual(Product.objects.count(), 40)
        self.assertGreaterEqual(Review.objects.count(), 200)

        # Add a second DecisionEntry for admin on lenovo-loq-15irh8 and re-run seed_data safely
        admin_user = User.objects.get(email="admin@example.com")
        loq = Product.objects.get(slug="lenovo-loq-15irh8")
        DecisionEntry.objects.create(
            user=admin_user,
            category=loq.category,
            chosen_product=loq,
            rationale="Second entry test",
        )
        call_command("seed_data", stdout=StringIO())  # Must not raise MultipleObjectsReturned

        # Verify no duplicate brand prefix such as "OnePlus OnePlus 12"
        oneplus = Product.objects.get(slug="oneplus-12")
        self.assertEqual(str(oneplus), "OnePlus 12")

        # Obsolete custom criterion is removed ONLY when --reset is passed
        extra_crit = Criteria.objects.create(category=loq.category, name="Obsolete Temp Crit")
        call_command("seed_data", reset=True, stdout=StringIO())
        self.assertFalse(Criteria.objects.filter(pk=extra_crit.pk).exists())

    def test_clean_english_liquid_glass_ui_and_compare_button(self) -> None:
        home_html = self.client.get(reverse("home")).content.decode("utf-8")
        self.assertIn("liquid-glass.js", home_html)
        self.assertNotIn("lang-switcher", home_html)
        self.assertNotIn("Vazirmatn", home_html)

        search_html = self.client.get(reverse("catalog:product_search")).content.decode("utf-8")
        self.assertNotIn('+ <span class="compare-label">', search_html)

    def test_login_and_logout_show_flash_messages(self) -> None:
        resp = self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": "StrongPassword123!"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Welcome back")
        out_resp = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertContains(out_resp, "You have been signed out.")

    def test_final_audit_edge_cases(self) -> None:
        # 1) Out-of-range huge price is ignored cleanly (never triggers Postgres DataError)
        resp = self.client.get(reverse("catalog:product_search"), {"min_price": "999999999999999999"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["min_price"], "")

        # 2) Budget filter button preserves active search query
        UserPreference.objects.create(user=self.user, default_budget=Decimal("1200.00"))
        self.client.force_login(self.user)
        search_resp = self.client.get(reverse("catalog:product_search"), {"q": "Brand1"})
        self.assertIn("q=Brand1", search_resp.context["budget_filter_query"])
        self.assertIn("max_price=1200", search_resp.context["budget_filter_query"])

        # 3) Empty-string spec displays em-dash instead of blank
        self.products[0].specs = {"ram_gb": 16, "optional_note": "   "}
        self.products[0].save()
        specs = {s["key"]: s["display_value"] for s in self.products[0].get_normalized_specs()}
        self.assertEqual(specs["optional_note"], "—")

        # 4) Category with unreviewed products hides empty all-zero radar chart
        matrix_resp = self.client.get(
            reverse("recommendations:category_recommendations", kwargs={"category_slug": self.laptops.slug})
        )
        self.assertEqual(matrix_resp.status_code, 200)
        self.assertNotContains(matrix_resp, 'id="matrix_top3_chart"')



