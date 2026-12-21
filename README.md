# Twiggy Genie

AI-assisted food ordering with a commerce API, authenticated Streamable HTTP MCP tools, and a conversational web app.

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
Set Authorization: Bearer <returned token> in the MCP client. Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order, update_cart_item, clear_cart.

## Evaluation

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe evals.py --url http://127.0.0.1:8769
```
The six commerce tests passed locally. An independent MCP SDK client initialized, listed ten tools, retrieved the cart, placed an order and rejected invalid and replayed confirmation IDs. A real headless Edge browser completed demo login, streamed chat, cart preview, confirmation and order tracking both locally and against the public Render service.

The 40-intent fallback-only run on 21 December measured 37/40 successes (92.5%), zero observed constraint violations, 1.775 average tool calls and 746.675 ms average latency. Fallback model cost was $0 because no model API was used. See eval-results.json. A prior mixed Groq/fallback run achieved 30/40; provider rate limits and unavailable catalogue dishes affected that run. A separate live Render run completed all 40 official intents with 37/40 successful, zero observed constraint violations, 2.0 average tool calls and 1674.6 ms average latency. Provider billing cost is unverified for this mixed model/fallback run. See live-eval-results.json for measured token usage and per-case results. These are our evaluation results, not the competition's hidden evaluation. Remaining failures included a named restaurant absent from the catalogue and unavailable desserts under the requested budget.

## Feature status

- Implemented: profile and signup/login, catalogue, filters and ETA, cart, preview, confirmation, order status and cancellation, MCP, chat interface and agent tool calls.
- Implemented with limitations: voice uses browser speech APIs, tool activity is streamed by SSE, final assistant text arrives after tool execution, order events are streamed with polling as backup, Hinglish is supported by the LLM when available.
- Verified public deployment and independent MCP client against the live URL. Sustained availability and future model quota remain dependent on free hosting limits. Group orders and weather recommendations are absent.

## Neon setup

The project is linked to the existing Neon production branch. Neon CLI installed the Codex plugin, including its skills and OAuth MCP configuration, and generated neon.ts and its package lock. The private .env and .neon are ignored by Git. The Render API key was preserved. No additional Neon services or paid plans were provisioned.

## AI usage

Codex assisted with initial architecture, code, tests, troubleshooting dependency versions and documentation on 21 December. The user must review, test and understand the code before making the competition submission declaration.

## Deployment

Deploy on a free Python web service with build command pip install -r requirements.txt and start command uvicorn app:app --host 0.0.0.0 --port $PORT. Configure free PostgreSQL, GROQ_API_KEY, and INTERNAL_URL with the service's localhost address and actual port. Free hosting sleep and AI quotas can affect reliability. The public GitHub repository is https://github.com/gaurav-chhajer/twiggy-genie. A Render blueprint is included. Live application: https://twiggy-genie-vo26.onrender.com. Public HTTPS, Neon-backed token creation, tool discovery, safe search, confirmation, checkout and replay rejection were verified on 21 December. Render's free service spins down after inactivity; requests may take a minute to wake it.


