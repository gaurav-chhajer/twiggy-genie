# Twiggy Genie walkthrough preparation

## Project summary

Twiggy Genie is a simulated food delivery platform with a FastAPI commerce service, authenticated Streamable HTTP MCP tools, an AI agent using Groq tool calls, and a PostgreSQL-backed web app hosted on Render. The official catalogue is loaded with its original IDs. User-specific carts and order snapshots are persisted in PostgreSQL. The local fallback provides catalogue-driven ordering when the model is unavailable.

## Demonstrate in five minutes

1. Create a demo account with vegetarian diet, peanut allergy and a budget of Rs. 300.
2. Ask "Order something spicy under 300 that arrives in 30 minutes, no peanuts."
3. Show the real tool calls and matching dish, ETA, cart and preview.
4. Ask "make it two" and explain how constraints are revalidated.
5. Confirm only once happy with the preview. Show that the order lifecycle changes in the chat.
6. Open the MCP Inspector or SDK example with a freshly issued evaluation token and demonstrate tool listing, search, preview and placement.
7. Create a group invitation, add an item from a distinct guest profile, and show that the host's preview becomes invalid.

## Questions to understand and answer in your own words

### Why is confirmation enforced in code?

A model may call an action at the wrong time. The commerce service generates a random, expiring confirmation identifier tied to the authenticated user's cart version and total. The transaction checks it and validates the cart again before inserting the order. Cart edits and changed temporary constraints invalidate previews. The web agent withholds the placement tool from the model and requires an explicit affirmative user turn. Orders above Rs. 2,000 or above the user's default budget require an additional affirmation. External MCP clients must supply the confirmation ID and explicit acknowledgement flags.

### How does the agent decide to ask versus act?

Specific food requests with enough constraints can be searched and prepared without commitment. Missing context such as "make it two" with an empty cart requires one clarifying question. The user sees a preview before placing an order. Ambiguous replacements are clarified. A provider outage triggers a local constraint-based interpreter that still uses the same MCP tools.

### Explain an actual evaluation failure and fix

The browser integration test initially found that a second message could be sent before the first streaming request finished. The send button now stays disabled until the response completes. A separate test found that Hinglish "300 ke andar" could be interpreted as quantity when it followed an ordering verb. The fallback distinguishes a budget phrase from a quantity, and an HTTP integration test verifies the full Hinglish flow. Explain the specific bug, observed symptom, changed code and test that reproduced it.

The current official dataset has three unavailable requests under the strict evaluation criteria. Spice House 7 is absent. The two dessert requests have no matching safe dessert under Rs. 150 in the respective cities. The system refuses to silently substitute a dish outside the request. These failures remain in the reports.

### How do the shared carts work?

An invite link contains a high-entropy random code whose hash is persisted with an owner and expiration. Guests authenticate separately. The server checks the guest and owner profiles before modifying the host cart in a transaction. Only an authenticated host can place the order with an active confirmation. The invitation is revocable and guest access does not expose the owner's credentials.

### Where do guardrails live?

The commerce service validates dietary rules, allergies, city, restaurant availability, explicit request budget and ETA independently of the model. Search and menu output omit untrusted restaurant descriptions. The user's authenticated profile takes precedence over model suggestions. An atomic cart replacement preserves the previous cart when the proposed replacement fails validation.

### What are the trade-offs?

- The catalogue is immutable JSON data rather than a normalized catalogue database. Keeping IDs and prices from the source file makes evaluation reproducible.
- The per-user aggregate is JSON in PostgreSQL with row-level transactional locking. This simplifies the project and confirmation consistency, but a larger service would normalize accounts, cart items, orders and events.
- ETA is based on geographic distance and a documented fixed travel speed, with city-center coordinates for evaluation profiles.
- Render and the Groq model depend on free-tier availability; local fallback avoids disabling order search when model quota is exhausted.
- Group carts use owner compatibility plus guest compatibility, which is conservative for guests with different diets.

## Before submission

Review the implementation yourself and practise the live demonstration. Verify the public repository, live URL, README and ARCHITECTURE.md, test reports, environment example and AI usage record. Make genuine improvements and commits over the required development days. Keep the application available until 31 January. Submit before 27 December 2026, 11:59 PM IST. Complete the mandatory walkthrough within 48 hours of receiving the link.

No sample answer above should be presented as your own experience unless you understand and can explain the implementation.

