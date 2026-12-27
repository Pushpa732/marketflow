from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

ZERO = Decimal("0.00")


def money_field(**kwargs):
    return models.DecimalField(max_digits=14, decimal_places=2, **kwargs)


class CommissionRate(models.Model):
    """One entry of the rate history. Rows are only added, never edited."""

    # Empty seller = the default rate, used for sellers who have none of their own.
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="commission_rates"
    )
    percent = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(ZERO), MaxValueValidator(Decimal("100"))]
    )
    effective_from = models.DateField()  # always the first day of a month
    created_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-created_at", "-id"]


class Statement(models.Model):
    """One seller, one month. The numbers are frozen when it is generated."""

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="commission_statements"
    )
    month = models.DateField()  # first day of the month
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    sales_total = money_field(default=ZERO)
    refund_total = money_field(default=ZERO)
    sales_commission = money_field(default=ZERO)
    refund_commission = money_field(default=ZERO)
    credit_brought = money_field(default=ZERO)  # unused refund credit from the statement before
    commission_due = money_field(default=ZERO)  # never below zero
    credit_carried = money_field(default=ZERO)  # what is left over for the next statement
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-month", "seller_id"]
        constraints = [models.UniqueConstraint(fields=["seller", "month"], name="one_statement_per_seller_month")]

    def __str__(self):
        return f"Statement {self.month:%Y-%m} of seller {self.seller_id}"


class StatementLine(models.Model):
    class Kind(models.TextChoices):
        SALE = "sale", "Sale"
        REFUND = "refund", "Refund"

    statement = models.ForeignKey(Statement, on_delete=models.CASCADE, related_name="lines")
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="commission_lines")
    kind = models.CharField(max_length=6, choices=Kind.choices)
    occurred_on = models.DateField()
    amount = money_field()  # product subtotal, without delivery
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    commission = money_field()

    class Meta:
        ordering = ["occurred_on", "id"]
        # An order can be charged once and given back once, however often the engine runs.
        constraints = [models.UniqueConstraint(fields=["order", "kind"], name="one_line_per_order_and_kind")]


class CommissionPayment(models.Model):
    """Money the seller paid to the platform, typed in by the administrator."""

    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank", "Bank transfer"
        BKASH = "bkash", "bKash"
        NAGAD = "nagad", "Nagad"
        OTHER = "other", "Other"

    statement = models.ForeignKey(Statement, on_delete=models.PROTECT, related_name="payments")
    amount = money_field()
    paid_on = models.DateField()
    method = models.CharField(max_length=10, choices=Method.choices)
    reference = models.CharField(max_length=60, blank=True)
    recorded_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    # A mistake is not deleted. It is voided, with a reason, and stays visible.
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by_name = models.CharField(max_length=150, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["paid_on", "id"]