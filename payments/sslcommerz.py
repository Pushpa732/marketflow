"""The only place that talks to SSLCommerz."""
import json
import secrets
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings

TIMEOUT_SECONDS = 20


class GatewayError(Exception):
    """Raised when SSLCommerz cannot be reached or refuses a request."""


def _base_url():
    host = "sandbox" if settings.SSLCOMMERZ_SANDBOX else "securepay"
    return f"https://{host}.sslcommerz.com"


def _read_json(url, data=None):
    try:
        with urlopen(url, data=data, timeout=TIMEOUT_SECONDS) as response:
            result = json.load(response)
    except (URLError, TimeoutError, ValueError) as error:
        raise GatewayError("Could not reach SSLCommerz. Please try again.") from error
    if not isinstance(result, dict):
        raise GatewayError("SSLCommerz sent an unexpected answer.")
    return result


def new_tran_id(payment):
    """Our own reference. It carries the payment number, so every attempt can be matched."""
    return f"MF{payment.pk}X{secrets.token_hex(4).upper()}"


def payment_pk_from(tran_id):
    number, sep, _ = tran_id.removeprefix("MF").partition("X")
    if tran_id.startswith("MF") and sep and number.isascii() and number.isdigit() and len(number) <= 9:
        return int(number)
    return None


def create_session(payment, urls):
    """Ask SSLCommerz for a payment page. Returns its address."""
    order = payment.order
    data = {
        "store_id": settings.SSLCOMMERZ_STORE_ID,
        "store_passwd": settings.SSLCOMMERZ_STORE_PASSWORD,
        "total_amount": str(payment.amount),
        "currency": "BDT",
        "tran_id": new_tran_id(payment),
        "success_url": urls["success"],
        "fail_url": urls["fail"],
        "cancel_url": urls["cancel"],
        "ipn_url": urls["ipn"],
        "product_name": f"Order {order.order_number}",
        "product_category": "general",
        "product_profile": "general",
        "shipping_method": "NO",
        "num_of_item": 1,
        "cus_name": order.shipping_name,
        "cus_email": order.customer.email or "customer@example.com",
        "cus_add1": order.shipping_address,
        "cus_city": order.shipping_city,
        "cus_postcode": "1000",
        "cus_country": "Bangladesh",
        "cus_phone": order.shipping_phone,
    }
    result = _read_json(f"{_base_url()}/gwprocess/v4/api.php", urlencode(data).encode())
    page = result.get("GatewayPageURL")
    if result.get("status") != "SUCCESS" or not page:
        raise GatewayError("SSLCommerz could not start the payment. Check the store ID and password.")
    return page


def is_valid_payment(val_id, tran_id, amount):
    """Ask SSLCommerz itself. What the browser sends back is never trusted."""
    query = urlencode({
        "val_id": val_id,
        "store_id": settings.SSLCOMMERZ_STORE_ID,
        "store_passwd": settings.SSLCOMMERZ_STORE_PASSWORD,
        "format": "json",
    })
    result = _read_json(f"{_base_url()}/validator/api/validationserverAPI.php?{query}")
    try:
        paid = Decimal(str(result.get("amount")))
    except InvalidOperation:
        return False
    return (
        result.get("status") in ("VALID", "VALIDATED")
        and result.get("tran_id") == tran_id
        and paid == amount
        and str(result.get("risk_level", "0")) == "0"
    )