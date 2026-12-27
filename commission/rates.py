from panel.audit import record

from .models import CommissionRate


def set_rate(admin, seller, percent, effective_from):
    """Add a history entry. Statements that already exist keep the rate they were made with."""
    row = CommissionRate.objects.create(
        seller=seller, percent=percent, effective_from=effective_from.replace(day=1),
        created_by_name=admin.username,
    )
    who = seller.username if seller else "default"
    record(admin, "commission.rate", row, f"{who}: {percent}% from {row.effective_from:%B %Y}")
    return row