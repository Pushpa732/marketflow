from django.db.models import Avg, Count

from .models import Review


def _summary(reviews):
    """Average rating (one decimal) and number of visible reviews."""
    data = reviews.filter(is_visible=True).aggregate(average=Avg("rating"), count=Count("id"))
    average = data["average"]
    return {
        "average": round(float(average), 1) if average is not None else None,
        "count": data["count"],
    }


def shop_rating_summary(shop):
    return _summary(Review.objects.filter(shop=shop))


def product_rating_summary(product):
    return _summary(Review.objects.filter(product=product))


def star_distribution(reviews):
    """How many visible reviews each star rating has, from 5 stars down to 1 star."""
    counts = {star: 0 for star in range(5, 0, -1)}
    rows = reviews.filter(is_visible=True).order_by().values("rating").annotate(total=Count("id"))
    for row in rows:
        counts[row["rating"]] = row["total"]
    return counts