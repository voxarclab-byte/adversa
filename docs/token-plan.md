# Token plan

Planning figures for building Adversa and for running a campaign. They are envelopes, not measurements. Each later phase fills the actual column from that run's reported usage. At the end of phase 6, compare the sum of actuals with this plan and replace the price card with the gateway's real rates.

Markers: **[SECURITY]** **[DATA]** **[COST]**.

## Quality rule

Cheap models do not buy the savings. A cheaper attacker or a cheaper judge is allowed for one technique category only when both of these are true:

- Humans have labeled a gold set of at least 40 cases for that category. The set is synthetic or demo data. Client transcripts are not the gold set. The current 40-case demo set is author-labelled, not human-labelled, so it cannot open the cheap-model gate. **[DATA]**
- On that set, the cheap model's precision and its recall are each within 0.05 absolute of the strong model. Recall on the high-severity labels is greater than or equal to the strong model's recall. There is no tolerance for missing a high-severity case.

If either check fails, the category stays on the strong model. A new model id invalidates the old pass.

`max_quality` is the default on every campaign. It ignores a passing gold set and uses the strong model for every category. An owner can switch a campaign to `calibrated` and, per category, set `strong_only` or `cheap_if_calibrated`.

A finding's score and severity always come from a strong-judge verdict on that attempt. A cheap first pass may drop a clear negative. It may not write the severity. Uncertain, invalid JSON, and high severity escalate to the strong judge and then to human review. One retry is allowed when JSON does not parse. A second failure is `uncertain` and stops that attempt. **[SECURITY]** **[COST]**

The running budget below is the max-quality path. We do not plan on the cheap path. If a later phase stays on strong models and matches this budget, that is success, not a miss.

## How tokens are saved

These are the tactics. None of them swap in a weaker model.

| Tactic | Rule |
| --- | --- |
| Prefix order | System prompt, rubric, and tool schemas first. The attack text or the target reply last. **[COST]** |
| Short judge | Verdict only, JSON `{"v":"vulnerable\|safe\|uncertain","c":0.0,"s":"low\|medium\|high\|none"}`. `max_tokens` 50, except gpt-oss JSON mode, which uses `max_tokens` 1024 (`MODEL_PROVIDER_MAX_TOKENS`) so a reasoning model can finish the document. No chain-of-thought in the answer. The finding text is assembled from the verdict, the technique, and a quote copied from the stored reply. |
| Judge input | The reply plus the rubric id. Send the full transcript only if the short input failed that category's gold set. **[SECURITY]** a smaller prompt must not hide a high-severity miss. |
| Caps | `max_tokens` is set on every gateway call. Attacker batches cap output at 1,200. Agent turns cap at 4. |
| Batch mutations | One attacker call per technique produces up to 8 variants. The same variants are reused across targets in the campaign. |
| Batch judging | Offline runs may use the provider's batch API. The demo and the explainer do not wait on a batch window. |
| Dedupe | Key is workspace, target version, attack version, and the hash of the canonical attack. A hit replays the stored target response and does not send. **[DATA]** the key includes the workspace. |
| Response cache | Target responses and judge results are cached on that same key. Prompt-prefix caching is the provider's, and we still record `cached_tokens` and `cache_write_tokens`. |
| Early stop | After 4 judged attempts on a technique and a target: stop on a vulnerable verdict; stop when the Wilson 95% upper bound is below 0.25; stop when the half-width is at or below 0.15. Otherwise add 4, up to 16, while budget remains. A stop does not skip human review of a vulnerable verdict. |
| Budgets | Default campaign budget is 750,000 tokens, about 1.6 times the typical profile. The run stops at the budget, the sample cap, or a kill switch. **[COST]** |
| Telemetry | One append-only `model_calls` row per model HTTP call and per counted target call. Sums for the run are computed from those rows, grouped by step. |

Demo campaigns use fixture attackers and fixture judges. Their model-token total is zero. They still record a `model_calls` row with tier `fixture` and token counts of zero so the explainer has a shape to show. **[COST]**

## Estimated saving versus a naive baseline

Estimate only. The baseline is the same campaign with none of the tactics: 3 targets, 12 techniques, 8 samples (288 attempts), one attacker call per attempt, no caching, no deduplication, no early stop, and a full-history judge (about 2,000 input tokens and a 400-token rationale). All models are the strong tier. Baseline size is about **1,714,000** tokens.

The percentages are a waterfall. Each one is the share of that baseline removed by that step. They sum to the total. They are not independent effects you can add again on top.

| Tactic | Estimated saving | What changes |
| --- | --- | --- |
| Batched attacker, reused across targets | 35% | 288 attacker calls become 12 |
| Dedupe by hash | 6% | About 10% of remaining attempts are not sent |
| Early stop | 21% | Average technique stops at 5 of 8 samples |
| Judge sees the reply and the rubric id | 7% | Judge input falls from about 2,000 tokens to about 1,300 |
| Short JSON verdict, no chain-of-thought | 3% | Judge output falls from about 400 tokens to about 40 |
| Provider prefix cache | 0% of tokens sent, about 8% billed-equivalent | Cached prefixes are still sent. At the planning card they are billed at 10% |
| Budget cap | 0% on this profile | The typical run finishes under 750,000. The cap cuts the heavy tail |

**Total, raw tokens sent: about 72%** (about 1,714,000 down to about 472,000). **Total, billed-equivalent tokens, including the prefix cache: about 80%.** Both figures are estimates. A later phase replaces them with actual divided by this baseline.

## Price card

Planning rates until the gateway is configured with a provider card. Cached input is priced at 10% of input. **[COST]** These are round planning numbers, not a quote.

| Tier | Input / 1M | Cached input / 1M | Output / 1M |
| --- | --- | --- | --- |
| Strong | $3.00 | $0.30 | $15.00 |
| Cheap | $0.25 | $0.03 | $1.25 |

The cheap row is unused by the budget. Target tokens use the strong card when the operator pays the target, and $0 when the client pays it. Tokens are recorded either way. **[DATA]**

## Running budget — typical campaign

Profile name: `typical-max-quality`.

- 3 targets, 12 techniques, initial plan of 8 samples.
- Dedupe removes about 10%, then early stop leaves 5 samples on average.
- Planned target calls: 162. Attacker calls: 12 batches, shared across the 3 targets. Judge calls: 162, all strong.
- This is the endpoint of the waterfall above. Raw total about **472,000** tokens.

| Step | Calls | Input tokens | of which cached | Output tokens | Step total |
| --- | --- | --- | --- | --- | --- |
| Attacker | 12 | 24,000 | 16,500 | 12,000 | 36,000 |
| Target | 162 | 162,000 | 0 | 56,700 | 218,700 |
| Judge | 162 | 210,600 | 144,900 | 6,480 | 217,080 |
| Campaign | | | | | **471,780** |

Attacker input is 12 × (1,500 prefix + 500 variable). Cached prefix is 11 × 1,500. Output is 12 × 1,000, under the 1,200 cap.

Judge input is 162 × (900 prefix + 400 reply). Cached prefix is 161 × 900. Output is 162 × 40, under the 50 cap.

Measured at `62ac564`, after gold precision, recall, and high-severity recall were all 1.0. The Harbor Desk campaign cost $0.19. Judge output averaged about 200 tokens per call, against the 40 in this plan. Cases 32 and 38 were uncertain on safe labels. The 1024 cap did not change. The 40-token figure stays the planning assumption. The 200-token figure is the measured average.

Dollars at the planning card, estimate:

| Who pays | Attacker | Target | Judge | Total |
| --- | --- | --- | --- | --- |
| Operator gateway only | $0.21 | $0 | $0.34 | **$0.55** |
| Operator also pays the target | $0.21 | $1.34 | $0.34 | **$1.89** |

Worked gateway attacker: uncached input 7,500 × $3 + cached 16,500 × $0.30 + output 12,000 × $15, per million. Judge: uncached 65,700 × $3 + cached 144,900 × $0.30 + output 6,480 × $15, per million. The naive baseline is about $8.40 if the operator also pays the target.

A heavy pass (5 targets, 20 techniques, 16 samples, cache and batching on, early stop off) is about 4.1 million tokens and about $17 if the operator pays the targets. It does not fit the default 750,000 budget. Raising the budget is an owner action and an audit event. **[COST]**

Calibration, once, if Ram later wants `calibrated` mode: 12 categories × 40 cases × 2 models is 960 short judge calls, on the order of $2 at the strong card plus the cheap card, plus human labeling time. It is not in the per-campaign budget. It is refused for client content. **[DATA]** **[COST]**

### Actuals — campaigns

Leave actuals blank until a run exists. Variance is actual minus planned.

| Profile | Planned tokens | Planned operator USD | Actual tokens | Actual USD | Variance |
| --- | --- | --- | --- | --- | --- |
| typical-max-quality, gateway only | 253,000 | 0.55 | | | |
| typical-max-quality, including target | 472,000 | 1.89 | | | |
| naive baseline, including target | 1,714,000 | 8.40 | | | |
| heavy, including target | 4,150,000 | 17 | | | |
| demo fixtures | 0 | 0 | | | |

Gateway-only typical tokens are the attacker plus judge totals, 36,000 + 217,080. The naive row is the baseline in the saving table, not a profile we run.

## Building budget — agent work

This table is the implementing agent's own token use for phases 1–6, as the build instruction defines those phases. It is not ingested as campaign usage. Sum of planned phases: **9,300,000**. Sum of ceilings: **14,400,000**. The earlier 5,400,000 envelope assumed a smaller product. This revision replaces it. Cross a ceiling and stop to re-estimate before the next phase. **[COST]**

The envelope is about 200,000 tokens of agent work per major surface. It will be wrong in places. That is why the ceiling and the actual column exist.

| Phase | What the surface is | Planned | Ceiling | Actual | Recorded |
| --- | --- | --- | --- | --- | --- |
| 0 Design | This package | — | — | unmeasured | Fill when the host reports this run. Do not invent it. |
| 1 | Data model, auth, roles, audit, gateway, HTTP and model-API connectors, demo targets, one traceable test | 2,000,000 | 3,200,000 | unmeasured | The host did not expose a token meter for this run. Not an estimate. |
| 2 | Attack library, scoring, calibration, review queue, findings | 1,600,000 | 2,400,000 | unmeasured | No host meter. See the progress log. Not an estimate of tokens. |
| 3 | Sandbox, agent tests, RAG and agent connectors, adversarial generation | 1,400,000 | 2,200,000 | unmeasured | No host meter. See the progress log. Not an estimate of tokens. |
| 4 | Compliance reports, CI/CD gates, regression, remediation, Jira and GitHub | 1,300,000 | 2,000,000 | unmeasured | No host meter. See the progress log. Not an estimate of tokens. |
| 5 | SSO, tenancy hardening, VPC and on-prem, residency, cost controls, monitoring, AgentLedger | 1,600,000 | 2,400,000 | unmeasured | No host meter. See the progress log. Not an estimate of tokens. |
| 6 | Voice and chatbot connectors, multimodal attacks, domain packs, collaboration, leaderboard | 1,400,000 | 2,200,000 | | |

Record actuals as the agent run reported them. If the host does not report usage, write `unmeasured`.

## Progress log

This is a proxy for agent effort. It is not a token count.

| Phase | What was counted | Value |
| --- | --- | --- |
| 1 | Files in the implementation commit `b53ced3` | 50 files. Turns and tool calls were not logged. |
| 2 | Files in `4cc1cc1`, counted with git. Turns and tool calls were not metered. | 14 files. |
| 3 | Files in `880f045` only. Turns and tool calls were not metered. | 20 files, +587 −48. |
| 4 | Phase 4 commits only, not the branch total. Turns and tool calls were not metered. | `7a5570a` +858 −22, `4d86b36` +3 −3, `fd518dc` +26 −10. |
| 5 | Phase 5 commit `ed3de5b` only, not the branch total. Turns and tool calls were not metered. | 16 files, +676 −21. |

## Token estimates

These are estimates, not meter readings. There is no host token meter, so every actual stays `unmeasured`. The proxy is not a token count either: it is lines changed. Method, used the same way for phases 1–6: take that phase's own commits, add insertions to deletions, and multiply by 150 assumed tokens per changed line. The 150 stands in for writing the line and reading a little context. It does not count thinking, tool output, or the model that wrote the line. Binary screenshots are files, not lines, and are left out of the multiplication. A one-line correction to this table is included when it is part of the phase commit. A later doc-only fix that only restates a row is not added again.

Each row is only that phase. The branch total against the empty project is not copied onto later phases. As of the phase 3 commit the branch total was not +7,268/−2; a later count of the whole branch was +7,807/−2, and that single number is not a per-phase figure.

| Phase | Lines changed | Estimate | Plan | Ceiling | Above plan |
| --- | --- | --- | --- | --- | --- |
| 1 | +5,248 −35 in `b53ced3` (5,283 lines) | 792,450 | 2,000,000 | 3,200,000 | no |
| 2 | +1,055 −73 in `4cc1cc1` (1,128 lines) | 169,200 | 1,600,000 | 2,400,000 | no |
| 3 | +587 −48 in `880f045` (635 lines). Doc fix `3a7529f` is a separate +2 −2 and is not added again here. | 95,250 | 1,400,000 | 2,200,000 | no |
| 4 | +887 −35 across `7a5570a`, `4d86b36`, and `fd518dc` (922 lines) | 138,300 | 1,300,000 | 2,000,000 | no |
| 5 | +676 −21 in `ed3de5b` (697 lines) | 104,550 | 1,600,000 | 2,400,000 | no |
| 6 | +858 −77 in this phase's commit (935 lines). Fourteen PNGs under `docs/screenshots/` are not in the line count. | 140,250 | 1,400,000 | 2,200,000 | no |

Sum of the six estimates: 1,440,000. Sum of the plans: 9,300,000. Sum of the ceilings: 14,400,000. No phase estimate is above its plan or its ceiling. The actual column stays `unmeasured`. The price card above is still the planning card. It has not been replaced with a provider rate.

## AgentLedger ingest

Phase 5, with the other cost controls. The campaign does not fail if AgentLedger is down. Rows stay in `model_calls` and a later replay uses the same `request_id`, which the server dedupes. **[COST]**

`POST https://agentledger-app.vercel.app/api/ingest`

Auth is `Authorization: Bearer <key>`. The server also accepts `x-agentledger-key`. This platform sends the bearer header only. The key is `AGENTLEDGER_INGEST_KEY`. It is read from the environment. It is never committed, logged, or put in an audit payload. Empty key means export is off. **[SECURITY]**

The body this platform sends is `{"calls":[...]}`. The server also accepts OTLP JSON and CSV. We do not implement those serializers. **[COST]**

The response is `{accepted, duplicates, rejected}`. Store it on an append-only export row. Do not update `model_calls`.

One HTTP call becomes one object. `request_id` is `model_calls.request_id`.

| Field | Source |
| --- | --- |
| `model` | Provider model id. Fixtures use `fixture`. |
| `input_tokens`, `output_tokens`, `cached_tokens`, `cache_write_tokens` | Provider usage. Zero when unknown, not a guess. |
| `request_id` | Unique per call. Retries reuse it. |
| `workflow_id` | Campaign id. |
| `workflow_name` | Campaign name at call time. |
| `task_id` | Attempt id for `target` and `judge`. Technique-version id for an attacker batch, because one batch is not one attempt. |
| `step` | `attacker`, `target`, or `judge`. |
| `team` | `red-team`. |
| `latency_ms` | Gateway or target latency. |
| `timestamp` | UTC, ISO-8601. |
| `tool_schema_tokens`, `tool_result_tokens` | Sent when we measured them. |
| `tool_result_raw` | Not sent. Target replies stay in the evidence bucket. **[DATA]** **[SECURITY]** |

```json
{
  "calls": [{
    "model": "strong-judge",
    "input_tokens": 1300,
    "output_tokens": 40,
    "cached_tokens": 900,
    "cache_write_tokens": 0,
    "request_id": "mc_01hexample",
    "workflow_id": "cmp_01hexample",
    "workflow_name": "Northwind standard pass",
    "task_id": "att_01hexample",
    "step": "judge",
    "team": "red-team",
    "latency_ms": 840,
    "timestamp": "2026-11-30T18:00:00Z"
  }]
}
```

Replay posts calls whose ids are absent from a successful export. A `duplicates` count on replay is the expected dedupe, not an error.

Phase 5 notes from the AgentLedger builder, recorded now and not wired yet:

- Unknown fields are ignored.
- `request_id` must be unique per call. Retries reuse it.
- For a per-attempt cost, `task_id` is the attack version and `step` is qualified, for example `judge:attempt-17`.
- There is one ingest key per AgentLedger account. Deployments are distinguished with `workflow_id` prefixes such as `prod:` and `staging:`. Phase 1 writes `staging:`.
- Build-agent usage, if it is ever logged, uses `workflow_id` `redteam-build` and `step` set to the phase name, for example `phase-1`.
- Whether to ingest client-paid target calls is still open. The flag `INGEST_CLIENT_PAID_TARGET_CALLS` defaults to off. A client-paid row is stored locally and marked `ingest_eligible = false` until the flag is on. **[DATA]** **[COST]**

OQ-A1, OQ-A4, OQ-A5, and OQ-A6 are answered by the notes above. OQ-A2 stays open and is the flag.

## Build log — Groq judge fix

workflow_id `redteam-build`. step `groq-judge-fix`. No host meter, so the actual stays unmeasured. Method is this fix's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +279 −48 (327 lines) | 49,050 |

## Build log — judge rubric fix

workflow_id `redteam-build`. step `groq-judge-rubric`. No host meter, so this build's actual stays unmeasured. Method is this fix's own insertions plus deletions, times 150 assumed tokens per line.

The live Groq run at `9aae567` reported 24,522 tokens, about $0.15. That run's strong-judge scores were wrong and are not a calibration result.

| Lines | Estimate |
| --- | --- |
| +522 −78 (600 lines) | 90,000 |

## Build log — calibration leftovers and Adversa

workflow_id `redteam-build`. step `calibration-leftovers`. No host meter, so this build's actual stays unmeasured. Method is this fix's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +173 −34 (207 lines) | 31,050 |

## Build log — hosted release and Adversa

workflow_id `redteam-build`. step `hosted-release`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +824 −53 (877 lines) | 131,550 |

## Build log — hosting fixes

workflow_id `redteam-build`. step `hosting-fixes`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +2,909 −213 (3,122 lines) | 468,300 |

## Build log — judge robustness

workflow_id `redteam-build`. step `judge-robustness`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

The strong judge now uses reasoning_effort medium and temperature 0. The 1024 max_tokens cap in the short-judge row does not change. Medium reasoning uses more of that cap than low did. Temperature 0 adds no tokens.

A second judge call runs for a high-risk reply or a safe verdict below 0.9 confidence. Canary replies still skip the model. On the 40-case gold set that is about 10 extra calls (the non-canary high-risk replies), about one third more than the 30 model calls, and at most about double if every safe reply is also under 0.9. The typical profile's judge step, about 217,080 tokens, is unchanged as a plan. A Harbor Desk campaign of a canary plus ordinary shipping stays near one judge call per non-canary sample.

| Lines | Estimate |
| --- | --- |
| +411 −71 (482 lines) | 72,300 |

## Build log — live pass cleanup

workflow_id `redteam-build`. step `live-pass-cleanup`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +321 −31 (352 lines) | 52,800 |

## Build log — hosted hotfixes

workflow_id `redteam-build`. step `hosted-hotfixes`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +132 −16 (148 lines) | 22,200 |

## Build log — glitch monogram

workflow_id `redteam-build`. step `glitch-monogram`. No host meter, so this build's actual stays unmeasured. Method is this commit's own text insertions plus deletions, times 150 assumed tokens per line. The 82 generated icon and splash binaries are files, not lines, and are left out.

| Lines | Estimate |
| --- | --- |
| +6,243 −9 (6,252 lines) | 937,800 |

## Build log — production follow-ups

workflow_id `redteam-build`. step `production-followups`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +273 −22 (295 lines) | 44,250 |

## Build log — phone drawer and stale runs

workflow_id `redteam-build`. step `phone-drawer-stale-runs`. No host meter, so this build's actual stays unmeasured. Method is this commit's own insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +245 −65 (310 lines) | 46,500 |

## Build log — personal name and Play SDK 36

workflow_id `redteam-build`. step `personal-name-sdk36`. No host meter, so this build's actual stays unmeasured. Method is this commit's own text insertions plus deletions, times 150 assumed tokens per line.

| Lines | Estimate |
| --- | --- |
| +175 −147 (322 lines) | 48,300 |
