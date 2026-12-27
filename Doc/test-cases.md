# Test Cases: Phase 2 (Accounts and Shops)

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-01 | Customer registers | FR-C7 | Open Register, fill the form with role Customer, submit | Account created, user logged in, success message | As expected | Pass |
| TC-02 | Seller registers | FR-S1 | Open Register, fill the form with role Seller, submit | Account created with role seller | As expected | Pass |
| TC-03 | Register as administrator | NFR-2 | Send a registration with role "admin" | Request rejected, no account created | As expected | Pass |
| TC-04 | Login with correct password | FR-C7 | Open Login, enter valid username and password | User logged in, redirected to home | As expected | Pass |
| TC-05 | Login with wrong password | NFR-1 | Enter a wrong password | Error shown, user not logged in | As expected | Pass |
| TC-06 | Visitor opens seller dashboard | NFR-2 | Open /seller/dashboard/ while logged out | Redirected to login page | As expected | Pass |
| TC-07 | Customer opens seller dashboard | NFR-2, FR-S13 | Log in as customer, open /seller/dashboard/ | "Access Denied" page (403) | As expected | Pass |
| TC-08 | Seller creates shop profile | FR-S2 | Log in as seller, open Create your shop, save | Shop saved with automatic slug | As expected | Pass |
| TC-09 | Seller data isolation | FR-S13 | Log in as a second seller, open Dashboard | Only own shop shown, never another seller's | As expected | Pass |
| TC-10 | Publish without description | FR-S2 | Click Publish on a shop with no description | Error message, shop stays Draft | As expected | Pass |
| TC-11 | Publish shop | FR-S2 | Click Publish on a complete shop | Shop appears on the home page | As expected | Pass |
| TC-12 | Unpublish shop | FR-S2 | Click Unpublish | Shop disappears from the home page | As expected | Pass |

## Phase 3: Catalog (Products and Images)

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-13 | Seller adds a product | FR-S3 | Open Add product, fill the form, save | Product saved under the seller's own shop | As expected | Pass |
| TC-14 | Price of zero | NFR-10 | Add a product with price 0 | Error shown, nothing saved | As expected | Pass |
| TC-15 | Seller edits own product | FR-S3 | Click Edit, change the price, save | New price saved and shown in list | As expected | Pass |
| TC-16 | Seller deletes own product | FR-S3 | Click Delete, then confirm | Confirmation page first, then product removed | As expected | Pass |
| TC-17 | Edit another seller's product | FR-S13 | Open another seller's product edit address | 404 Not Found, data unchanged | As expected | Pass |
| TC-18 | Customer opens product pages | NFR-2 | Log in as customer, open /seller/products/ | Access Denied (403) | As expected | Pass |
| TC-19 | Upload a valid image | FR-S4 | Open Images, upload a JPG or PNG | Image saved and shown as Main | As expected | Pass |
| TC-20 | Upload a non-image file | FR-S4 | Upload a .txt file | Error shown, nothing saved | As expected | Pass |
| TC-21 | Upload more than 5 images | FR-S4 | Upload a 6th image | Upload blocked with a message | As expected | Pass |
| TC-22 | Low-stock alert | FR-S11 | Add a product with stock below its alert level | Red "Low stock" badge in the list | As expected | Pass |

## Phase 3: CSV Import

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-23 | Download CSV template | FR-S5 | Open Import CSV, click Download CSV template | File with header and two example rows downloads | As expected | Pass |
| TC-24 | Import a valid CSV | FR-S5 | Upload a correct file | Products saved as drafts in the seller's own shop, success message | As expected | Pass |
| TC-25 | Upload a non-CSV file | FR-S5 | Upload a .txt or .jpg file | Error: only .csv files accepted | As expected | Pass |
| TC-26 | Missing required column | FR-S5 | Upload a file without the price column | Error naming the missing column | As expected | Pass |
| TC-27 | Invalid values in rows | FR-S5, NFR-10 | Upload rows with a bad price, bad stock, or empty name | Report listing each problem per row | As expected | Pass |
| TC-28 | Unknown category | FR-S5 | Upload a row with a category that does not exist | Row error naming the category | As expected | Pass |
| TC-29 | One bad row | FR-S5, NFR-8 | Upload a file with one good and one bad row | Nothing imported (all-or-nothing) | As expected | Pass |
| TC-30 | Duplicate product name | FR-S5 | Upload the same valid file twice | Second upload rejected, no duplicates | As expected | Pass |
| TC-31 | Import goes to own shop only | FR-S13 | Import as seller2, check seller1's products | Products appear only in seller2's shop | As expected | Pass |
| TC-32 | Customer opens import page | NFR-2 | Log in as customer, open /seller/products/import/ | Access Denied (403) | As expected | Pass |


## Phase 4: Marketplace and Search

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-33 | Browse without logging in | FR-C1 | Log out, open home, products, shops, a shop page, a product page | All pages open without login | As expected | Pass |
| TC-34 | Draft product is hidden | FR-C13, NFR-2 | Open a draft product's address, search for its name | 404 page, never in listings or search | As expected | Pass |
| TC-35 | Draft shop is hidden | FR-C13, NFR-2 | Open a draft shop's address, search for its name | 404 page, shop and its products never listed | As expected | Pass |
| TC-36 | Keyword search | FR-C2 | Search "shirt" (and "SHIRT") | Matching products found, capital letters ignored | As expected | Pass |
| TC-37 | Multi-word search | FR-C2 | Search "blue shirt" | Products containing all words found | As expected | Pass |
| TC-38 | Search by shop or category | FR-C2 | Search a shop name, then a category name | Shop, its products, or category link shown | As expected | Pass |
| TC-39 | Search with no result | FR-C2 | Search "zzzz" | Friendly "No results" message | As expected | Pass |
| TC-40 | Unsafe search text | NFR-1, NFR-3 | Search `<script>alert(1)</script>` and `' OR 1=1 --` | Shown as plain text, no popup, no error | As expected | Pass |
| TC-41 | Filter by category | FR-C3 | Choose a category and click Apply | Only products of that category | As expected | Pass |
| TC-42 | Filter by price range | FR-C3 | Set min 400 and max 500 | Only products priced in that range | As expected | Pass |
| TC-43 | Combined filters | FR-C3 | Combine category, shop, and price | Only products matching all filters | As expected | Pass |
| TC-44 | Invalid filter input | NFR-7 | Minimum above maximum, text as price, unknown shop in address | Clear error message, no crash page | As expected | Pass |
| TC-45 | Sorting | FR-C3 | Choose each sort option | Products in the correct order | As expected | Pass |
| TC-46 | Pagination keeps choices | NFR-5 | Sort, then go to page 2 | Sort and filters stay on page 2 | As expected | Pass |
| TC-47 | Friendly 404 page | NFR-7 | Open a page that does not exist (with DEBUG off) | Friendly 404 page with buttons | As expected | Pass |

## Phase 5: Shopping Cart

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-48 | Add to cart without logging in | FR-C6 | Log out, open a product, click Add to cart | Item appears in the cart, navbar count updates | As expected | Pass |
| TC-49 | Add the same product twice | FR-C6 | Add a product, then add it again | Quantity increases, no duplicate line | As expected | Pass |
| TC-50 | Cart with two shops | FR-C6, FR-C10 | Add products from two shops | Items grouped by shop, each shop has a subtotal, total is correct | As expected | Pass |
| TC-51 | Update and remove | FR-C6 | Change a quantity, set 0, click Remove | Totals update, items disappear | As expected | Pass |
| TC-52 | Quantity above stock | NFR-10 | Add more than the stock | Quantity limited to stock, warning shown | As expected | Pass |
| TC-53 | Unavailable product | FR-C13 | Try to add an out-of-stock, draft, or draft-shop product | Not added (message or 404) | As expected | Pass |
| TC-54 | Invalid quantity | NFR-7 | Send abc, -3, 0, or 1000 as quantity | Rejected with a clear message | As expected | Pass |
| TC-55 | Price tampering | NFR-10 | Send a fake price with the add request | Fake price ignored, real price used | As expected | Pass |
| TC-56 | Product changes after adding | NFR-10 | Seller unpublishes, changes price, or sells out a product in a cart | Cart shows current data and explains any removal | As expected | Pass |
| TC-57 | Login keeps the cart | FR-C7 | Fill the cart as a visitor, then log in | Cart is still there | As expected | Pass |
| TC-58 | Cart privacy | NFR-2 | Open the cart in a second browser | Second visitor sees an empty cart | As expected | Pass |

## Phase 5: Delivery Addresses

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-59 | Customer adds an address | FR-C8 | Log in as customer, open My addresses, add an address | Address saved, shown in the list | As expected | Pass |
| TC-60 | First address is default | FR-C8 | Add the first address, then a second | First is default, second is not | As expected | Pass |
| TC-61 | Change the default | FR-C8 | Tick default on a new address, or click Make default | Only one address is default | As expected | Pass |
| TC-62 | Invalid phone number | FR-C8, NFR-7 | Save an address with phone 12345 | Clear error, nothing saved | As expected | Pass |
| TC-63 | Edit and delete own address | FR-C8 | Edit, then delete an address | Changes saved, deletion needs confirmation | As expected | Pass |
| TC-64 | Address limit | NFR-7 | Try to add a sixth address | Blocked with a message | As expected | Pass |
| TC-65 | Another customer's address | FR-C13 | Open another customer's address edit or delete address | 404 Not Found, data unchanged | As expected | Pass |
| TC-66 | Seller opens address pages | NFR-2 | Log in as seller, open /my/addresses/ | Access Denied (403) | As expected | Pass |
| TC-67 | Visitor opens address pages | NFR-2 | Log out, open /my/addresses/ | Redirected to login | As expected | Pass |

## Phase 5: Checkout Page and Delivery Charges

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-68 | Visitor goes to checkout | FR-C7 | Log out, fill the cart, click Proceed to checkout | Redirected to login, then back to checkout with the cart intact | As expected | Pass |
| TC-69 | Seller opens checkout | NFR-2 | Log in as seller, open /checkout/ | Redirected to cart with a message | As expected | Pass |
| TC-70 | Checkout with empty cart | NFR-7 | Open /checkout/ with an empty cart | Redirected to cart with a message | As expected | Pass |
| TC-71 | Delivery charge per shop | FR-C10, NFR-10 | Order from two shops with different charges | Each shop shows its own delivery charge and total, grand total is correct | As expected | Pass |
| TC-72 | Free delivery | NFR-10 | Seller sets charge 0 | Delivery shown as Free | As expected | Pass |
| TC-73 | Seller delivery charge validation | NFR-7 | Enter -5, 5001, or text as charge | Rejected with an error | As expected | Pass |
| TC-74 | Address selection | FR-C8 | Open checkout with several saved addresses | Default address preselected, others selectable | As expected | Pass |
| TC-75 | Another customer's address | FR-C13 | Add ?address= with another customer's address number | Ignored, default used, address never shown | As expected | Pass |
| TC-76 | No saved address | FR-C8 | Open checkout without an address | Prompt to add one, then return to checkout | As expected | Pass |
| TC-77 | Unsafe return address | NFR-3 | Open Add address with ?next=https://evil.example/ and save | Ignored, user stays on this website | As expected | Pass |

## Phase 5: Placing Orders

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-78 | Place an order | FR-C9 | Customer with address clicks Place order | Order created as Pending, cart emptied | As expected | Pass |
| TC-79 | Cart from two shops | FR-C10 | Order products from two shops | Two orders, each with only its own shop's items | As expected | Pass |
| TC-80 | Prices and address copied | NFR-10 | Place an order, then change the product price and the saved address | Order keeps the old price and address | As expected | Pass |
| TC-81 | Stock at placement | FR-S8 | Place an order | Stock is not reduced yet (reduced when the seller confirms) | As expected | Pass |
| TC-82 | Price changes during checkout | NFR-10 | Seller changes a price while the customer is on checkout, then the customer clicks Place order | Order refused with a message, nothing saved | As expected | Pass |
| TC-83 | Stock drops during checkout | NFR-10 | Lower stock below the cart quantity, then place the order | Order refused, cart corrected | As expected | Pass |
| TC-84 | Another customer's address | FR-C13 | Send another customer's address number | Ignored, order refused | As expected | Pass |
| TC-85 | Tampered totals | NFR-10 | Send fake price, subtotal, delivery, and total values | Ignored, real values used | As expected | Pass |
| TC-86 | Failure in the middle | NFR-8 | Force an error while saving the second order | No order and no item saved | As expected | Pass |
| TC-87 | Double submit | NFR-8 | Submit the checkout twice | Only one order created | As expected | Pass |
| TC-88 | Order history | FR-C11 | Open My orders | Only the customer's own orders, newest first | As expected | Pass |
| TC-89 | Another customer's order | FR-C13 | Open another customer's order address | 404 Not Found | As expected | Pass |
| TC-90 | Visitor or seller places order | NFR-2 | Send the checkout form without a customer login | Redirected or refused, no order | As expected | Pass |

## Phase 5: Payment Records

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-91 | Seller enters payment numbers | FR-S9 | Enter a bKash number in the shop profile | Saved, invalid numbers rejected | As expected | Pass |
| TC-92 | Cash on delivery | FR-C9 | Place an order with Cash on delivery | Payment record created as Pending | As expected | Pass |
| TC-93 | bKash order | FR-C9 | Place an order with bKash (shop has a number) | Payment created, order page shows seller's number and instructions | As expected | Pass |
| TC-94 | Method not accepted | FR-C9 | Choose a method that a shop in the cart does not accept | Method disabled at checkout, refused if forced | As expected | Pass |
| TC-95 | Submit transaction ID | FR-C9 | Enter a transaction ID on the order page | Saved in capital letters, payment stays Pending | As expected | Pass |
| TC-96 | Invalid or reused transaction ID | NFR-7, NFR-10 | Enter a badly formatted ID, or an ID used by another order | Rejected with a clear message | As expected | Pass |
| TC-97 | Payment kept separate | FR-S9 | Check an order with a pending payment | Order status and payment status are independent | As expected | Pass |
| TC-98 | No sensitive payment data | NFR-1 | Check the checkout and order pages | No PIN, password, or card field anywhere | As expected | Pass |
| TC-99 | Another customer's payment | FR-C13 | Submit an ID for another customer's order | 404 Not Found, nothing changed | As expected | Pass |
| TC-100 | Payment ID locked | NFR-10 | Seller marks the payment, customer tries to change the ID | Change refused | As expected | Pass |

## Phase 5: System Test

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-101 | Complete journey | FR-01 to FR-43 | Seller sets up shop and product; visitor browses, searches, filters; registers; adds address; orders with bKash; submits transaction ID | Order and payment created with correct totals, cart emptied, stock unchanged, order page shows the transaction ID | As expected | Pass |
| TC-102 | Order privacy in the journey | FR-34, NFR-06 | Another customer and the seller open the customer's order page | 404 for the other customer, 403 for the seller | As expected | Pass |
| TC-103 | Price snapshot in the journey | FR-32, NFR-07 | Seller changes the price after the order | The order keeps the old price | As expected | Pass |

## Phase 6: Seller Order List

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-104 | Seller sees own orders | FR-35 | Log in as seller, open Orders | Only the orders of the seller's shop, newest first | As expected | Pass |
| TC-105 | Order isolation | FR-11, NFR-06 | Open another shop's order address | 404 Not Found, no customer data shown | As expected | Pass |
| TC-106 | Status tabs and counts | FR-35 | Click each status tab | Correct orders and counts, other shops not counted | As expected | Pass |
| TC-107 | Search orders | FR-35 | Search by order number, customer name, and phone | Matching orders of this shop only | As expected | Pass |
| TC-108 | Invalid filter input | NFR-04 | Open ?status=hacker and a very long search | No crash, invalid status ignored | As expected | Pass |
| TC-109 | Paging keeps the filter | NFR-12 | Filter by Pending with more than 10 orders, go to page 2 | Filter stays on page 2 | As expected | Pass |
| TC-110 | Order details | FR-35 | Open an order | Items, delivery details, and payment shown | As expected | Pass |
| TC-111 | Transaction ID visible | FR-41 | Open a bKash order whose customer submitted an ID | The seller sees the transaction ID | As expected | Pass |
| TC-112 | Dashboard alert | FR-48 | Place a new order, open the dashboard | Alert with the number of pending orders | As expected | Pass |
| TC-113 | Customer or visitor opens seller orders | NFR-02 | Open /seller/orders/ as customer, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 6: Order Workflow

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-114 | Confirm an order | FR-36, FR-37 | Seller confirms a pending order with enough stock | Status Confirmed, stock reduced by the ordered quantity | As expected | Pass |
| TC-115 | Not enough stock | FR-37 | Seller confirms an order that needs more than the stock | Refused with the product named, status and stock unchanged | As expected | Pass |
| TC-116 | All or nothing | NFR-08 | Confirm an order where only one of two items is short | No stock reduced for either item | As expected | Pass |
| TC-117 | Reject an order | FR-36 | Seller rejects a pending order | Status Rejected, stock unchanged | As expected | Pass |
| TC-118 | Double confirmation | FR-37 | Confirm the same order twice | Stock reduced only once | As expected | Pass |
| TC-119 | Last item, two orders | FR-37 | Two orders need the last items; confirm both | First confirmed, second refused, stock never negative | As expected | Pass |
| TC-120 | Status steps in order | FR-36 | Move an order from Confirmed to Completed | Each step works; skipping or repeating a step is refused | As expected | Pass |
| TC-121 | Finished orders are locked | FR-36 | Try any action on a completed, rejected, or cancelled order | Refused, status unchanged | As expected | Pass |
| TC-122 | Deleted product | FR-37 | Delete a product that is in a pending order, then confirm | Refused with an explanation | As expected | Pass |
| TC-123 | Another seller's order | FR-11, NFR-06 | Another seller posts an action for the order | 404 Not Found, nothing changed | As expected | Pass |
| TC-124 | Customer or visitor uses seller actions | NFR-02 | Send an action as a customer, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 6: Payment Status Actions

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-125 | Mark a verified payment as paid | FR-42 | bKash order with a transaction ID; seller clicks Mark as paid | Payment Paid, paid time recorded, order status unchanged | As expected | Pass |
| TC-126 | Paid without a transaction ID | FR-42 | bKash or Nagad order without an ID | Mark as paid is disabled and refused if forced | As expected | Pass |
| TC-127 | Cash on delivery before shipping | FR-42 | Try Mark as paid on a Pending, Confirmed, or Processing COD order | Refused with an explanation | As expected | Pass |
| TC-128 | Cash on delivery after shipping | FR-42 | Ship the order, then Mark as paid | Payment Paid | As expected | Pass |
| TC-129 | Failed and reopen | FR-42, FR-41 | Mark as failed, then Reopen | Customer cannot change the ID while failed, can after reopening | As expected | Pass |
| TC-130 | Refund | FR-42 | Mark a paid payment as refunded | Status Refunded, paid time kept, no further actions | As expected | Pass |
| TC-131 | Invalid payment steps | FR-42 | Try paid to failed, failed to paid, pending to refunded | Refused, status unchanged | As expected | Pass |
| TC-132 | Rejected or cancelled order | FR-42 | Mark paid or reopen a payment of a rejected order | Refused; failed and refund still possible | As expected | Pass |
| TC-133 | Separate statuses | FR-40 | Change the payment status of a confirmed order | Order status does not change | As expected | Pass |
| TC-134 | Another seller's payment | FR-11, NFR-06 | Another seller posts a payment action | 404 Not Found, nothing changed | As expected | Pass |
| TC-135 | Customer or visitor uses payment actions | NFR-02 | Send an action as a customer, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 6: Delivery and Tracking

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-136 | Enter delivery details | FR-44 | Seller confirms an order, then enters courier, tracking number, and a note | Saved and shown in the Delivery box | As expected | Pass |
| TC-137 | Details only for active orders | FR-44 | Try to enter details for pending, rejected, cancelled, or completed orders | Refused, nothing saved | As expected | Pass |
| TC-138 | Tracking number validation | NFR-04 | Enter a tracking number that is too short or has spaces | Rejected with a clear message | As expected | Pass |
| TC-139 | Shipping needs a courier | FR-44 | Mark an order as shipped without a courier name | Refused with an explanation, status unchanged | As expected | Pass |
| TC-140 | Shipping starts the delivery | FR-44 | Mark an order as shipped | Delivery becomes On the way with the shipping date | As expected | Pass |
| TC-141 | Completing delivers | FR-44 | Mark a shipped order as completed | Delivery becomes Delivered with the date | As expected | Pass |
| TC-142 | Failed delivery | FR-44 | Mark delivery as failed, then try to complete | Completion refused until the delivery is retried | As expected | Pass |
| TC-143 | Retry delivery | FR-44 | Retry a failed delivery | Delivery returns to On the way | As expected | Pass |
| TC-144 | Customer sees delivery | FR-45 | Customer opens a shipped order | Courier, tracking number, note, status, and dates shown | As expected | Pass |
| TC-145 | Three separate statuses | FR-40, FR-44 | Ship and complete an order with a pending payment | Payment status does not change | As expected | Pass |
| TC-146 | Another seller's delivery | FR-11, NFR-06 | Another seller opens or changes the delivery | 404 Not Found, nothing changed | As expected | Pass |
| TC-147 | Customer or visitor uses delivery pages | NFR-02 | Open the seller delivery page as a customer, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 6: Customer Cancellation

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-148 | Cancel a pending order | FR-38 | Customer opens a pending order and clicks Cancel order | Status Cancelled, success message | As expected | Pass |
| TC-149 | Cancel after confirmation | FR-38 | Try to cancel a confirmed, processing, shipped, completed, or rejected order | Refused, status unchanged, customer told to contact the shop | As expected | Pass |
| TC-150 | Cancel twice | FR-38 | Cancel the same order again | Refused with "already cancelled" | As expected | Pass |
| TC-151 | Seller cannot confirm a cancelled order | FR-36 | Cancel an order, then try to confirm it | Refused, status stays Cancelled | As expected | Pass |
| TC-152 | Confirmed first | FR-36, FR-38 | The seller confirms an order, then the customer tries to cancel | Cancellation refused | As expected | Pass |
| TC-153 | Stock and payment untouched | FR-37, FR-40 | Cancel a pending order | Stock unchanged, payment unchanged | As expected | Pass |
| TC-154 | Seller sees the change | FR-35 | Customer cancels; seller opens Orders | Order under the Cancelled tab, pending count reduced | As expected | Pass |
| TC-155 | Paid order cancelled | FR-42 | Cancel an order whose payment is Paid | Customer told to ask for a refund; seller can mark it Refunded | As expected | Pass |
| TC-156 | Another customer's order | FR-34, NFR-06 | Another customer posts a cancellation | 404 Not Found, status unchanged | As expected | Pass |
| TC-157 | Seller or visitor cancels | NFR-02 | Send the cancellation as a seller, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 6: Order Life System Test

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-158 | Prepaid order from start to finish | FR-31 to FR-45 | Place a bKash order, confirm, enter the transaction ID, mark paid, add delivery, process, ship, complete | All three statuses end correctly, stock reduced once, customer sees the whole story | As expected | Pass |
| TC-159 | Cash on delivery order | FR-42 | Confirm, try to mark paid early, ship, mark paid, complete | Paid is refused until shipped, then accepted | As expected | Pass |
| TC-160 | Failed delivery | FR-44 | Ship, mark the delivery failed, try to complete, retry, complete | Completion refused until the retry | As expected | Pass |
| TC-161 | Cancelled and rejected orders | FR-36, FR-38 | Cancel one order and reject another | Stock unchanged, no later confirmation possible | As expected | Pass |
| TC-162 | Refund after cancellation | FR-42 | Mark a bKash payment paid, cancel the order, refund | Customer told about the refund, payment becomes Refunded | As expected | Pass |
| TC-163 | Last items | FR-37 | Two orders need the last items | Only the first can be confirmed, stock never negative | As expected | Pass |
| TC-164 | Cart from two shops | FR-31 | Order from two shops, each seller confirms their own order | Orders and stock are independent | As expected | Pass |
| TC-165 | Isolation across the whole lifecycle | FR-11, NFR-06 | Another seller and another customer try every action | 404 Not Found, nothing changed | As expected | Pass |
| TC-166 | Pending count | FR-48 | Place, confirm, and reject orders | The dashboard count follows | As expected | Pass |

## Phase 7: Reviews (Rules and Data)

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-167 | Review a completed order | FR-46 | Create a review for an item of a completed order by its buyer | Review saved with shop, product, and customer copied from the order | As expected | Pass |
| TC-168 | Order not completed | FR-46 | Try to review an item of a pending, confirmed, processing, shipped, rejected, or cancelled order | Refused with an explanation | As expected | Pass |
| TC-169 | Not the buyer | FR-46, NFR-06 | Another customer tries to review the item | Refused, nothing saved | As expected | Pass |
| TC-170 | One review per item | FR-46 | Review the same item twice | Second review refused | As expected | Pass |
| TC-171 | Rating range | FR-46, NFR-04 | Try ratings 0, 6, text, empty | Refused by the code and by the database | As expected | Pass |
| TC-172 | Comment length | NFR-04 | Send comments of 1000 and 1001 characters | 1000 accepted, 1001 refused | As expected | Pass |
| TC-173 | Product deleted later | FR-46 | Delete the product after the review | Review stays, linked to the shop | As expected | Pass |
| TC-174 | Shop and product rating | FR-47 | Create reviews with different ratings | Correct average (one decimal) and count | As expected | Pass |
| TC-175 | Hidden reviews | FR-56 | Hide a review in the admin site | It is not counted in any rating | As expected | Pass |
| TC-176 | Admin consistency check | NFR-07 | Create a review in the admin site with a wrong customer, wrong shop, or uncompleted order | Refused | As expected | Pass |

## Phase 7: Review Screens

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-177 | Items waiting for review | FR-46 | Customer opens My reviews | Only completed, unreviewed items of the customer are listed | As expected | Pass |
| TC-178 | Write a review | FR-46 | Choose a rating, add a comment, save | Review saved with shop, product, and customer from the order | As expected | Pass |
| TC-179 | Invalid review input | NFR-04 | Send no rating, a rating of 0 or 6, or a 1001-character comment | Error shown, nothing saved | As expected | Pass |
| TC-180 | Order not completed | FR-46 | Open the review page of an item from an uncompleted order | Redirected with an explanation | As expected | Pass |
| TC-181 | Edit a review | FR-46 | Open the review again and change it | One review, updated | As expected | Pass |
| TC-182 | Hidden review cannot be edited | FR-56 | Hide a review in the admin site, then try to edit it | Edit refused, review unchanged | As expected | Pass |
| TC-183 | Ratings on shop and product pages | FR-47 | Open shop and product pages with reviews | Average, count, star chart, and latest reviews shown | As expected | Pass |
| TC-184 | Reviewer privacy | NFR-06 | Open a page with a review | The reviewer's name is masked, with a Verified buyer label | As expected | Pass |
| TC-185 | Hidden reviews | FR-56 | Hide a review | Not shown and not counted | As expected | Pass |
| TC-186 | Script in a comment | NFR-04 | Write a comment containing a script | Shown as plain text | As expected | Pass |
| TC-187 | Another customer's item | FR-34, NFR-06 | Open or post to another customer's review address | 404 Not Found, nothing saved | As expected | Pass |
| TC-188 | Seller or visitor writes a review | NFR-02 | Open the review pages as a seller, then logged out | Access Denied, then login page | As expected | Pass |

## Phase 7: Reports and Insights

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-189 | What counts as a sale | FR-49 | Create orders in every status on one day | Only confirmed, processing, shipped, and completed orders count; rejected and cancelled orders are counted as lost | As expected | Pass |
| TC-190 | Daily report | FR-49 | Open Reports | Last 30 days, empty days shown as zeros, totals equal the sum of the rows | As expected | Pass |
| TC-191 | Chosen period | FR-49 | Choose start and end dates | Both days included, orders outside excluded | As expected | Pass |
| TC-192 | Invalid dates | NFR-04 | Enter text, a start after the end, or a period over 366 days | Clear message, default period used | As expected | Pass |
| TC-193 | Bangladesh dates | FR-49 | Orders at 23:30 and 00:30 around midnight | Counted on the correct local days | As expected | Pass |
| TC-194 | Paid and not yet paid | FR-49 | Orders with paid, pending, and refunded payments | Paid counts only Paid payments | As expected | Pass |
| TC-195 | Monthly report | FR-49 | Open the monthly view | Last 12 months, empty months shown | As expected | Pass |
| TC-196 | CSV download | FR-49 | Click Download CSV | File with a header, one row per period, and a total row | As expected | Pass |
| TC-197 | Report isolation | FR-11, NFR-06 | Compare two sellers' reports and files | Each sees only their own numbers | As expected | Pass |
| TC-198 | Best sellers | FR-50 | Sell products, rename and delete some | Ranked by units, renamed once, deleted listed | As expected | Pass |
| TC-199 | Low-stock list | FR-51 | Lower stock below the alert level | Product listed with recent sales; dashboard alert shown | As expected | Pass |
| TC-200 | Customer list | FR-39 | Open the Customers tab | Customers with orders, spending, and a link to their orders | As expected | Pass |
| TC-201 | Customer search and filter | FR-39 | Search by name or phone, use the Orders button | Matching customers; order list filtered | As expected | Pass |
| TC-202 | Report access | NFR-02 | Open report pages as a visitor and as a customer | Login page, then Access Denied | As expected | Pass |
| TC-203 | Phase 7 journey | FR-39, FR-46, FR-47, FR-49 to FR-51 | Complete orders, cancel one, write reviews, hide one | Reports, ratings, and customers all match the real data | As expected | Pass |

## Phase 8: AI Features

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-204 | AI switched off | FR-54 | Run the site with AI_PROVIDER=none | No AI box on the product form; Discover works with keywords; nothing breaks | As expected | Pass |
| TC-205 | AI service fails | FR-54, NFR-09 | Stop the AI service or use a wrong key | Friendly message; seller can write the description; customer still gets keyword results | As expected | Pass |
| TC-206 | Every failure type | FR-54 | Simulate no network, timeout, 429, 403, 404, 500, empty and unreadable answers | Each becomes a safe message that never shows the key | As expected | Pass |
| TC-207 | Daily limits | NFR-09 | Use AI more than the limit per user, and more than the site limit | Refused with a clear message; yesterday's use does not count | As expected | Pass |
| TC-208 | Usage log | NFR-05 | Use the AI and open the admin site | One line per request; the text is not stored | As expected | Pass |
| TC-209 | Draft a description | FR-52 | Seller enters a name and facts, clicks the AI button | Draft appears in the description box; seller edits and saves | As expected | Pass |
| TC-210 | Draft safety | NFR-04 | AI answer containing HTML and markdown | Tags and marks removed, length limited | As expected | Pass |
| TC-211 | No personal data sent | NFR-06 | Draft a description and inspect the prompt | Only the product name, category, and notes are in the prompt | As expected | Pass |
| TC-212 | AI endpoint access | NFR-02 | Call the draft address as a customer, visitor, or with GET | Access Denied, login page, or 405 | As expected | Pass |
| TC-213 | Discover without AI | FR-53 | Type a need in Discover with AI off | Products matched by keywords, from several shops, with matched words shown | As expected | Pass |
| TC-214 | Discover with AI | FR-53 | Logged-in customer uses Discover with AI on | AI words found and labelled; more products found | As expected | Pass |
| TC-215 | Discover safety | NFR-04 | Manipulating AI answer, script in the request, very long request | Only plain words accepted, drafts never shown, text escaped and shortened | As expected | Pass |
| TC-216 | Visitors and Discover | FR-53 | Use Discover logged out with AI on | Keyword matches only; AI not called | As expected | Pass |

| TC-217 | Full journey with AI off | FR-54 | Add a product by hand, find it in Discover, open its page | Everything works; no AI text appears | As expected | Pass |
| TC-218 | Full journey with AI failing | FR-54 | Break the AI, then draft a description and use Discover | Friendly messages; keyword results; forms still save | As expected | Pass |
| TC-219 | Full journey with AI working | FR-52, FR-53 | Draft, edit, and save a description; customer finds the product with AI words | Draft is saved only when the seller saves; AI words labelled | As expected | Pass |
| TC-220 | Key never leaks | NFR-05 | Force a network failure with a key set | The key appears in no page or message | As expected | Pass |
| TC-221 | AI cannot change data | NFR-04 | Return a manipulating AI answer | Prices, stock, and unpublished products unchanged | As expected | Pass |

## Enhancement Phase 1: Seller Dashboard

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-222 | Seller login redirect | FR-58 | Log in as a seller | Seller Dashboard opens | As expected | Pass |
| TC-223 | Customer login unchanged | FR-58 | Log in as a customer | Homepage opens | As expected | Pass |
| TC-224 | Safe return address | NFR-03 | Log in with ?next=/checkout/ and with an external address | Own address followed, external address ignored | As expected | Pass |
| TC-225 | Dashboard numbers | FR-49 | Open the dashboard with orders of several statuses | Revenue counts accepted orders only; counts and lists are correct | As expected | Pass |
| TC-226 | Dashboard isolation | NFR-06 | Open the dashboard of seller 1 while seller 2 has orders | Only seller 1's data appears | As expected | Pass |
| TC-227 | Separate layouts | FR-58 | Open seller pages and customer pages | Sellers see the sidebar layout, customers the normal layout | As expected | Pass |
| TC-228 | Account settings | FR-59 | Change name, email, phone, and password | Saved; username and role cannot be changed | As expected | Pass |

## Enhancement Phase 3: Business Switcher and Overview

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-237 | Switcher lists own businesses | FR-63 | Open the dropdown as a seller with two businesses | Only the seller's businesses; the current one is marked | As expected | Pass |
| TC-238 | Switch keeps the page | FR-63 | Switch business on the product list, orders, and reports pages | Same page, other business's data | As expected | Pass |
| TC-239 | Switch from a detail page | FR-63 | Switch business on a form or order page | Goes to the dashboard | As expected | Pass |
| TC-240 | Reports follow the business | FR-62 | Download the sales CSV and open the inventory report for two businesses | Each shows only its own data | As expected | Pass |
| TC-241 | Overview totals | FR-64 | Open All businesses with orders in two businesses | Revenue, orders, products, and customers are combined; other sellers excluded | As expected | Pass |
| TC-242 | Overview details | FR-64 | Check recent orders, best sellers, and low stock | Combined across the seller's businesses only | As expected | Pass |
| TC-243 | Open an order from the overview | FR-64 | Click an order of another business | Switches to that business and opens the order | As expected | Pass |
| TC-244 | Overview is read-only and private | NFR-06 | Customer and visitor open the overview | 403 and login redirect | As expected | Pass |

## Enhancement Phase 4A: Modern Seller Interface

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-245 | Static files | NFR-17 | Open a seller page | Stylesheets and scripts load | As expected | Pass |
| TC-246 | Chart data | FR-65 | Open the dashboard with orders | Sales and status charts match the real numbers | As expected | Pass |
| TC-247 | Chart range | FR-65 | Click 7, 14, and 30 days | Chart updates without a reload | As expected | Pass |
| TC-248 | Overview charts | FR-65 | Open All businesses | Combined sales and revenue by business; only own businesses | As expected | Pass |
| TC-249 | Chart data safety | NFR-04 | Name a business with script text | Page is not broken; text shown safely | As expected | Pass |
| TC-250 | Chart library fails | NFR-09 | Block the chart script | Friendly message; all numbers still shown | As expected | Pass |
| TC-251 | Reduced motion | NFR-14 | Enable reduced motion and reload | No animations; counters show final numbers | As expected | Pass |
| TC-252 | Responsive seller layout | NFR-14 | Open seller pages on a phone-sized window | One column; sidebar opens from the menu button | As expected | Pass |
| TC-253 | Customer pages unchanged | NFR-15 | Open customer pages | No seller styles applied | As expected | Pass |

## Enhancement Phase 4B: Modern Customer Interface

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-254 | Customer layout assets | FR-66 | Open the home page | Customer stylesheet and scripts load; seller assets do not | As expected | Pass |
| TC-255 | Navigation by role | FR-66 | Open the home page as visitor, customer, and seller | Each sees only the links that belong to the role | As expected | Pass |
| TC-256 | Home page content | FR-66 | Open the home page | Hero search, latest products, shops, and friendly empty messages | As expected | Pass |
| TC-257 | Product card states | FR-66 | Open a product with no stock and no picture | Out of stock badge and a No image placeholder | As expected | Pass |
| TC-258 | Page text is escaped | NFR-04 | Name a shop with script text | Shown as text; nothing runs | As expected | Pass |
| TC-259 | Existing customer flow | FR-66 | Browse, search, add to cart, check out | All earlier features work as before | As expected | Pass |
| TC-260 | Responsive customer layout | NFR-14 | Open pages on a phone-sized window | Collapsing menu, full-width search, two cards per row | As expected | Pass |
| TC-261 | Reduced motion and no scripts | NFR-14 | Enable reduced motion or block scripts | No animation; no content hidden | As expected | Pass |

## Enhancement Phase 5: Complete Testing

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-262 | Access matrix, seller area | NFR-02 | Open every seller address as a visitor and as a customer | Visitors go to login; customers get 403 | As expected | Pass |
| TC-263 | Access matrix, customer area | NFR-02 | Open every customer address as a visitor and as a seller | Visitors go to login; sellers get 403 | As expected | Pass |
| TC-264 | No data leaks | FR-62 | Two sellers with two businesses each; open every seller page and the CSV | Never any data of the other seller | As expected | Pass |
| TC-265 | CSRF protection | NFR-04 | Send state-changing seller requests without a token | Refused with 403; data unchanged | As expected | Pass |
| TC-266 | Page speed does not degrade | NFR-05 | Add 6 businesses with orders; count queries on the dashboard, overview, and list | At most 2 more queries | As expected | Pass |
| TC-267 | Two businesses, one checkout | FR-60, FR-62 | Customer buys from two businesses of one seller | Two orders; each only in its own business; overview adds both | As expected | Pass |
| TC-268 | Full regression | All | Run all automated tests | All pass | As expected | Pass |
| TC-269 | Manual browser checklist | All | Run the 18-step checklist as visitor, customer, seller, and second seller | All steps pass | As expected | Pass |

## Admin Panel Phase 1: Foundation

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-270 | Who may enter | FR-67 | Open /panel/ as visitor, customer, seller, staff-only user, administrator, superuser | Login redirect, 403, 403, 403, then both administrators see the dashboard | As expected | Pass |
| TC-271 | Every panel address is guarded | FR-67 | The test walks every address under /panel/ | Same result for all | As expected | Pass |
| TC-272 | Dashboard numbers | FR-67 | Create users, shops, products, and orders of different statuses and ages | Counts and the 30-day order value are correct | As expected | Pass |
| TC-273 | Audit log is permanent | FR-68 | Try to change or delete an entry (code and Django admin) | Refused | As expected | Pass |
| TC-274 | Admin sign-ins are recorded | FR-68 | Sign in as an administrator, a seller, and with a wrong password | Only the administrator's sign-in is logged | As expected | Pass |
| TC-275 | Audit log filters | FR-68 | Filter by action, administrator, and dates; open page 2 | Correct results; filters kept across pages; bad dates ignored | As expected | Pass |
| TC-276 | Login redirect | FR-67 | Log in as administrator, seller, and customer | Panel, seller dashboard, homepage; safe next address still wins | As expected | Pass |

## Admin Panel Phase 2: Product Moderation

| ID | Scenario | Related Req. | Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-277 | All products listed | FR-69 | Open Products as administrator | Every product of every shop | As expected | Pass |
| TC-278 | Search and filters | FR-69 | Search, filter by shop, category, status, and price; sort; open page 2 | Correct results; filters kept; bad input ignored | As expected | Pass |
| TC-279 | Disable with a reason | FR-70 | Disable a product, choose a reason | Hidden; audit entry with reason | As expected | Pass |
| TC-280 | Reason rules | FR-70 | Save without a reason, or "Other" without a note | Refused; nothing changes | As expected | Pass |
| TC-281 | Remove and restore | FR-70 | Remove a product, then restore it | Hidden for good until restored; audit entries | As expected | Pass |
| TC-282 | Hidden everywhere | FR-71 | Search, list, open the page of a disabled product | Not found; other products unaffected | As expected | Pass |
| TC-283 | Seller cannot publish again | FR-71 | Seller ticks Published and saves | Product stays hidden | As expected | Pass |
| TC-284 | Enable restores the old state | FR-70 | Enable a disabled product (published and draft) | Published stays published; draft stays draft | As expected | Pass |
| TC-285 | Seller sees why | FR-72 | Seller opens the dashboard alert and the notices page | Own switched-off products with reasons; no other seller's | As expected | Pass |
| TC-286 | Only administrators moderate | FR-70 | Visitor, customer, and seller call every moderation address | Login redirect or 403; nothing changes | As expected | Pass |

## Admin Panel Phases 3 to 5: Complaints, Suspensions, Commission

The automated tests are in `panel/test_suspensions.py` and `commission/tests.py`.

| ID | Scenario | Related Req. | Expected Result |
|---|---|---|---|
| TC-287 | Who may report a shop | FR-73 | Only customers who ordered from it |
| TC-288 | Complaint queue | FR-73 | Resolving needs a note |
| TC-289 | Warning | FR-74 | Shown until the owner acknowledges it |
| TC-290 | Suspended shop | FR-75 | Hidden everywhere; existing orders can be finished |
| TC-291 | Evidence | FR-70 | A removed product cannot be deleted or edited by the seller |
| TC-292 | Repeat generation | FR-77 | No duplicates, no recalculation |
| TC-293 | Rounding and month boundary | FR-77 | Half up per order; Asia/Dhaka months |
| TC-294 | Refund after month end | FR-77 | Deducted from the next statement; surplus carried |
| TC-295 | Payments | FR-78 | Partial and full; never above the balance |
| TC-296 | Access and data leaks | FR-78 | Sellers see only their own statements |