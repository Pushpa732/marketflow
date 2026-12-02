from django import template

from ..models import Review
from ..stats import product_rating_summary, shop_rating_summary, star_distribution

register = template.Library()

REVIEWS_SHOWN = 5


@register.filter
def stars(value):
    """Turn a number such as 4 or 4.3 into star symbols: 4 gives four full stars and one empty."""
    try:
        count = max(0, min(5, round(float(value))))
    except (TypeError, ValueError):
        return ""
    return "★" * count + "☆" * (5 - count)


def _masked_name(user):
    name = user.first_name.strip() or user.username
    return name[:2] + "***"


def _block(reviews, summary, heading, show_product):
    counts = star_distribution(reviews)
    total = sum(counts.values())
    distribution = [
        {"star": star, "count": count, "percent": round(count * 100 / total) if total else 0}
        for star, count in counts.items()
    ]

    shown = list(
        reviews.filter(is_visible=True).select_related("customer", "order_item")[:REVIEWS_SHOWN]
    )
    for review in shown:
        review.display_name = _masked_name(review.customer)

    return {
        "heading": heading,
        "summary": summary,
        "distribution": distribution,
        "reviews": shown,
        "show_product": show_product,
    }


@register.inclusion_tag("reviews/_reviews_block.html")
def shop_reviews(shop):
    reviews = Review.objects.filter(shop=shop)
    return _block(reviews, shop_rating_summary(shop), "Customer reviews of this shop", True)


@register.inclusion_tag("reviews/_reviews_block.html")
def product_reviews(product):
    reviews = Review.objects.filter(product=product)
    return _block(reviews, product_rating_summary(product), "Customer reviews", False)