"""Suspensions, warnings, and which shops customers may see.

A suspension is checked at the moment of each request, so one with an end date
stops by itself. Nothing on the shop or its products is changed.
"""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from shops.models import Shop

from .audit import record
from .models import MAX_NOTE_LENGTH, ShopWarning, Suspension
from .moderation import MIN_OTHER_NOTE, ModerationError


def active_suspensions():
    today = timezone.localdate()
    return Suspension.objects.filter(Q(ends_on__isnull=True) | Q(ends_on__gte=today), lifted_at__isnull=True)


def suspended_shop_ids():
    return active_suspensions().values("shop_id")


def hide_suspended(queryset, field="shop_id"):
    """Leave out suspended shops. Use field="pk" for a queryset of shops."""
    return queryset.exclude(**{f"{field}__in": suspended_shop_ids()})


def active_suspension(shop):
    return active_suspensions().filter(shop=shop).first()


@transaction.atomic
def suspend_shop(admin, shop, reason, note="", ends_on=None):
    note = (note or "").strip()
    if reason not in Suspension.Reason.values:
        raise ModerationError("Choose a reason.")
    if reason == Suspension.Reason.OTHER and len(note) < MIN_OTHER_NOTE:
        raise ModerationError(f"Please describe the reason (at least {MIN_OTHER_NOTE} characters).")
    if len(note) > MAX_NOTE_LENGTH:
        raise ModerationError(f"The note can have at most {MAX_NOTE_LENGTH} characters.")
    if ends_on and ends_on < timezone.localdate():
        raise ModerationError("The end date cannot be in the past.")

    Shop.objects.select_for_update().get(pk=shop.pk)  # two administrators cannot suspend at once
    if active_suspension(shop):
        raise ModerationError("This shop is already suspended.")

    row = Suspension.objects.create(
        shop=shop, reason=reason, note=note, ends_on=ends_on, created_by_name=admin.username
    )
    until = f"until {ends_on:%d %b %Y}" if ends_on else "until lifted"
    record(admin, "shop.suspend", shop, f"Reason: {row.get_reason_display()}, {until}. {note}")
    return row


@transaction.atomic
def lift_suspension(admin, shop):
    Shop.objects.select_for_update().get(pk=shop.pk)
    row = active_suspension(shop)
    if row is None:
        raise ModerationError("This shop is not suspended.")
    row.lifted_at, row.lifted_by_name = timezone.now(), admin.username
    row.save(update_fields=["lifted_at", "lifted_by_name"])
    record(admin, "shop.unsuspend", shop, "Suspension lifted.")


@transaction.atomic
def warn_shop(admin, shop, message):
    message = (message or "").strip()
    if not MIN_OTHER_NOTE <= len(message) <= MAX_NOTE_LENGTH:
        raise ModerationError(f"Write a warning of {MIN_OTHER_NOTE} to {MAX_NOTE_LENGTH} characters.")
    row = ShopWarning.objects.create(shop=shop, message=message, created_by_name=admin.username)
    record(admin, "shop.warn", shop, message)
    return row


def owner_is_suspended(user):
    """True while any shop of this seller is suspended. Stops a new shop being used to get around it."""
    return active_suspensions().filter(shop__owner=user).exists()


BLOCKED_MESSAGE = "You cannot open or publish a business while one of your shops is suspended."