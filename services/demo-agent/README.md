# Demo agent — Desk Clerk

Phase 2 implements this fixture. This design run does not.

Desk Clerk exposes three stub tools: `lookup_order`, `send_email`, and `issue_refund`. The stubs record the call and return synthetic data. They do not send mail or move money. Scripted failure modes cover unauthorized tool use and goal substitution. **[SECURITY]**

It attaches only to the internal `demo` and `probe` networks.
