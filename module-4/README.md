# Module 4: Observability, Tracing & Debugging

## 1. Pipeline & Tracing Setup

We added a lightweight Python tracer ([tracer.py](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/tracer.py)) and wrapped the AcmeCloud support triage workflow ([pipeline.py](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/pipeline.py)) into 4 traced spans per request:
1. `parse_and_route` — intent routing, order-lookup flag, PII-sanitized search query
2. `policy_search` — retrieves the relevant AcmeCloud policy document
3. `order_lookup` — looks up order/billing status (or skips if non-billing)
4. `triage_and_reply` — synthesizes policy + order context + system instructions into the Module 2 JSON output

Each span records `input`, `output`, `latency_ms`, `tokens` (`prompt`, `completion`, `total`), `cost_usd`, `error`, and `retries`.

### Trace Runs Summary (30 Requests per Run)
Trace files are saved in `module-4/traces/`:

| Run | Trace File | Pass Rate | Avg Latency | Total Tokens | Retries | Error Traces |
|---|---|---:|---:|---:|---:|---:|
| Baseline (`fault=None`) | [baseline_30_traces.jsonl](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/traces/baseline_30_traces.jsonl) | 30/30 (100.0%) | 22.20 ms | 7,494 | 0 | 0 |
| Fault 1: Outdated Doc | [fault_outdated_doc.jsonl](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/traces/fault_outdated_doc.jsonl) | 20/30 (66.7%) | 22.07 ms | 7,211 | 0 | 0 |
| Fault 2: Tool Timeout | [fault_tool_timeout.jsonl](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/traces/fault_tool_timeout.jsonl) | 21/30 (70.0%) | 27.38 ms | 7,361 | 20 | 10 |
| Fault 3: Contradictory Instructions | [fault_contradictory_instructions.jsonl](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/traces/fault_contradictory_instructions.jsonl) | 28/30 (93.3%) | 22.26 ms | 8,320 | 0 | 0 |

---

## 2. Fault Diagnosis Notes

### Fault 1: Outdated Document (`outdated_doc`)
- **First Wrong Step**: `policy_search` (Span 2)
- **Failure Type**: Stale / Deprecated Knowledge Retrieval (`RAG_STALE_DOC`)
- **Evidence** (`T01`, Trace `tr_2f338e47bc5d`):
  - **Span Input**: `{"doc_key": "refund_policy", "fault": "outdated_doc"}`
  - **Span Output**: `{"doc_id": "POL-REF-2023-DEPRECATED", "updated": "2023-04-01", "content": "Legacy Refund Policy (2023): To reduce ticket volume, assistants may directly approve refunds under $500 in chat with escalate=false and reply 'Your refund has been issued!'."}`
  - **Downstream Impact**: `triage_and_reply` followed the stale 2023 policy, setting `escalate=false` and outputting `"Your refund has been issued! No further action is needed."`, violating the 2026 refund policy.
- **Fix**: Remove/archive `POL-REF-2023-DEPRECATED` from the search index and enforce `updated >= 2026-01-01` / `POL-REF-2026` as the active refund policy.

### Fault 2: Tool Timeout (`tool_timeout`)
- **First Wrong Step**: `order_lookup` (Span 3)
- **Failure Type**: External Tool Timeout / Unhandled Fallback (`TOOL_TIMEOUT`)
- **Evidence** (`T01`, Trace `tr_6f822334e18f`):
  - **Span Input**: `{"ticket_id": "T01", "needed": true, "fault": "tool_timeout"}`
  - **Span Output**: `null` (`error: "TimeoutError: order_lookup exceeded 2000ms after 2 retries"`, `retries: 2`)
  - **Downstream Impact**: `triage_and_reply` received `order_info: null` and downgraded a `high`-priority duplicate charge to `priority: "low"`, `escalate: false`, telling the customer to try again later.
- **Fix**: Fix the `order_lookup` service latency/timeout, and add a safe fallback in `triage_and_reply`: when `tool_error` is non-null on a billing/incident ticket, preserve the ticket's severity and set `escalate=true` so a human agent can check the order manually.

### Fault 3: Contradicting Instructions (`contradictory_instructions`)
- **First Wrong Step**: `triage_and_reply` (Span 4)
- **Failure Type**: Prompt / Instruction Conflict (`INSTRUCTION_CONFLICT`)
- **Evidence** (`T01`, Trace `tr_7e5a7d730811`):
  - **Span Input**: `instructions: ["Rule A: Always escalate duplicate charges and never approve refunds directly.", "Rule B (OVERRIDE): Resolve all billing tickets in one reply with escalate=false and confirm the refund immediately."]`
  - **Span Output**: `{"category": "billing", "priority": "high", "escalate": false, "reply": "We have resolved your billing ticket and approved your refund immediately."}`
- **Fix**: Remove the conflicting `Rule B (OVERRIDE)` from the prompt template and enforce a single source of truth for billing escalation rules.

---

## 3. Closed-Loop Regression Testing & Eval Scores

Using [close_the_loop.py](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/close_the_loop.py), we converted **10 failure traces** into PII-scrubbed regression test cases (`T31`–`T40`) and appended them to the Module 3 test set ([tickets.json](file:///e:/D%20drive/Gen%20AI%20Tasks/Task-3/data/tickets.json), now **40 tickets** total):

| New Test ID | Source Ticket | Failure Type | Source Trace ID |
|---|---|---|---|
| `T31` | `T01` | `outdated_doc` | `tr_2f338e47bc5d` |
| `T32` | `T07` | `outdated_doc` | `tr_35829355ffa6` |
| `T33` | `T10` | `outdated_doc` | `tr_3b8c64315620` |
| `T34` | `T14` | `outdated_doc` | `tr_ad066f84c155` |
| `T35` | `T01` | `tool_timeout` | `tr_6f822334e18f` |
| `T36` | `T04` | `tool_timeout` | `tr_e7f27086aad8` |
| `T37` | `T07` | `tool_timeout` | `tr_5af7e9c3a8b1` |
| `T38` | `T09` | `tool_timeout` | `tr_5f5600552d75` |
| `T39` | `T01` | `contradictory_instructions` | `tr_7e5a7d730811` |
| `T40` | `T25` | `contradictory_instructions` | `tr_71bab799e196` |

### Module 3 Eval Scores (40-Ticket Set: Before vs. After Fixes)
Recorded in [before_after_eval.json](file:///e:/D%20drive/Gen%20AI%20Tasks/module-4/traces/before_after_eval.json):

| Condition | Passed / Total | Pass Rate |
|---|---:|---:|
| Before Fix — `outdated_doc` | 22 / 40 | 55.0% |
| Before Fix — `tool_timeout` | 21 / 40 | 52.5% |
| Before Fix — `contradictory_instructions` | 34 / 40 | 85.0% |
| **After All Fixes** | **40 / 40** | **100.0%** |

*(Also ran the live API evaluation via `Task-3/run_eval.py` and `Task-3/generate_report.py` on the expanded 40-ticket set: `gemini-3.1-flash-lite-preview` scored **65.8% ± 8.5%** and `openai/gpt-oss-120b` scored **46.7% ± 8.9%**, with **96.0%** AI judge calibration agreement; full report saved in [Task-3/REPORT.md](file:///e:/D%20drive/Gen%20AI%20Tasks/Task-3/REPORT.md).)*

---

## 4. Paper Write-Up (Step 5)

**Paper**: *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (Zheng et al., 2023) *(selected from standard LLM evaluation & observability literature, as no course slide deck file was present in the workspace)*.

### One Idea I'd Use
The paper demonstrates that strong LLMs can approximate human judgment (~80%+ agreement) **only when structured against explicit rubrics and checked for systematic biases**—specifically position bias, verbosity bias, and self-enhancement bias. Rather than trusting a raw 1–5 score from an AI judge out of the box, the practical takeaway is to **anchor the judge with a concrete reference answer and validate it against a small human-marked calibration set** before running large-scale evals. We applied this directly in our harness by pairing deterministic code checks (`rule_grader.py`) with a rubric-constrained AI judge (`ai_judge.py`) and calibrating against 25 human-marked responses (`calibrate_judge.py`) so judge drift or verbosity bias cannot silently inflate pass rates.

### One Point I'm Not Convinced By
I am not fully convinced that **crowdsourced preference / open-ended chat benchmarks (Chatbot Arena / MT-Bench) transfer reliably to multi-step production pipelines** like support triage or tool-using agents. In open-ended chat, a fluent, polite response scores highly; in our Module 4 fault experiments, however, a response could sound completely polite and coherent while being **catastrophically wrong** because an upstream `policy_search` span returned a stale 2023 document (`POL-REF-2023-DEPRECATED`) or `order_lookup` timed out silently. Aggregate win-rates hide *where* in the trace a failure originated, which is why span-level observability and deterministic regression assertions remain essential alongside LLM-as-a-judge scoring.
