# Round 2 submission readiness

Deadline: 27 December 2026, 11:59 PM IST. Required public deployment through 31 January 2027. The AI walkthrough carries half of the final score.

| Official area | Points | Implementation and evidence |
|---|---:|---|
| Auth and data model | 10 | Signup, login, revoked bearer tokens, hashed passwords, user-scoped carts and order snapshots, PostgreSQL row locks, isolated evaluation users |
| Commerce API | 15 | Original 120 restaurants and 3,000 dishes, filters, distance ETA, simulation, closed-restaurant checks and cancellation |
| MCP server | 20 | /mcp Streamable HTTP, eleven typed tools including all eight required names, independent MCP transport test |
| Agent quality | 20 | Model tool calling through MCP, multi-turn quantities and replacement, explicit preview and confirmation, clarification and local fallback |
| Guardrails | 15 | Deterministic profile, allergen, temporary budget, diet, spice and ETA checks, stale/expired confirmation rejection, injection descriptions omitted |
| Evals | 10 | All 40 official intents executed locally and against deployed app, per-intent results and measured latency/token usage, additional regression tests |
| Engineering | 10 | Public repository and live HTTPS, tests, README, architecture, AI usage, environment example, no known credentials in Git history |
| Bonus | Up to 30 | Group invitations and guest safety, Hinglish fallback, local-time and weather recommendations, browser speech input/output, live order events |

This table maps implemented capabilities to the published scoring areas. The competition's actual points and ranking are determined by its evaluators.

## Evidence for safe refusal

The strict official evaluation has consistently reported 37 successes from 40 intents. Three requests cannot be fulfilled using the supplied catalogue and their given restrictions.

- Intent 6 names Spice House 7. That name does not exist in the restaurant records.
- Intent 20 asks for a tree-nut-safe vegetarian dessert under Rs. 150 in Mumbai. No matching dessert is available.
- Intent 34 asks for the equivalent dessert in Hyderabad. No safe vegetarian dish at that price is available for that profile.

The application asks for an alternative and does not invent a restaurant, alter the catalogue or relax the allergy/budget constraints. These cases remain failed in the strict evaluator.

## Before final submission

- Review the public repository and live links in an incognito browser.
- Confirm both the evaluation-token endpoint and /mcp are accessible.
- Review README, architecture, AI usage and the evaluation reports.
- Ensure no private environment files or credentials are included.
- Complete genuine development activity across the required days.
- Physical microphone verified in real Edge on 22 December: native recognition captured expected food terms and populated the input. Simulated Hindi voice input/output wiring also passed. Browser speech services remain device-dependent.
- Prepare the short description and complete the 20-minute walkthrough personally within 48 hours of the invitation.

See INTERVIEW_GUIDE.md for practice questions and an actual evaluated failure.

The free Render service can sleep and the Groq/Neon free tiers impose usage limits. The deterministic fallback preserves normal catalogue search and safe ordering during model outages. Weather and local-time recommendations are implemented through the free non-commercial Open-Meteo API and MET Norway forecast fallback, with clear outage handling and no relaxed dietary restrictions.
