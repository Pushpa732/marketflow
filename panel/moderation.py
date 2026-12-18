"""The rules for switching products off and on. The views only call these functions."""
from django.db import transaction

from catalog.models import Product

from .audit import record
from .models import MAX_NOTE_LENGTH, ProductModeration

MIN_OTHER_NOTE = 5


class ModerationError(Exception):
    """A problem that is safe to show to the administrator."""


def check_decision(state, reason, note):
    """Validate a decision and return the cleaned note."""
    if state not in ProductModeration.State.values:
        raise ModerationError("Choose whether to disable or remove the product.")
    if reason not in ProductModeration.Reason.values:
        raise ModerationError("Choose a reason.")
    note = (note or "").strip()
    if len(note) > MAX_NOTE_LENGTH:
        raise ModerationError(f"The note can have at most {MAX_NOTE_LENGTH} characters.")
    if reason == ProductModeration.Reason.OTHER and len(note) < MIN_OTHER_NOTE:
        raise ModerationError(f"Please describe the reason (at least {MIN_OTHER_NOTE} characters).")
    return note


@transaction.atomic
def restrict_product(admin, product, state, reason, note=""):
    """Disable or remove a product. Calling it again on a restricted product changes the decision."""
    note = check_decision(state, reason, note)

    row = ProductModeration.objects.filter(product=product).first()
    if row is None:
        row = ProductModeration(product=product, was_published=product.is_published)
    row.state, row.reason, row.note = state, reason, note
    row.moderated_by, row.moderated_by_name = admin, admin.username
    row.save()

    # update() on purpose: it does not go through save(), and the product is hidden everywhere at once.
    Product.objects.filter(pk=product.pk).update(is_published=False)

    action = "product.remove" if state == ProductModeration.State.REMOVED else "product.disable"
    details = f"Reason: {row.get_reason_display()}."
    if note:
        details += f" Note: {note}"
    details += f" Shop: {product.shop.name}. Seller: {product.shop.owner.username}."
    record(admin, action, product, details)
    return row


@transaction.atomic
def lift_restriction(admin, product):
    """Enable a disabled product, or restore a removed one. It goes back to published or draft, as it was."""
    row = ProductModeration.objects.filter(product=product).first()
    if row is None:
        raise ModerationError("This product is not disabled or removed.")

    was_removed = row.state == ProductModeration.State.REMOVED
    back_to_published = row.was_published
    row.delete()
    Product.objects.filter(pk=product.pk).update(is_published=back_to_published)

    record(
        admin,
        "product.restore" if was_removed else "product.enable",
        product,
        "The product is back as " + ("published." if back_to_published else "a draft. The seller can publish it."),
    )