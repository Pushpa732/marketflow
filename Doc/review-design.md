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

## Screens

| Screen | Who | What it does |
|---|---|---|
| My reviews | Customer | Lists items waiting for a review and the customer's own reviews |
| Write or edit a review | Customer | Rating from 1 to 5 and an optional comment; posting again edits the same review |
| Your reviews box on a completed order | Customer | Shows a Write a review button, or the stars and an Edit button |
| Rating block on shop and product pages | Everyone | Average, number of reviews, star distribution, and the latest five reviews |

A customer cannot edit a review that an administrator has hidden. Reviewer names are masked on public pages, and every review is labelled as coming from a verified buyer. Comments are escaped, so scripts typed into a review are shown as text and never run.