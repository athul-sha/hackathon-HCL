
from collections import defaultdict


def build_stock(warehouse_stock):

    stock = defaultdict(int)

    for item in warehouse_stock:

        on_hand = int(item["on_hand_qty"])
        reserved = int(item["reserved_qty"])

        if on_hand < 0 or reserved < 0:
            raise ValueError("Invalid inventory quantity")

        available = max(
            0,
            on_hand - reserved
        )

        stock[item["sku"]] += available

    return stock


def reserve_stock(stock, sku, required_qty):

    required_qty = int(required_qty)

    if required_qty < 0:
        raise ValueError("Invalid required quantity")

    available = stock.get(sku, 0)

    used = min(
        available,
        required_qty
    )

    stock[sku] = available - used

    shortage = required_qty - used

    return shortage
