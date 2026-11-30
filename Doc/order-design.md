# Order Design: MarketFlow

## Tables

| Table | Purpose |
|---|---|
| Order | One order for one shop, placed by one customer |
| OrderItem | One product line inside an order |

A cart with products from several shops creates one Order per shop. Each seller sees only the orders of their own shop.

## Snapshot Rule

An order stores a copy of everything that could change later, so historical orders never change:

| Copied data | Stored in |
|---|---|
| Product name and unit price | OrderItem |
| Subtotal, delivery charge, total | Order |
| Shipping name, phone, address, city | Order |

## Order Status

| Status | Meaning | Changed by |
|---|---|---|
| Pending | Placed by the customer, waiting for the seller | System, at checkout |
| Confirmed | Seller accepted the order. Stock is reduced at this moment. | Seller |
| Processing | Seller is preparing the goods | Seller |
| Shipped | Seller handed the goods to delivery | Seller |
| Completed | Goods delivered | Seller |
| Rejected | Seller declined the order. Stock is not changed. | Seller |
| Cancelled | Customer cancelled while the order was still pending | Customer |

Allowed changes: Pending to Confirmed, Rejected, or Cancelled; Confirmed to Processing; Processing to Shipped; Shipped to Completed.

Payment status and delivery details are kept in their own tables, separate from the order status.

## Stock Rule

Stock is checked when the order is placed and checked again when the seller confirms it. Stock is reduced only at confirmation, inside a database transaction, so two orders cannot both take the last item.

## Protection Rules

- A customer or shop that has orders cannot be deleted. Accounts are deactivated and shops are unpublished instead.
- Deleting a product keeps old orders intact, because the order item keeps its own copy of the name and price.
- The database refuses an order item with a quantity below 1.
- Order numbers are random, so they cannot be guessed by counting.

## Placing an Order

When the customer clicks Place order, the server does the following inside one database transaction:

1. Reads the cart and the current prices from the database. The browser never sends prices.
2. Checks that the chosen address belongs to the logged-in customer.
3. Locks the products and checks stock and availability again.
4. Creates one Order per shop, with copied prices, delivery charge, and delivery address.
5. Compares the grand total with the total the customer saw on the checkout page. If they differ (for example the seller changed a price a moment ago), everything is cancelled and the customer is asked to review the new total.

If any step fails, nothing is saved. The cart is cleared only after all orders are saved.

## Known Limitations

- Stock is checked at placement but reduced only when the seller confirms, so two customers can place orders for the last item. The seller's confirmation checks stock again, and the second order cannot be confirmed.
- Database row locking is applied on production databases such as PostgreSQL. The development database (SQLite) serializes writes by itself.

## Delivery

Every order can have one delivery record with a courier, a tracking number, an optional note for the customer, a delivery status, and the shipping and delivery dates. The delivery status is separate from the order status and the payment status.

| Delivery status | Meaning |
|---|---|
| Preparing | Details entered, not yet shipped |
| On the way | Set when the seller marks the order as shipped |
| Delivered | Set when the seller marks the order as completed |
| Delivery failed | Recorded by the seller while the order is shipped; completion is blocked until the delivery is retried |

Rules: delivery details can be entered only while the order is confirmed, processing, or shipped. Marking an order as shipped needs a courier name. The courier name cannot be removed once the order is shipped. The system records the details typed by the seller; it is not connected to any courier company.

## Customer Cancellation

A customer can cancel their own order only while it is Pending, that is, before the seller confirms it. The order becomes Cancelled. Stock is not changed, because it is reduced only at confirmation. The payment record is not changed; if a payment was already marked Paid, the customer is told to contact the shop about the refund, and the seller can mark the payment as Refunded.

The customer's cancellation and the seller's confirmation both lock the order and check its status again, so if they happen at the same moment only one of them succeeds. After confirmation the customer must contact the shop.