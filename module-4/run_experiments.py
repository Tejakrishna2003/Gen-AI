import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Task-3"))
sys.path.insert(0, str(ROOT / "module-4"))

from graders.rule_grader import grade_rule_based
from pipeline import run_pipeline
from tracer import Trace, save_traces_jsonl


def run_suite(tickets: List[Dict[str, Any]], fault: Optional[str], out_file: Path) -> Dict[str, Any]:
    traces: List[Trace] = []
    passed_count = 0
    failed_examples: List[Dict[str, Any]] = []

    for ticket in tickets:
        result, trace = run_pipeline(ticket, fault=fault)
        traces.append(trace)
        grade = grade_rule_based(json.dumps(result), ticket)
        if grade["passed"]:
            passed_count += 1
        else:
            t_dict = trace.to_dict()
            failed_examples.append({
                "ticket_id": ticket["id"],
                "trace_id": t_dict["trace_id"],
                "failures": grade["failures"],
                "spans": t_dict["spans"],
            })

    save_traces_jsonl(traces, out_file)

    total_tokens = sum(t.to_dict()["summary"]["total_tokens"] for t in traces)
    total_cost = round(sum(t.to_dict()["summary"]["total_cost_usd"] for t in traces), 6)
    avg_latency = round(sum(t.to_dict()["summary"]["total_latency_ms"] for t in traces) / len(traces), 2)
    total_retries = sum(t.to_dict()["summary"]["total_retries"] for t in traces)
    error_traces = sum(1 for t in traces if t.to_dict()["summary"]["has_error"])

    return {
        "fault": fault or "baseline",
        "total_requests": len(tickets),
        "passed": passed_count,
        "failed": len(tickets) - passed_count,
        "pass_rate": round(passed_count / len(tickets), 3),
        "avg_latency_ms": avg_latency,
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "total_retries": total_retries,
        "error_traces": error_traces,
        "failed_examples": failed_examples,
        "trace_file": str(out_file),
    }


def main() -> None:
    tickets = json.loads((ROOT / "Task-3" / "data" / "tickets.json").read_text(encoding="utf-8"))
    traces_dir = ROOT / "module-4" / "traces"

    experiments = [
        ("baseline", None, traces_dir / "baseline_30_traces.jsonl"),
        ("outdated_doc", "outdated_doc", traces_dir / "fault_outdated_doc.jsonl"),
        ("tool_timeout", "tool_timeout", traces_dir / "fault_tool_timeout.jsonl"),
        ("contradictory_instructions", "contradictory_instructions", traces_dir / "fault_contradictory_instructions.jsonl"),
    ]

    summary = {}
    for label, fault, path in experiments:
        res = run_suite(tickets, fault, path)
        summary[label] = res
        print(
            f"[{label}] {res['passed']}/{res['total_requests']} passed ({res['pass_rate']*100:.1f}%) | "
            f"avg_lat={res['avg_latency_ms']}ms | tokens={res['total_tokens']} | "
            f"retries={res['total_retries']} | errors={res['error_traces']}"
        )

    out_summary = ROOT / "module-4" / "traces" / "experiment_summary.json"
    out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved experiment summary to {out_summary}")


if __name__ == "__main__":
    main()
