from .models import AuditLog


def record(actor, action, target=None, details=""):
    """Write one audit entry. Every administrator action in the panel calls this.

    record(request.user, "product.disable", product, "Reason: counterfeit goods")
    """
    entry = AuditLog(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_name=(getattr(actor, "username", "") or "system")[:150],
        action=action[:60],
        details=str(details)[:2000],
    )
    if target is not None:
        entry.target_type = target._meta.label_lower
        entry.target_id = target.pk
        entry.target_label = str(target)[:200]
    entry.save()
    return entry