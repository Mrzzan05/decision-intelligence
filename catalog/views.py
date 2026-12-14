import math
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import UserPreference
from catalog.models import Category, Product, SavedProduct
from recommendations.services import (
    build_category_comparison_matrix,
    parse_criteria_weights_from_params,
    rank_products_for_category,
)
from reviews.models import Review


MAX_PRICE_FILTER = Decimal("99999999.99")


def _parse_finite_decimal(raw: str) -> Decimal | None:
    if not raw:
        return None
    try:
        val = Decimal(raw)
    except (InvalidOperation, ValueError):
        return None
    return val if val.is_finite() and Decimal("0") <= val <= MAX_PRICE_FILTER else None


def _parse_finite_score(raw: str) -> float | None:
    if not raw:
        return None
    try:
        val = float(raw)
    except ValueError:
        return None
    return val if math.isfinite(val) and 0.0 <= val <= 10.0 else None


def product_search_view(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    raw_min_price = request.GET.get("min_price", "").strip()
    raw_max_price = request.GET.get("max_price", "").strip()
    raw_min_score = request.GET.get("min_score", "").strip()
    sort_by = request.GET.get("sort", "score_desc").strip()

    min_price = _parse_finite_decimal(raw_min_price)
    max_price = _parse_finite_decimal(raw_max_price)
    min_score = _parse_finite_score(raw_min_score)

    products = (
        Product.objects.select_related("category")
        .with_average_scores()
        .search(query)
        .by_category(category_slug)
        .by_price_range(min_price=min_price, max_price=max_price)
    )
    if min_score is not None:
        products = products.filter(average_score__gte=min_score)

    sort_options = {
        "score_desc": ("-average_score", "brand", "name"),
        "price_asc": ("price", "brand", "name"),
        "price_desc": ("-price", "brand", "name"),
        "name_asc": ("brand", "name"),
    }
    safe_sort = sort_by if sort_by in sort_options else "score_desc"
    products = products.order_by(*sort_options[safe_sort])

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    clean_min_price = raw_min_price if min_price is not None else ""
    clean_max_price = raw_max_price if max_price is not None else ""
    clean_min_score = raw_min_score if min_score is not None else ""

    pager_params = {
        k: v
        for k, v in (
            ("q", query),
            ("category", category_slug),
            ("min_price", clean_min_price),
            ("max_price", clean_max_price),
            ("min_score", clean_min_score),
            ("sort", safe_sort),
        )
        if v
    }
    search_query_string = urlencode(pager_params)
    has_active_filters = any(
        [query, category_slug, clean_min_price, clean_max_price, clean_min_score, safe_sort != "score_desc"]
    )

    user_budget = None
    budget_filter_query = ""
    if request.user.is_authenticated:
        pref = UserPreference.objects.filter(user=request.user).only("default_budget").first()
        if pref and pref.default_budget is not None:
            user_budget = pref.default_budget
            budget_params = dict(pager_params)
            budget_params["max_price"] = f"{user_budget.normalize():f}"
            budget_filter_query = urlencode(budget_params)

    categories = Category.objects.all()
    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "query": query,
        "selected_category": category_slug,
        "min_price": clean_min_price,
        "max_price": clean_max_price,
        "min_score": clean_min_score,
        "sort": safe_sort,
        "search_query_string": search_query_string,
        "has_active_filters": has_active_filters,
        "user_budget": user_budget,
        "budget_filter_query": budget_filter_query,
    }
    return render(request, "catalog/product_search.html", context)


def product_detail_view(request: HttpRequest, product_slug: str) -> HttpResponse:
    base_product = get_object_or_404(
        Product.objects.select_related("category"),
        slug=product_slug,
    )
    weights = parse_criteria_weights_from_params(request.GET)
    ranked_products = rank_products_for_category(base_product.category, weights=weights)
    product = next((p for p in ranked_products if p.id == base_product.id), base_product)

    all_reviews = (
        base_product.reviews.select_related("user")
        .prefetch_related("scores__criteria")
        .order_by("-created_at", "-id")
    )
    review_paginator = Paginator(all_reviews, 10)
    reviews = review_paginator.get_page(request.GET.get("rpage"))
    review_query = urlencode([(k, v) for k, v in request.GET.items() if k != "rpage"])

    criteria_breakdown = getattr(product, "criteria_breakdown", [])
    top_ids = {item["id"] for item in criteria_breakdown if not item["is_subcriterion"]}
    scoped_weights = {cid: w for cid, w in weights.items() if cid in top_ids}
    weights_query = urlencode({f"weight_{cid}": f"{w:g}" for cid, w in scoped_weights.items()})

    is_saved = False
    user_has_review = False
    if request.user.is_authenticated:
        is_saved = SavedProduct.objects.filter(
            user=request.user, product=base_product
        ).exists()
        user_has_review = Review.objects.filter(
            user=request.user, product=base_product
        ).exists()

    context = {
        "product": product,
        "criteria_breakdown": getattr(product, "criteria_breakdown", []),
        "smart_summary": getattr(product, "smart_summary", {}),
        "normalized_specs": product.get_normalized_specs(),
        "reviews": reviews,
        "review_total": review_paginator.count,
        "review_query": review_query,
        "weights_query": weights_query,
        "is_saved": is_saved,
        "user_has_review": user_has_review,
    }
    return render(request, "catalog/product_detail.html", context)


def _suggested_comparisons(max_categories: int = 4, per_category: int = 3) -> list[dict]:
    """Top-rated models per category, as ready-made comparisons for the empty compare page."""
    suggestions: list[dict] = []
    for category in Category.objects.order_by("name")[:max_categories]:
        top = list(
            Product.objects.filter(category=category)
            .with_average_scores()
            .filter(review_count__gt=0)
            .order_by("-average_score", "-review_count", "name")[:per_category]
        )
        if len(top) >= 2:
            suggestions.append(
                {"category": category, "products": top, "query": urlencode([("p", p.slug) for p in top])}
            )
    return suggestions


def product_compare_view(request: HttpRequest) -> HttpResponse:
    # Deduplicate slugs while preserving selection order (never compare a model against itself)
    slugs = list(dict.fromkeys(s.strip() for s in request.GET.getlist("p") if s.strip()))
    weights = parse_criteria_weights_from_params(request.GET)

    fetched_map = {
        p.slug: p
        for p in Product.objects.filter(slug__in=slugs).select_related("category")
    }
    ordered_selected = [fetched_map[s] for s in slugs if s in fetched_map]

    # Scope weights strictly to the active comparison category's top-level criteria
    active_category = ordered_selected[0].category if ordered_selected else None
    if active_category is not None:
        valid_criteria_ids = set(
            active_category.criteria.filter(parent__isnull=True).values_list("id", flat=True)
        )
        scoped_weights = {cid: w for cid, w in weights.items() if cid in valid_criteria_ids}
    else:
        scoped_weights = {}

    matrix = build_category_comparison_matrix(ordered_selected, weights=scoped_weights)
    all_products = Product.objects.select_related("category").all()

    weight_params = {f"weight_{cid}": f"{w:g}" for cid, w in scoped_weights.items()}
    context = {
        "matrix": matrix,
        "compared_products": matrix["products"],
        "all_products": all_products,
        "selected_slugs": [p.slug for p in matrix["products"]],
        "has_custom_weights": bool(scoped_weights),
        # the slot-picker form re-submits these as hidden inputs, otherwise the weights would be lost
        "weight_params": weight_params,
        "suggestions": _suggested_comparisons() if len(matrix["products"]) < 2 else [],
        "weights_query": urlencode(weight_params),
    }
    return render(request, "catalog/product_compare.html", context)


@login_required
@require_POST
def toggle_saved_product_view(request: HttpRequest, product_slug: str) -> HttpResponse:
    """Bookmark or unbookmark a product, protecting against Open Redirect attacks."""
    product = get_object_or_404(Product, slug=product_slug)
    existing = SavedProduct.objects.filter(user=request.user, product=product)
    if existing.exists():
        existing.delete()
        messages.info(request, f"Removed {product} from your saved shortlist.")
    else:
        SavedProduct.objects.create(user=request.user, product=product)
        messages.success(request, f"Saved {product} to your shortlist.")

    raw_next = request.POST.get("next", "")
    if raw_next and url_has_allowed_host_and_scheme(
        url=raw_next,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(raw_next)

    return redirect("catalog:product_detail", product_slug=product.slug)

