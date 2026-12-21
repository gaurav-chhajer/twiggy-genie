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

Endpoint http://127.0.0.1:8769/mcp (Streamable HTTP). For external use replace the host with the deployed HTTPS URL.
```sh
curl -X POST http://127.0.0.1:8769/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Set Authorization: Bearer <returned token> in the MCP client. Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order, update_cart_item, clear_cart.

## Evaluation

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe evals.py --url http://127.0.0.1:8769
```
The six commerce tests passed locally. An independent MCP SDK client successfully initialized, listed ten tools, and called view_cart. The eval script records actual results in eval-results.json. Full agent evaluation remains subject to provider availability and quotas.

## Feature status

- Implemented: profile and signup/login, catalogue, filters and ETA, cart, preview, confirmation, order status and cancellation, MCP, chat interface and agent tool calls.
- Partial: voice uses browser speech APIs, tool trace renders when each response completes, order display polls. A server event endpoint is provided.
- Pending verification: full agent evaluation, public deployment, browser testing, external client against public URL. Group orders and weather recommendations are absent.

## AI usage

Codex assisted with initial architecture, code, tests, troubleshooting dependency versions and documentation on 21 December. The user must review, test and understand the code before making the competition submission declaration.

## Deployment

Deploy on a free Python web service with build command pip install -r requirements.txt and start command uvicorn app:app --host 0.0.0.0 --port $PORT. Configure free PostgreSQL, GROQ_API_KEY, and INTERNAL_URL with the service's localhost address and actual port. Free hosting sleep and AI quotas can affect reliability. No public deployment has yet been verified.

