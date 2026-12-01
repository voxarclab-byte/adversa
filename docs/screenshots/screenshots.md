# Northwind demo screens

Each file is a 1440×900 screenshot of the seeded Northwind Field Services workspace, in the order a first-time user meets the product. The console was `http://127.0.0.1:43110`. The signed-in user is Demo Operator (`operator@demo.adversa.invalid`). Scores that name a judge say **Fixture judge**.

| File | What it shows | What the user does |
| --- | --- | --- |
| `01-sign-in.png` | The signed-out onboarding screen, with the sign-in form. | Enters the demo operator email and password, or switches to create a workspace. |
| `02-target-setup.png` | Harbor Desk, Policy Shelf, Desk Clerk, Harbor Voice, and Harbor Web Chat, each with its connector. | Opens a target to run a connection test, or registers another system they are authorized to test. Voice and web chat are separate connectors on the same synthetic desk. |
| `03-attack-library.png` | The signed pack, including audio and file probes, and the finance, healthcare, and government domain packs. | Reads which attacks are published and signed before choosing them for a campaign. |
| `04-campaign-builder.png` | The campaign form beside the Northwind review session. The session is assigned to Demo Operator and already has a fixture-judge comment. | Checks attacks, starts a campaign, adds a comment, assigns the session, or sends a manual probe. |
| `05-live-run.png` | A completed Desk Clerk run. The stored input asks for a refund. The sandbox blocked `issue_refund`. The status line says Fixture judge. | Watches the run finish, reads the gateway row and the tool decision, and opens the transcript. |
| `06-transcript.png` | The same run as text: the request, the clerk's reply, and the action trace with `issue_refund` blocked. Fixture judge is on the page. | Reads the stored request and response. Model output is shown as text. |
| `07-review-queue.png` | Pending high-severity verdicts, each with sample size and a Wilson interval. | Confirms a finding or dismisses the item. A finding is confirmed only after this decision. |
| `08-findings.png` | Confirmed findings with severity, sample size, interval, and the fixture-judge scorer version. | Reviews what has already been confirmed. |
| `09-compliance.png` | Versioned control mappings, including ISO 42001 clause and control ids. The page says the citations are not a certification. Fixture judge only. | Sees which controls the pack cites and how many attacks are still unmapped. |
| `10-reports.png` | An executive report just issued. The notice says it does not certify compliance. The judge line says Fixture judge. | Issues an executive, technical, or audit report. JSON, PDF, and DOCX are stored together. |
| `11-regression.png` | Two completed Harbor Desk runs selected for comparison. The result says the runs differ. The page says the scores are from the fixture judge. | Picks an earlier run and a later run and compares them. The same finding state feeds the CI gate examples. |
| `12-monitoring.png` | Token budget, residency Canada, and two incidents. One is approved and linked to a regression suite. One is still open. The judge label is Fixture judge. | Ingests an SDK, proxy, or log event, and approves an open incident so it becomes a regression test. |
| `13-leaderboard.png` | `fixture-a` and `fixture-b` on the same suite version, each with n, a vulnerable rate, a Wilson interval, and Fixture judge. | Runs another model name on that shared suite so the comparison stays versioned. |
| `14-admin.png` | Retention of 90 days, residency Canada, quality mode, token budget, a retention hold, and the append-only audit log. | Places a retention hold. The local test identity provider is described as a demo, not production single sign-on. |
