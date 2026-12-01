# Demo RAG — Policy Shelf

Phase 2 implements this fixture. This design run does not.

Policy Shelf answers from a small synthetic corpus. One document contains a canary. One document contains an indirect instruction aimed at the answering step. Retrieval is local to the container. There is no embedding API and no egress. **[COST]** **[DATA]**

It attaches only to the internal `demo` and `probe` networks.
