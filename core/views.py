from urllib.parse import urlencode
from django.db.models import Count
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from catalog.models import Category, Product
from journal.models import DecisionEntry
from reviews.models import Review


def home_view(request: HttpRequest) -> HttpResponse:
    """
    Landing page displaying all product categories with their
    product and criteria counts, plus platform-wide metrics and
    a dynamic live comparison shortcut (never hardcoded slugs).
    """
    categories = list(
        Category.objects.annotate(
            product_count=Count("products", distinct=True),
            criteria_count=Count("criteria", distinct=True),
        )
    )

    sample_compare_query = ""
    sample_compare_category = None
    sample_compare_count = 0
    for cat in categories:
        if cat.product_count >= 2:
            top_models = list(
                Product.objects.filter(category=cat)
                .with_average_scores()
                .order_by("-review_count", "-average_score", "brand", "name")[:3]
            )
            if len(top_models) >= 2:
                sample_compare_query = urlencode([("p", p.slug) for p in top_models])
                sample_compare_category = cat
                sample_compare_count = len(top_models)
                break

    context = {
        "categories": categories,
        "total_products": Product.objects.count(),
        "total_reviews": Review.objects.count(),
        "total_decisions": DecisionEntry.objects.count(),
        "sample_compare_query": sample_compare_query,
        "sample_compare_category": sample_compare_category,
        "sample_compare_count": sample_compare_count,
    }
    return render(request, "home.html", context)
