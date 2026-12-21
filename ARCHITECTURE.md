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

Diet, allergens, city and open status are validated in commerce logic. Restaurant descriptions are deliberately omitted from tool outputs. Chat-specific constraints are interpreted by the agent; additional deterministic coverage is needed for temporary constraints.

ETA uses great-circle distance with assumed travel speed 20 km/h. Evaluation profiles default to city-centre coordinates. The simulated status changes every 25 seconds based on persisted creation timestamps. Cancellation is allowed in PLACED or ACCEPTED.

Trade-offs: a single deployment simplifies the evaluation endpoint and MCP integration. In-memory immutable catalogue avoids unnecessary remote reads. SQLite supports local zero-cost testing and PostgreSQL supports persistent deployment. The compact aggregate limits high-concurrency scaling within one account.

