# Project Progress Report: MarketFlow

Project: Design and Development of a Multi-Vendor E-Commerce and Business Management Software System
Prepared by: Sadia Tarannum Pushpa
Status: Day 42 of 60 (Phase 6 complete)

## 1. Summary

MarketFlow is a multi-vendor marketplace in which small businesses open online shops and customers buy from several shops in one checkout. The complete buying journey and the complete order life are now working: customers browse, search, order, pay, follow, and cancel; business owners confirm or reject orders, verify payments, ship, and complete them. Stock, payment, and delivery are each tracked in their own status. The remaining work is reviews, sales reports, two AI features, a security review, and deployment.

## 2. Progress against the 60-Day Plan

| Phase | Days | Status |
|---|---|---|
| 1. Analysis and design | 1 to 6 | Complete |
| 2. Accounts and shops | 7 to 13 | Complete |
| 3. Catalog | 14 to 22 | Complete |
| 4. Marketplace | 23 to 28 | Complete |
| 5. Cart and checkout | 29 to 36 | Complete |
| 6. Order management | 37 to 42 | Complete |
| 7. Reviews and reports | 43 to 47 | Next |
| 8. AI features | 48 to 51 | Planned |
| 9. Testing and security | 52 to 55 | Planned |
| 10. Deployment and documentation | 56 to 60 | Planned |

## 3. Requirement Status

Of the 57 functional requirements in the Requirements Analysis Document: 47 are implemented, 1 is partial, and 9 are planned.

Planned requirements: seller view of customers (FR-39), reviews and ratings (FR-46, FR-47), sales reports, best sellers, and low-stock list (FR-49 to FR-51), and the AI features (FR-52 to FR-54).

## 4. What Has Been Built

### 4.1 Accounts and access control
- Registration as customer or business owner; the administrator role cannot be chosen at registration.
- Login and logout with hashed passwords; role-based access checked on the server.

### 4.2 Shops
- Shop profile, publish and unpublish, flat delivery charge, optional bKash and Nagad receiving numbers.
- Each business owner can see and change only their own shop.

### 4.3 Products
- Add, edit, delete, up to five images per product, draft and published states, low-stock indicator.
- CSV import with a template; every row is checked, errors are reported by row number, and nothing is saved if any row is invalid.

### 4.4 Marketplace
- Home page, product and shop lists, shop and product pages.
- Keyword search, filters (category, shop, price), and sorting.
- Draft products and shops are never visible to customers.

### 4.5 Cart, addresses, checkout, orders
- Session cart that works before login; items grouped by shop; totals calculated on the server.
- Up to five delivery addresses with Bangladesh mobile number validation.
- One order per shop, created in one database transaction; orders keep copies of prices, delivery charge, totals, and address.
- Order refused if a price or stock changed while the customer was on the checkout page.

### 4.6 Order management (business owners)
- Order list for the shop only, with status tabs and counts, search, paging, and a pending-orders alert on the dashboard.
- Order workflow: confirm, reject, start processing, ship, complete. Steps cannot be skipped or repeated.
- Stock is checked again and reduced at confirmation, inside one transaction. Two orders for the last item cannot both be confirmed.

### 4.7 Payments
- One payment record per order: cash on delivery, bKash, or Nagad.
- Customers enter the bKash or Nagad transaction ID; each ID can be used once per method.
- Sellers mark payments paid, failed, reopened, or refunded, following rules (for example, mobile payments need a transaction ID and cash payments are marked after shipping).
- No PIN, password, or card detail is requested or stored.

### 4.8 Delivery
- Courier, tracking number, and a note for the customer; delivery status (preparing, on the way, delivered, failed).
- Shipping needs a courier name; a failed delivery blocks completion until it is retried.
- Customers see delivery information on their order page.

### 4.9 Customer cancellation
- A customer can cancel an order only while it is pending; after confirmation they are told to contact the shop.

### 4.10 Administration
- Django Admin for users, shops, categories, products, orders, payments, and deliveries.

## 5. Quality and Security

| Area | What was done |
|---|---|
| Automated tests | More than 400 automated tests (run the test command for the exact number), including a complete customer journey and complete order life tests |
| Test cases | A test case document traces test cases to requirement IDs |
| Seller data isolation | Every seller query and action is limited to the logged-in seller's shop |
| Customer privacy | Orders, addresses, and cancellations are limited to the logged-in customer |
| Server-side rules | Prices, stock, delivery charges, totals, and every status change are decided on the server |
| Concurrency | Order rows and product rows are locked while an order is confirmed, paid, or cancelled |
| Input safety | Forms validated on the server; text escaped on pages; CSRF protection on all forms |
| Secrets | Secret key and settings kept in environment variables |

## 6. Documents Produced

- Software Requirements Specification, use case diagram, ER diagram, architecture document
- Order design, payment design, and order lifecycle documents (with status diagrams)
- Test case document
- Requirements Analysis Document (in preparation)

## 7. Not Yet Built

| Feature | Planned phase |
|---|---|
| Seller view of customers and their orders | Phase 7 |
| Reviews and ratings for completed orders | Phase 7 |
| Sales reports, best sellers, low-stock list | Phase 7 |
| AI product description drafting and interest-based discovery | Phase 8 |
| Security review | Phase 9 |
| Deployment, final documentation | Phase 10 |

## 8. Known Limitations

- Uploaded images need persistent storage when deployed; free hosting often deletes local files.
- A session cart belongs to one browser.
- Search uses simple word matching; it does not rank results or correct spelling.
- Payments are recorded and verified by the seller; there is no payment gateway or courier integration.
- A paid order that is cancelled needs a manual refund outside the system; the system records the refund.
- Names written in Bangla produce generic web addresses such as shop-2.