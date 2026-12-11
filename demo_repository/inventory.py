"""Inventory reservation with explicit validation and failure handling."""
from threading import Lock


class Inventory:
    def __init__(self, stock):
        self.stock = dict(stock)
        self._lock = Lock()

    def reserve(self, product_id, quantity):
        """Atomically reserve stock so concurrent checkouts cannot oversell."""
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise ValueError("Quantity must be a positive integer")
        with self._lock:
            available = self.stock.get(product_id, 0)
            if available < quantity:
                raise ValueError("Insufficient stock")
            self.stock[product_id] = available - quantity
            return self.stock[product_id]
