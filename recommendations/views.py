import json
from urllib.parse import urlencode
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from catalog.models import Category, order_criteria_tree
from recommendations.services import (
    DEFAULT_CRITERIA_WEIGHT,
    build_chartjs_payload,
    parse_criteria_weights_from_params,
    rank_products_for_category,
)


def category_recommendations_view(
    request: HttpRequest,
    category_slug: str,
) -> HttpResponse:
    category = get_object_or_404(Category, slug=category_slug)
    weights = parse_criteria_weights_from_params(request.GET)
    ranked_products = rank_products_for_category(category=category, weights=weights)

    top_criteria = [c for c in order_criteria_tree(category.criteria.all()) if c.parent_id is None]
    name_to_id = {c.name: c.id for c in top_criteria}
    valid_ids = set(name_to_id.values())
    scoped_weights = {cid: w for cid, w in weights.items() if cid in valid_ids}

    for criterion in top_criteria:
        criterion.current_weight = scoped_weights.get(criterion.id, DEFAULT_CRITERIA_WEIGHT)  # type: ignore[attr-defined]

    ui_presets = []
    for preset_key, preset_data in (category.presets or {}).items():
        if not isinstance(preset_data, dict):
            continue
        mapped_weights = {}
        for c_name, w_val in (preset_data.get("weights") or {}).items():
            if c_name in name_to_id:
                mapped_weights[f"weight_{name_to_id[c_name]}"] = w_val
        ui_presets.append(
            {
                "key": preset_key,
                "label": preset_data.get("label", preset_key.title()),
                "weights_json": json.dumps(mapped_weights),
            }
        )

    best_match = (
        ranked_products[0]
        if ranked_products and getattr(ranked_products[0], "has_sufficient_data", False)
        else None
    )
    top3_products = ranked_products[:3]
    top3_chart_json = build_chartjs_payload(top3_products, top_criteria)
    query_string = urlencode({f"weight_{cid}": f"{w:g}" for cid, w in scoped_weights.items()})

    top_compare_pairs = [("p", p.slug) for p in top3_products]
    for cid, w in scoped_weights.items():
        top_compare_pairs.append((f"weight_{cid}", f"{w:g}"))
    top_compare_query = urlencode(top_compare_pairs) if len(top3_products) >= 2 else ""

    context = {
        "category": category,
        "criteria_list": top_criteria,
        "products": ranked_products,
        "best_match": best_match,
        "ui_presets": ui_presets,
        "top3_chart_json": top3_chart_json,
        "weights": scoped_weights,
        "query_string": query_string,
        "top_compare_query": top_compare_query,
    }
    return render(request, "recommendations/category_recommendations.html", context)


@require_GET
def category_recommendations_api_view(
    request: HttpRequest,
    category_slug: str,
) -> HttpResponse:
    category = get_object_or_404(Category, slug=category_slug)
    weights = parse_criteria_weights_from_params(request.GET)
    ranked_products = rank_products_for_category(category=category, weights=weights)

    results = [
        {
            "rank": idx + 1,
            "slug": p.slug,
            "brand": p.brand,
            "name": p.name,
            "price": float(p.price),
            "weighted_score": getattr(p, "weighted_score", None),
            "match_percentage": getattr(p, "match_percentage", None),
            "has_sufficient_data": getattr(p, "has_sufficient_data", False),
            "dealbreakers": getattr(p, "dealbreakers", []),
            "criteria_scores": getattr(p, "criteria_scores", {}),
            "smart_summary": getattr(p, "smart_summary", {}),
        }
        for idx, p in enumerate(ranked_products)
    ]
    return JsonResponse(
        {
            "category": {"name": category.name, "slug": category.slug},
            "applied_weights": weights,
            "count": len(results),
            "results": results,
        }
    )

