# Report Design: MarketFlow

## Purpose

Reports give business owners a simple view of their business. Every number is calculated on the server from the shop's own orders.

## What Counts as a Sale

| Order status | Counted as a sale |
|---|---|
| Confirmed, Processing, Shipped, Completed | Yes |
| Pending | No (the seller has not accepted it) |
| Rejected, Cancelled | No (counted as lost orders) |

## Sales Report

| Column | Meaning |
|---|---|
| Placed | All orders created in the period |
| Accepted, Completed, Rejected or cancelled | Counts by the rule above |
| Units | Total quantity of items in accepted orders |
| Sales | Sum of the totals of accepted orders, including delivery charges |
| Paid | Sales whose payment is marked Paid |
| Not yet paid | Sales minus Paid |

Days and months use the Bangladesh time zone. The daily report accepts any period up to 366 days (default: last 30 days); the monthly report shows the last 12 months. Both can be downloaded as a CSV file. Empty days and months are listed with zeros, and the total row is the sum of the rows.

## Product Report

Best-selling products by units sold in the last 7, 30, 90, or 365 days (accepted orders only; renamed products appear once; deleted products are listed by the name saved in the order). The low-stock list shows every product at or below its alert level with the units sold in the same period, to help decide how much to restock.

## Customer List

Every customer who ordered from the shop, with their number of orders, the number of accepted orders, the amount spent (accepted orders only), the date of the last order, and a link to their orders. The name and phone number come from the customer's most recent order. A seller sees only customers of their own shop.