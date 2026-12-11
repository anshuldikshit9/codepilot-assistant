"""Shopping-cart calculations used by the interactive source-code demo."""
from decimal import Decimal


def calculate_total(items, discount_percent=0):
    """Validate cart items and apply a percentage discount using decimal arithmetic."""
    discount = Decimal(str(discount_percent))
    if not 0 <= discount <= 100:
        raise ValueError("Discount must be between 0 and 100")
    total = Decimal("0")
    for item in items:
        price = Decimal(str(item["price"]))
        quantity = item["quantity"]
        if price < 0 or isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise ValueError("Invalid price or quantity")
        total += price * quantity
    return (total * (1 - discount / 100)).quantize(Decimal("0.01"))
