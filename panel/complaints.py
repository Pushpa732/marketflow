"""Who may complain, and how a complaint moves through the queue."""
from django.db import IntegrityError, transaction

from orders.models import Order

from .audit import record
from .models import Complaint, ComplaintNote
from .moderation import ModerationError

S = Complaint.Status
NEXT_STATUSES = {
    S.OPEN: [S.OPEN, S.UNDER_REVIEW, S.RESOLVED, S.DISMISSED],
    S.UNDER_REVIEW: [S.UNDER_REVIEW, S.RESOLVED, S.DISMISSED],
    S.RESOLVED: [S.UNDER_REVIEW],
    S.DISMISSED: [S.UNDER_REVIEW],
}


def can_report(user, shop):
    """Only a customer who has ordered from this shop."""
    return (
        user.is_authenticated
        and user.is_customer
        and Order.objects.filter(customer=user, shop=shop).exists()
    )


def has_unfinished(user, shop):
    return Complaint.objects.filter(customer=user, shop=shop, status__in=Complaint.UNFINISHED).exists()


@transaction.atomic
def update_complaint(admin, complaint, status, note=""):
    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
    note = (note or "").strip()
    old = complaint.status
    if status not in NEXT_STATUSES[old]:
        raise ModerationError("This status change is not possible.")
    if status == old and not note:
        raise ModerationError("Write a note or choose a new status.")
    if status != old and status in (S.RESOLVED, S.DISMISSED) and not note:
        raise ModerationError("Write a note that explains the decision.")

    complaint.status = status
    try:
        with transaction.atomic():
            complaint.save(update_fields=["status", "updated_at"])
    except IntegrityError:
        raise ModerationError("This customer already has another unfinished complaint about this shop.")
    if note:
        ComplaintNote.objects.create(complaint=complaint, author_name=admin.username, text=note, status=status)
    record(admin, "complaint.update", complaint, f"{S(old).label} -> {S(status).label}. {note}")
    return complaint