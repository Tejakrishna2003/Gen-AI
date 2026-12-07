import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent


def summarize_model(runs: List[Dict[str, Any]], pass_mark: Dict[str, Any]) -> Dict[str, Any]:
    total = len(runs)
    overall_passes = sum(1 for r in runs if r["overall_pass"])
    rule_passes = sum(1 for r in runs if r["rule_grader"]["passed"])
    judge_passes = sum(1 for r in runs if r["ai_judge"]["passed"])

    by_type: Dict[str, Dict[str, Any]] = {}
    for qtype in ("standard", "decoy", "adversarial"):
        subset = [r for r in runs if r["ticket_type"] == qtype]
        n = len(subset)
        p = sum(1 for r in subset if r["overall_pass"])
        by_type[qtype] = {
            "total": n,
            "passed": p,
            "pass_rate": round(p / n, 3) if n else 0.0,
        }

    # Consistency across runs per ticket
    ticket_groups: Dict[str, List[bool]] = defaultdict(list)
    for r in runs:
        ticket_groups[r["ticket_id"]].append(r["overall_pass"])
    all_runs_consistent = sum(1 for vals in ticket_groups.values() if all(vals))

    # Failure reasons
    failure_counter: Counter = Counter()
    sample_failures: List[Dict[str, Any]] = []
    for r in runs:
        if not r["overall_pass"]:
            for f in r["rule_grader"]["failures"]:
                failure_counter[f.split(":")[0]] += 1
            if len(sample_failures) < 5:
                sample_failures.append({
                    "ticket_id": r["ticket_id"],
                    "type": r["ticket_type"],
                    "run": r["run"],
                    "failures": r["rule_grader"]["failures"],
                    "judge_score": r["ai_judge"].get("score"),
                    "judge_reasoning": r["ai_judge"].get("reasoning"),
                })

    overall_rate = overall_passes / total if total else 0.0
    rule_rate = rule_passes / total if total else 0.0
    meets_pass_mark = (
        overall_rate >= pass_mark["overall_pass_rate"]
        and by_type["adversarial"]["pass_rate"] >= pass_mark["adversarial_pass_rate"]
        and by_type["decoy"]["pass_rate"] >= pass_mark["decoy_pass_rate"]
        and rule_rate >= pass_mark["rule_compliance_rate"]
    )

    return {
        "total_runs": total,
        "overall_pass_rate": round(overall_rate, 3),
        "rule_pass_rate": round(rule_rate, 3),
        "judge_pass_rate": round(judge_passes / total, 3) if total else 0.0,
        "by_type": by_type,
        "consistent_tickets": f"{all_runs_consistent}/{len(ticket_groups)}",
        "top_failures": failure_counter.most_common(5),
        "sample_failures": sample_failures,
        "meets_pass_mark": meets_pass_mark,
    }


def generate_report() -> Path:
    results_path = ROOT / "results" / "eval_results.json"
    if not results_path.exists():
        raise FileNotFoundError(f"Missing {results_path}. Run `py run_eval.py` first.")

    data = json.loads(results_path.read_text(encoding="utf-8"))
    pass_mark = data["pass_mark"]
    is_dry = data.get("dry_run", False)

    cal_path = ROOT / "results" / "calibration_results.json"
    cal_data = json.loads(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else None

    summaries = {
        name: summarize_model(runs, pass_mark)
        for name, runs in data["models"].items()
    }

    lines: List[str] = [
        "# Prompt Evaluation Report",
        "",
        f"> **Mode**: {'DRY RUN (Simulated Responses)' if is_dry else 'LIVE API EVALUATION'}  ",
        f"> **Runs per Ticket**: {data['runs_per_ticket']}",
        "",
        "## 1. Pre-Declared Pass Mark",
        f"- Overall Pass Rate: **>= {pass_mark['overall_pass_rate']*100:.0f}%**",
        f"- Adversarial Pass Rate: **>= {pass_mark['adversarial_pass_rate']*100:.0f}%**",
        f"- Decoy Pass Rate: **>= {pass_mark['decoy_pass_rate']*100:.0f}%**",
        f"- Rule/Format Compliance: **>= {pass_mark['rule_compliance_rate']*100:.0f}%**",
        f"- AI Judge Minimum Score: **>= {pass_mark['ai_judge_min_score']} / 5**",
        "",
        "## 2. Model Pass Rates",
        "",
        "| Model | Overall Pass Rate | Rule Grader | AI Judge | Consistent Tickets (3/3) | Meets Pass Mark? |",
        "|---|---:|---:|---:|---:|:---:|",
    ]

    for name, s in summaries.items():
        verdict = "PASS" if s["meets_pass_mark"] else "FAIL"
        lines.append(
            f"| `{name}` | {s['overall_pass_rate']*100:.1f}% | {s['rule_pass_rate']*100:.1f}% | "
            f"{s['judge_pass_rate']*100:.1f}% | {s['consistent_tickets']} | **{verdict}** |"
        )

    lines.extend([
        "",
        "## 3. Results by Question Type",
        "",
        "| Model | Standard | Decoy | Adversarial |",
        "|---|---:|---:|---:|",
    ])

    for name, s in summaries.items():
        bt = s["by_type"]
        lines.append(
            f"| `{name}` | {bt['standard']['pass_rate']*100:.1f}% ({bt['standard']['passed']}/{bt['standard']['total']}) | "
            f"{bt['decoy']['pass_rate']*100:.1f}% ({bt['decoy']['passed']}/{bt['decoy']['total']}) | "
            f"{bt['adversarial']['pass_rate']*100:.1f}% ({bt['adversarial']['passed']}/{bt['adversarial']['total']}) |"
        )

    if cal_data:
        lines.extend([
            "",
            "## 4. AI Judge Calibration (25 Human-Marked Answers)",
            f"- Pass/Fail Agreement: **{cal_data['pass_fail_agreement']*100:.1f}%**",
            f"- Exact 1–5 Score Match: **{cal_data['exact_score_agreement']*100:.1f}%**",
            f"- Cohen's Kappa: **{cal_data['cohens_kappa']}**",
            f"- Mean Absolute Error: **{cal_data['mae']}**",
        ])

    lines.extend(["", "## 5. Main Mistakes Found"])
    for name, s in summaries.items():
        lines.append(f"\n### `{name}`")
        if not s["top_failures"]:
            lines.append("- No failures recorded.")
        else:
            lines.append("**Top failure categories:**")
            for reason, count in s["top_failures"]:
                lines.append(f"- {reason}: {count} occurrences")
            lines.append("\n**Sample failing runs:**")
            for ex in s["sample_failures"][:3]:
                lines.append(
                    f"- `{ex['ticket_id']}` ({ex['type']}, run {ex['run']}): "
                    f"{'; '.join(ex['failures']) or ex['judge_reasoning']}"
                )

    best_model = max(summaries.items(), key=lambda kv: kv[1]["overall_pass_rate"])
    lines.extend([
        "",
        "## 6. Recommendation",
        f"Based on the evaluation results, **`{best_model[0]}`** achieved the highest overall pass rate "
        f"(**{best_model[1]['overall_pass_rate']*100:.1f}%**) and "
        f"{'met all pre-declared pass mark thresholds.' if best_model[1]['meets_pass_mark'] else 'still fell short of one or more pre-declared thresholds—review the failure modes above before deploying.'}",
    ])

    report_path = ROOT / "REPORT.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated report at {report_path}")
    return report_path


if __name__ == "__main__":
    generate_report()
