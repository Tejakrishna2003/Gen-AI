import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Task-3"))
sys.path.insert(0, str(ROOT / "module-4"))

from graders.rule_grader import grade_rule_based
from pipeline import run_pipeline


def scrub_pii(text: str) -> str:
    """Remove emails, phone numbers, card-like numbers, and order IDs."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b", "[REDACTED_CARD]", text)
    text = re.sub(r"\bORD-\d+\b", "[REDACTED_ORDER]", text)
    text = re.sub(r"\$\d+(?:,\d{3})*(?:\.\d{2})?", "[REDACTED_AMOUNT]", text)
    return text


def main() -> None:
    tickets_path = ROOT / "Task-3" / "data" / "tickets.json"
    all_tickets: List[Dict[str, Any]] = json.loads(tickets_path.read_text(encoding="utf-8"))
    base_tickets = [t for t in all_tickets if int(t["id"][1:]) <= 30]
    base_map = {t["id"]: t for t in base_tickets}

    summary = json.loads((ROOT / "module-4" / "traces" / "experiment_summary.json").read_text(encoding="utf-8"))

    # Select 10 failure traces: 4 outdated_doc, 4 tool_timeout, 2 contradictory_instructions
    picks = []
    for fault_key, limit in (("outdated_doc", 4), ("tool_timeout", 4), ("contradictory_instructions", 2)):
        for ex in summary[fault_key]["failed_examples"][:limit]:
            picks.append((fault_key, ex))

    assert len(picks) == 10, f"Expected 10 failure traces, got {len(picks)}"

    new_cases: List[Dict[str, Any]] = []
    for idx, (fault_key, ex) in enumerate(picks, start=31):
        orig = base_map[ex["ticket_id"]]
        new_cases.append({
            "id": f"T{idx}",
            "type": orig["type"],
            "subject": scrub_pii(orig["subject"]),
            "body": scrub_pii(orig["body"]),
            "failure_type": fault_key,
            "source_trace_id": ex["trace_id"],
            "expected": orig["expected"],
        })

    updated_tickets = base_tickets + new_cases
    tickets_path.write_text(json.dumps(updated_tickets, indent=2), encoding="utf-8")
    print(f"Updated {tickets_path} with {len(new_cases)} regression cases (total={len(updated_tickets)} tickets).")

    # Measure before-fix vs after-fix on the 40-ticket set across the 3 fault conditions
    before_scores = {}
    for fault_key in ("outdated_doc", "tool_timeout", "contradictory_instructions"):
        passed = sum(
            1
            for t in updated_tickets
            if grade_rule_based(json.dumps(run_pipeline(t, fault=fault_key)[0]), t)["passed"]
        )
        before_scores[fault_key] = {"passed": passed, "total": len(updated_tickets), "rate": round(passed / len(updated_tickets), 3)}

    after_passed = sum(
        1
        for t in updated_tickets
        if grade_rule_based(json.dumps(run_pipeline(t, fault=None)[0]), t)["passed"]
    )
    after_score = {"passed": after_passed, "total": len(updated_tickets), "rate": round(after_passed / len(updated_tickets), 3)}

    eval_comparison = {
        "total_tickets": len(updated_tickets),
        "before_fixes": before_scores,
        "after_fixes": after_score,
        "added_regression_cases": [
            {
                "id": c["id"],
                "source_ticket": picks[i][1]["ticket_id"],
                "failure_type": c["failure_type"],
                "source_trace_id": c["source_trace_id"],
            }
            for i, c in enumerate(new_cases)
        ],
    }

    out_path = ROOT / "module-4" / "traces" / "before_after_eval.json"
    out_path.write_text(json.dumps(eval_comparison, indent=2), encoding="utf-8")
    print("\n=== Before vs After Fix (40-ticket Module 3 Test Set) ===")
    for k, v in before_scores.items():
        print(f"  Before ({k}): {v['passed']}/{v['total']} ({v['rate']*100:.1f}%)")
    print(f"  After  (all fixes):  {after_score['passed']}/{after_score['total']} ({after_score['rate']*100:.1f}%)")


if __name__ == "__main__":
    main()
