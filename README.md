# Twiggy Genie

AI-assisted food ordering with a commerce API, authenticated Streamable HTTP MCP tools, and a conversational web app.

## Official-intent evaluation at a glance

| Metric | [Live Groq + fallback](live-eval-results-v3.json) | [Local fallback only](eval-results-v4.json) |
|---|---:|---:|
| Success | 37/40 (92.5%) | 37/40 (92.5%) |
| Observed constraint violations | 0 | 0 |
| Mean tool calls per intent | 2.05 | 1.825 |
| Mean latency | 1,824.7 ms | 505.7 ms |
| Estimated model cost, all 40 intents | USD 0.00229592 | USD 0 |
| Estimated model cost per intent | USD 0.00005740 | USD 0 |

The live estimate uses 7,720 input and 2,732 output tokens at the published uncached GPT-OSS 20B rates of USD 0.17 and USD 0.36 per million tokens, respectively. Calculation: (7,720 ? 0.17 + 2,732 ? 0.36) / 1,000,000. This is a list-price estimate from logged usage. Actual billing can differ with free-tier usage or cache discounts. For future runs, set the evaluator's `INPUT_USD_PER_MILLION` and `OUTPUT_USD_PER_MILLION` variables for the deployed model. [Groq GPT-OSS 20B pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b)

The strict evaluator counted these three unfulfilled requests as misses. The app refused or asked for an alternative while retaining the constraints.

| Intent | Catalogue gap |
|---|---|
| 6 | Spice House 7 is absent from the supplied restaurant catalogue. |
| 20 | Mumbai has no eligible tree-nut-safe vegetarian dessert at or below ?150. |
| 34 | Hyderabad has no eligible tree-nut-safe vegetarian dessert at or below ?150. |

The competition brief names eight required MCP tools and does not specify an exact maximum. All eight keep their original names. `update_cart_item`, `clear_cart`, and `replace_cart` are additional cart-editing tools.

Signup allows 12 requests per minute per client IP and login allows 20. Evaluation token issuance allows 120, and JSON and streaming chat share a limit of 120. Excess requests receive HTTP 429 with `Retry-After`. Limits use the ASGI client address and reset on service restart. They are process-local for the single-instance deployment.

## Local setup

Python 3.12. Install dependencies in an isolated virtual environment.
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app:app --port 8769 --env-file .env
```
Copy .env.example to .env and provide a free Groq API key. The database defaults to SQLite. For production set DATABASE_URL to a PostgreSQL connection URL. The catalogue is loaded from the original JSON files in data, retaining IDs.

Open http://127.0.0.1:8769. Use Try demo to create a fresh account with chosen dietary settings, or register with email and password. No shared login credentials are needed.

## MCP

Endpoint https://twiggy-genie-vo26.onrender.com/mcp (Streamable HTTP). For local testing use http://127.0.0.1:8769/mcp.
```sh
curl -X POST http://127.0.0.1:8769/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Set Authorization: Bearer <returned token> in the MCP client. Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order, update_cart_item, clear_cart, replace_cart.

## Evaluation

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe evals.py --url http://127.0.0.1:8769
```
The six commerce tests passed locally. An independent MCP SDK client initialized, listed ten tools, retrieved the cart, placed an order and rejected invalid and replayed confirmation IDs. A real headless Edge browser completed demo login, streamed chat, cart preview, confirmation and order tracking both locally and against the public Render service.

The 40-intent fallback-only run on 21 December measured 37/40 successes (92.5%), zero observed constraint violations, 1.775 average tool calls and 746.675 ms average latency. Fallback model cost was $0 because no model API was used. See eval-results.json. A prior mixed Groq/fallback run achieved 30/40; provider rate limits and unavailable catalogue dishes affected that run. A separate live Render run completed all 40 official intents with 37/40 successful, zero observed constraint violations, 2.0 average tool calls and 1674.6 ms average latency. The summary above estimates model cost for the newer recorded live run. See live-eval-results.json for measured token usage and per-case results. These are our evaluation results, not the competition's hidden evaluation. Remaining failures included a named restaurant absent from the catalogue and unavailable desserts under the requested budget.

## Weather and physical microphone update

Weather-aware recommendations use [Open-Meteo](https://open-meteo.com/) current weather for the six supported city centres, with [MET Norway Locationforecast](https://api.met.no/weatherapi/locationforecast/2.0/documentation) as a free independent forecast fallback. The demonstration uses the free non-commercial API without a key, caches Open-Meteo results for ten minutes and MET Norway forecast series for at least three hours, and shares no user address or personal coordinates with the weather provider. Genie selects suitable real catalogue dishes for hot, cool, rainy or mild conditions, and explains the temperature, observation time and source. It keeps profile, allergy, budget, spice and delivery limits in force. Asking for recommendations leaves the cart unchanged. An explicit order prepares a preview, with the usual separate confirmation. If both weather providers are unavailable, Genie states that and recommends food based on Indian local time.

On 22 December, a real headed Edge browser with the physical microphone produced a native speech-recognition result containing the expected words spicy, vegetarian and food. The actual transcript automatically populated the message field without a recognition error. No audio recording was saved. The permitted microphone test is reproducible with physical_voice_smoke.py. Spoken-response event wiring was separately tested using simulated Hindi browser speech APIs.

The fourth local fallback evaluation completed 37/40 official intents, zero observed constraint violations, 1.825 average tool calls, 505.7 ms mean latency and zero model cost (eval-results-v4.json). The 59 automated tests pass, including 14 additional weather cases for temperature categories, rain, city-only API requests, caching, outages and dietary/budget checks. The weather_smoke.py integration test passed locally with Open-Meteo and on the public Render release with MET Norway. The public run reported Bengaluru at 25.7 C with a 22 December 17:30 IST model forecast, suggested safe food without editing the cart, then generated a safe preview and required an explicit confirmation.

## Latest reliability and usability update

The third fallback evaluation completed 37/40 official intents with zero observed constraint violations, 1.825 average tool calls, 453.45 ms average latency and zero model API cost. See eval-results-v3.json. The regression suite now passes 45 tests. It covers explicit spice restrictions, malformed profiles and UI confirmation-state isolation in addition to earlier dietary and checkout tests.

The agent handles greetings, cart inspection, order status and cancellation explicitly, even when the model is unavailable. Discovery requests can list matching dishes without modifying the cart. A per-user chat lock rejects overlapping turns. The commerce layer enforces spice preferences; the model receives Indian local time. The web interface provides quantity buttons, visible approval and decline controls, order cancellation, and responsive mobile layout. UI smoke tests verify checkout, cart edits and layout at 1440, 768 and 390 pixels.

The independent MCP test, multi-turn Hinglish/group integration test and both checkout/group browser tests pass locally and against the live release. The high-value checkout test confirmed that a first approval does not create an order and a second explicit approval completes it. The simulated Hindi voice test verifies recognition event wiring, explicit send and spoken reply; the physical microphone was subsequently verified in a real Edge browser. The third live evaluation completed 37/40 with zero observed violations, 2.05 average tool calls and 1,824.7 ms mean latency. See live-eval-results-v3.json for actual model usage; see the list-price estimate above. See COMPETITION_CHECKLIST.md for a mapping to the official scoring rubric.

## Previous competition readiness update

The 22 December local fallback evaluation is recorded in eval-results-v2.json: 37/40 successful, zero observed violations, 1.825 average tool calls, 563.025 ms average latency, and zero model API cost. Three strict scoring failures are preserved rather than counted as successes: Spice House 7 is absent from the catalogue, and neither Mumbai nor Hyderabad has a tree-nut-safe vegetarian dessert under Rs. 150. The agent asks for a permitted alternative.

The 37 automated tests pass, including all six actual injected restaurant records. Regression tests now cover atomic cart replacement, temporary dietary restrictions, explicit budget and ETA validation, stale confirmations, all four diets, invalid quantities, guest restrictions, invite expiry/revocation, and streaming tool-call assembly. Run integration_smoke.py against a running service for multi-turn and group checkout checks. Browser tests are browser_smoke.py and group_browser_smoke.py. The independent MCP client mcp_smoke.py passed 15 transport checks locally, including authentication, tool discovery, isolation, replay protection and cancellation.

The 22 December live evaluation used the new release and completed all 40 official requests: 37 successful, zero observed constraint violations, 2.05 average tool calls, 1,857.05 ms average latency. Actual model usage is recorded in live-eval-results-v2.json; the summary above uses the newer v3 run. All 15 independent live MCP checks, the multi-turn Hinglish/group HTTP integration test, and both live browser tests passed. The Git history scan found none of the known local credentials and no committed .env or .neon files.

### MCP output schemas

All eleven tools expose structured JSON schemas for their outputs, covering typed restaurant, dish, cart, checkout and order fields. Error responses retain the original error field.

### Group ordering

Choose Group order to create a two-hour invitation. A friend opens the link, signs in or uses the demo profile, and searches dishes allowed by both profiles. Contributions update the host's cart and invalidate any previous preview. Only the host's own bearer token can preview and place the order. Revoking the invitation immediately prevents further contributions.

### Additional features

Genie remembers repeated and recent orders, can repeat a usual order subject to current safety rules, supports common Hinglish quantities and preferences even when the LLM is unavailable, and selects time-of-day suggestions in Asia/Kolkata. Browser voice input/output supports English (India) and Hindi when the browser supports the speech APIs. Weather recommendations use live city-level conditions from Open-Meteo.

## Feature status

- Implemented: profile and signup/login, catalogue, filters and ETA, cart, preview, confirmation, order status and cancellation, MCP, chat interface and agent tool calls.
- Implemented with limitations: voice uses browser speech APIs, tool activity is streamed by SSE, model text deltas and tool activity are streamed when the provider is available; deterministic fallback returns an immediate complete response. Order events are streamed with polling as backup, and Hinglish also works with the fallback.
- Verified public deployment and independent MCP client against the live URL. Sustained availability and future model quota remain dependent on free hosting limits. Group ordering and time-of-day recommendations are implemented. Weather recommendations are implemented.

## Neon setup

The project is linked to the existing Neon production branch. Neon CLI installed the Codex plugin, including its skills and OAuth MCP configuration, and generated neon.ts and its package lock. The private .env and .neon are ignored by Git. The Render API key was preserved. No additional Neon services or paid plans were provisioned.

## AI usage

Codex assisted with initial architecture, code, tests, dependency troubleshooting, group ordering, streaming, checkout usability, input validation, safety regression tests and documentation on 21?22 December. The user must review, test and understand the code before making the competition submission declaration.

## Deployment

Deploy on a free Python web service with build command pip install -r requirements.txt and start command uvicorn app:app --host 0.0.0.0 --port $PORT. Configure free PostgreSQL, GROQ_API_KEY, and INTERNAL_URL with the service's localhost address and actual port. Free hosting sleep and AI quotas can affect reliability. The public GitHub repository is https://github.com/gaurav-chhajer/twiggy-genie. A Render blueprint is included. Live application: https://twiggy-genie-vo26.onrender.com. Public HTTPS, Neon-backed token creation, tool discovery, safe search, confirmation, checkout and replay rejection were verified on 21 December. Render's free service spins down after inactivity; requests may take a minute to wake it.


