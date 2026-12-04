# Project Progress Report: MarketFlow

Project: Design and Development of a Multi-Vendor E-Commerce and Business Management Software System
Prepared by: Sadia Tarannum Pushpa
Status: Day 47 of 60 (Phase 7 complete)

## 1. Summary

MarketFlow is a multi-vendor marketplace in which small businesses open online shops and customers buy from several shops in one checkout. All the core business functions are now working: browsing and searching, ordering, payments, delivery, the full order workflow, customer reviews, and business reports for sellers. The remaining work is the two AI features (Phase 8), a security review (Phase 9), and deployment with the final documents (Phase 10).

## 2. Progress against the 60-Day Plan

| Phase | Days | Status |
|---|---|---|
| 1. Analysis and design | 1 to 6 | Complete |
| 2. Accounts and shops | 7 to 13 | Complete |
| 3. Catalog | 14 to 22 | Complete |
| 4. Marketplace | 23 to 28 | Complete |
| 5. Cart and checkout | 29 to 36 | Complete |
| 6. Order management | 37 to 42 | Complete |
| 7. Reviews and reports | 43 to 47 | Complete |
| 8. AI features | 48 to 51 | Next |
| 9. Testing and security | 52 to 55 | Planned |
| 10. Deployment and documentation | 56 to 60 | Planned |

## 3. Requirement Status

Of the 57 functional requirements in the Requirements Analysis Document: 54 are implemented and 3 are planned. The planned ones are the AI features (FR-52 to FR-54).

## 4. What Has Been Built

### 4.1 Accounts, shops, and products
- Registration as customer or business owner; role-based access checked on the server.
- Shop profile, publishing, delivery charge, and payment numbers; each business owner sees only their own shop.
- Products with images, stock, low-stock levels, and a CSV import that checks every row and saves nothing if any row is wrong.

### 4.2 Marketplace and checkout
- Home page, listings, shop and product pages; keyword search, filters, and sorting; draft shops and products are never visible.
- Session cart, saved delivery addresses, and a checkout that creates one order per shop in one database transaction, with copied prices and addresses.

### 4.3 Order management
- Seller order list with status tabs, search, and a pending alert; workflow: confirm, reject, process, ship, complete.
- Stock is checked again and reduced at confirmation, inside one transaction.
- Customers can cancel an order while it is pending.
- Payments (cash on delivery, bKash, Nagad) are recorded and verified by the seller; delivery (courier, tracking number, status) is recorded separately; the three statuses are independent.

### 4.4 Reviews and ratings
- Only the buyer of a completed order can review an item, once per item; rating 1 to 5 and an optional comment.
- Shop and product pages show the average rating, a star chart, and the latest reviews with masked names and a verified-buyer label.
- Administrators can hide an inappropriate review; hidden reviews are not shown or counted.

### 4.5 Seller reports
- Sales report: daily (any period up to 366 days) and monthly (last 12 months), with orders, sales, units, paid and unpaid amounts, and a CSV download. Only accepted orders count as sales; dates use Bangladesh time.
- Best-selling products, low-stock list with recent sales, and a customer list with orders and spending.
- Dashboard alerts for pending orders and low stock.

### 4.6 Administration
- Django Admin for users, shops, categories, products, orders, payments, deliveries, and reviews.

## 5. Quality and Security

| Area | What was done |
|---|---|
| Automated tests | Several hundred automated tests (run the test command for the exact number), including complete customer, order life, and Phase 7 journey tests |
| Test cases | A test case document traces test cases to requirement IDs |
| Data isolation | Every seller and customer query and action is limited to the logged-in user's own data, and tests prove it on every page |
| Server-side rules | Prices, stock, totals, every status change, and every report number are calculated on the server |
| Concurrency | Order, payment, and product rows are locked when stock or status changes |
| Input safety | Forms validated on the server; text escaped on pages (including review comments); CSRF protection on all forms |
| Secrets | Secret key and settings kept in environment variables |

## 6. Documents Produced

- Software Requirements Specification, use case diagram, ER diagram, architecture document
- Order, payment, review, and report design documents; order lifecycle diagrams
- Test case document
- Requirements Analysis Document (in preparation)

## 7. Not Yet Built

| Feature | Planned phase |
|---|---|
| AI product description drafting and interest-based product discovery | Phase 8 |
| Security review and final testing | Phase 9 |
| Deployment, README, user guide, final report | Phase 10 |

## 8. Known Limitations

- Uploaded images need persistent storage when deployed; free hosting often deletes local files.
- A session cart belongs to one browser.
- Search uses simple word matching; it does not rank results or correct spelling.
- Payments are recorded and verified by the seller; there is no payment gateway or courier integration.
- A paid order that is cancelled needs a manual refund outside the system; the system records the refund.
- Reports are calculated when the page opens, which is fine for a small marketplace; very large shops would need pre-calculated summaries.
- Names written in Bangla produce generic web addresses such as shop-2.