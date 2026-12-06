# AI Design: MarketFlow

## Principle

AI is an optional helper. Every core function works when the AI is off, slow, over its limit, or wrong.

## Features

| Feature | Who | What the AI does | What the system does itself |
|---|---|---|---|
| Product description drafting | Seller | Writes a draft from the product name, category, and the seller's own notes | Cleans the draft, shows it in the description box, and the seller edits and saves it |
| Discover by interest | Customer | Suggests related English search words for the customer's request (logged-in customers only) | Extracts the customer's own keywords, searches published products, scores them, shows at most three products per shop, and explains each match |

## Safety

| Risk | Protection |
|---|---|
| AI unavailable, slow, or over its limit | One safe error type; pages fall back to normal behaviour |
| Cost and free-tier limits | Daily limit per user and per day for the whole site; every request is counted before it is sent |
| Personal data | Only the product details or the search sentence are sent; usernames, emails, orders, and addresses are never sent |
| Wrong or harmful AI text | Output is cleaned and length-limited, escaped on the page, and the seller must review a draft before saving |
| Prompt injection | The AI never reads or writes the database; for discovery we accept only a short list of plain words and search our own published products |
| Secret key | Kept in the .env file; never shown in pages, logs, or error messages |
| Privacy of requests | The text of requests and answers is not stored; the usage log keeps only the user, the feature, the time, and the result |

## Providers

| Provider | Notes |
|---|---|
| None (default) | AI features are hidden |
| Ollama | A model running on the developer's own computer; free; cannot run on free web hosting |
| Google Gemini API | Free tier available from Google AI Studio; free limits and model names change without notice; free-tier content may be used by the provider, so no personal data is sent |

The provider, model, key, time limit, and daily limits are set in the .env file.

## Limitations

- Discovery matches English words; Bangla requests need the AI to translate them.
- AI answers can be wrong; drafts always need human review.
- Free API limits can stop the AI at any time; the site continues without it.