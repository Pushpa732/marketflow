# Order Lifecycle: MarketFlow

Every order has three separate statuses. They are stored in separate tables and change independently, but some rules connect them.

## 1. Order Status

```mermaid
stateDiagram-v2
    [*] --> Pending : Customer places the order
    Pending --> Confirmed : Seller confirms, stock is reduced
    Pending --> Rejected : Seller rejects
    Pending --> Cancelled : Customer cancels
    Confirmed --> Processing : Seller starts processing
    Processing --> Shipped : Seller ships, courier name required
    Shipped --> Completed : Seller completes, delivery is marked delivered
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
```

## 2. Payment Status

```mermaid
stateDiagram-v2
    [*] --> Pending : Created with the order
    Pending --> Paid : Seller verifies the payment
    Pending --> Failed : Seller cannot verify the payment
    Failed --> Pending : Seller reopens the payment
    Paid --> Refunded : Seller returns the money
    Refunded --> [*]
```

## 3. Delivery Status

```mermaid
stateDiagram-v2
    state "On the way" as InTransit
    state "Delivery failed" as Failed
    [*] --> Preparing : Seller enters delivery details
    Preparing --> InTransit : Order is shipped
    InTransit --> Delivered : Order is completed
    InTransit --> Failed : Seller records a problem
    Failed --> InTransit : Seller retries
    Delivered --> [*]
```

## Rules That Connect the Statuses

| Rule | Why |
|---|---|
| Stock is checked when the order is placed and again when the seller confirms. It is reduced only at confirmation. | The seller decides whether to accept an order, and two customers cannot both take the last item. |
| A customer can cancel only while the order is Pending. | After confirmation the seller has reserved stock. |
| Bank or mobile payments (bKash, Nagad) can be marked Paid only after the customer enters a transaction ID. | The seller must have something to verify. |
| Cash on delivery can be marked Paid only after the order is shipped. | Cash is collected at delivery. |
| An order cannot be shipped without a courier name. | A shipped order must say who carries it. |
| An order cannot be completed while its delivery has failed. | It was not delivered. |
| Rejected and cancelled orders cannot be paid or reopened; a paid one can still be refunded. | Money received must be returnable. |
| Completed, rejected, and cancelled orders cannot be changed. | They are finished records. |

## Who Can Do What

| Action | Customer | Seller | Administrator |
|---|---|---|---|
| Place an order | Yes | No | No |
| Cancel a pending order | Yes (own orders) | No | No |
| Enter a transaction ID | Yes (own orders) | No | No |
| Confirm, reject, process, ship, complete | No | Yes (own shop) | Through the admin site |
| Update payment status | No | Yes (own shop) | Through the admin site |
| Enter delivery details | No | Yes (own shop) | Through the admin site |
| View an order | Own orders | Own shop's orders | All orders |