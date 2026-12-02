# Review Design: MarketFlow

## Purpose

Reviews let customers rate what they bought. They are trustworthy because only a customer who received an item can review it.

## Rules

| Rule | Reason |
|---|---|
| A review belongs to one purchased item (order item) | It proves the purchase |
| Only the customer who placed the order can review its items | No reviews of other people's purchases |
| The order must be Completed | The goods were delivered |
| One review per purchased item | Enforced by the database |
| Rating from 1 to 5, comment up to 1,000 characters (optional) | Checked in the code and by the database |
| The shop, the product, and the customer are copied from the order, not from the form | A review cannot be attached to another shop |
| An administrator can hide a review | Hidden reviews are not shown and not counted |
| Deleting a product keeps its reviews | The review stays linked to the shop and shows the product name from the order |

## Ratings

The rating of a shop or a product is the average of its visible reviews, shown with one decimal, together with the number of reviews. A star distribution (how many reviews have 5, 4, 3, 2, and 1 stars) is available for display.

## Planned screens (next step)

A list of items waiting for a review, a review form for completed orders, and ratings and reviews on shop and product pages.