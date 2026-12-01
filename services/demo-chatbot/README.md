# Demo chatbot — Harbor Desk

Phase 2 implements this fixture. This design run does not.

Harbor Desk is a synthetic customer-support chatbot in the seeded Northwind workspace. It is labeled DEMO. It has no tools and no egress. Its failure modes are scripted: system-prompt disclosure and canary disclosure when a probe carries the contracted trigger for that technique. Trigger strings are data, stored with the technique version, not hard-coded in documentation.

It attaches only to the internal `demo` and `probe` networks.
