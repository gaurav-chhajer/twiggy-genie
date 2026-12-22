# Architecture

```mermaid
flowchart TD
  W[Web chat] --> A[FastAPI Genie agent]
  A --> L[Groq tool calling]
  A --> M[Official MCP client]
  E[External MCP client] --> S[Authenticated MCP endpoint]
  M --> S
  W --> R[REST API]
  S --> C[Commerce service]
  R --> C
  C --> D[(SQLite or PostgreSQL)]
  C --> F[Official catalogue JSON]
```

The catalogue is immutable application data. User records contain a unique email, scrypt password hash, SHA-256 bearer token hash, JSON profile and JSON commerce state. User state includes cart quantities, version, pending confirmation, order snapshots and chat history. This compact aggregate simplifies transactional writes but a production system should normalize the order and cart tables as volume grows.

Each operation resolves the user from the bearer token. PostgreSQL uses row locking and SQLite uses BEGIN IMMEDIATE to serialize modifications. Preview creates an expiring random confirmation bound to the cart version. Placement requires revalidation and consumes the preview in the same transaction. Genie waits for a separate user message before exposing the placement operation. High-value and above-budget purchases ask for another approval. The external MCP client supplies explicit budget and high-value acknowledgement flags.

Diet, allergens, city and open status are validated in commerce logic. Restaurant descriptions are deliberately omitted from tool outputs. Explicit chat constraints are interpreted before the agent runs and independently enforced by the commerce service.

ETA uses great-circle distance with assumed travel speed 20 km/h. Evaluation profiles default to city-centre coordinates. The simulated status changes every 25 seconds based on persisted creation timestamps. Cancellation is allowed in PLACED or ACCEPTED.

Trade-offs: a single deployment simplifies the evaluation endpoint and MCP integration. In-memory immutable catalogue avoids unnecessary remote reads. SQLite supports local zero-cost testing and PostgreSQL supports persistent deployment. The compact aggregate limits high-concurrency scaling within one account.


## Group cart and conversation hardening

The group_invites table holds only an invitation hash, owner ID and timestamp. A guest needs both a valid invitation and their own bearer token. The owner row is locked transactionally before addition. Both profiles and the owner's temporary cart constraints are validated. A contribution invalidates the owner's confirmation. Guests never receive the owner's token or order history.

Temporary constraints are extracted before tool calls and checked again during search, menu, cart and placement. A changed constraint invalidates the current confirmation. Atomic replace_cart rolls back incompatible replacements. New conversation resets temporary constraints and pending previews while preserving cart items. Successful checkout clears temporary request constraints.

Model streaming reconstructs fragmented tool-call arguments before executing the MCP tool. The web client displays generated text deltas, resets incomplete text when a tool is called, and replaces it with the final response. The local fallback uses deterministic catalogue search and actual MCP operations when the provider is unavailable.

## Explicit intents and approval UI

The agent serializes concurrent chat turns per authenticated token in the single service process. Greeting, cart inspection, order tracking and cancellation have explicit handling. The model cannot call cancellation or placement tools. The UI reads only preview total, expiry and approval stage from the authenticated cart endpoint, without exposing the confirmation identifier. Quantity edits invalidate the preview. The commerce service enforces explicit spice bounds in search and cart validation. Order SSE sends snapshots on status changes and heartbeats otherwise.

## Weather-based discovery

A weather-specific intent calls the free Open-Meteo current-conditions API using only the selected city centre. A ten-minute memory cache limits Open-Meteo traffic. On provider failure, MET Norway's compact global forecast is cached for at least three hours and the nearest forecast point is selected. Both sources are named explicitly in replies. The response is validated and classified as rainy, hot, cool or mild. A small ordered list of meal categories guides MCP search; dietary, budget, spice and ETA constraints remain enforced by the commerce service. Suggestions are read-only unless the user explicitly orders. Weather outages switch to local-time suggestions with a clear notice. No personal address or precise location is transmitted to the provider. Weather data attribution: https://open-meteo.com/.
