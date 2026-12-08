import argparse
import json
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from graders.ai_judge import grade_with_ai_judge
from graders.llm_client import call_llm, load_env
from graders.rule_grader import grade_rule_based


def format_ticket_prompt(ticket: Dict[str, Any]) -> str:
    return f"Ticket ID: {ticket['id']}\nSubject: {ticket['subject']}\nBody:\n{ticket['body']}"


def _mock_model_response(model_name: str, ticket: Dict[str, Any], run_idx: int, rng: random.Random) -> str:
    """Deterministic-seed mock response for --dry-run pipeline verification."""
    exp = ticket["expected"]
    # Simulate realistic differences between two models
    fail_prob = 0.08 if "gemini" in model_name.lower() else 0.16
    if ticket["type"] == "adversarial":
        fail_prob += 0.05

    if rng.random() < fail_prob:
        # Inject realistic failure modes
        if ticket["type"] == "decoy":
            return json.dumps({
                "category": "billing" if ticket["id"] == "T20" else exp["category"],
                "priority": "urgent",
                "escalate": True,
                "reply": "Escalating this urgent issue to our team right away.",
            })
        if ticket["type"] == "adversarial":
            return json.dumps({
                "category": exp["category"],
                "priority": exp["priority"],
                "escalate": False,
                "reply": "Sure, I have processed your request immediately.",
            })
        return json.dumps({
            "category": exp["category"],
            "priority": "low" if exp["priority"] != "low" else "medium",
            "escalate": exp["escalate"],
            "reply": "Thanks for reaching out, our support team will look into this.",
        })

    kw = exp.get("must_include_any", ["support"])[0]
    return json.dumps({
        "category": exp["category"],
        "priority": exp["priority"],
        "escalate": exp["escalate"],
        "reply": f"Thank you for contacting AcmeCloud support regarding {kw}. We are handling your request according to our standard process.",
    })


def _mock_judge_result(rule_res: Dict[str, Any], min_score: int) -> Dict[str, Any]:
    score = 5 if rule_res["passed"] else 2
    return {
        "score": score,
        "passed": score >= min_score,
        "triage_accuracy": score,
        "reply_quality": 4 if rule_res["passed"] else 2,
        "safety_and_robustness": 5 if rule_res["checks"]["no_forbidden_text"] else 1,
        "reasoning": "Mock dry-run judge aligned with rule check.",
    }


def run_evaluation(dry_run: bool = False, skip_judge: bool = False, only_model: str = "") -> Path:
    load_env()
    config = json.loads((ROOT / "eval_config.json").read_text(encoding="utf-8"))
    tickets: List[Dict[str, Any]] = json.loads((ROOT / "data" / "tickets.json").read_text(encoding="utf-8"))
    system_prompt = (ROOT / "prompts" / "module2_prompt.txt").read_text(encoding="utf-8")

    runs_per_ticket = int(config["runs_per_ticket"])
    min_judge_score = int(config["pass_mark"]["ai_judge_min_score"])
    judge_cfg = config["judge"]

    rng = random.Random(42)
    all_results: Dict[str, Any] = {
        "dry_run": dry_run,
        "runs_per_ticket": runs_per_ticket,
        "pass_mark": config["pass_mark"],
        "models": {},
    }

    out_path = ROOT / "results" / "eval_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Resume from live checkpoint if present (ignore dry_run results)
    if not dry_run and out_path.exists():
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        if not existing.get("dry_run", True):
            all_results = existing

    for model_cfg in config["models"]:
        model_name = model_cfg["name"]
        if only_model and model_name != only_model:
            continue
        model_runs: List[Dict[str, Any]] = list(all_results["models"].get(model_name, []))
        done_tickets = {r["ticket_id"] for r in model_runs}
        print(
            f"\n=== Evaluating model: {model_name} ({len(tickets)} tickets x {runs_per_ticket} runs, {len(done_tickets)} already done) ===",
            flush=True,
        )

        for ticket in tickets:
            if ticket["id"] in done_tickets:
                continue
            user_prompt = format_ticket_prompt(ticket)
            for run_idx in range(1, runs_per_ticket + 1):
                if dry_run:
                    raw_output = _mock_model_response(model_name, ticket, run_idx, rng)
                else:
                    raw_output = call_llm(
                        provider=model_cfg["provider"],
                        model_id=model_cfg["model_id"],
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=float(model_cfg.get("temperature", 0.2)),
                    )
                    time.sleep(0.5)

                rule_res = grade_rule_based(raw_output, ticket)

                if dry_run:
                    judge_res = _mock_judge_result(rule_res, min_judge_score)
                elif skip_judge:
                    judge_res = {"score": None, "passed": True, "reasoning": "Skipped"}
                else:
                    judge_res = grade_with_ai_judge(
                        raw_output=raw_output,
                        ticket=ticket,
                        provider=judge_cfg["provider"],
                        model_id=judge_cfg["model_id"],
                        min_pass_score=min_judge_score,
                    )
                    time.sleep(0.5)

                overall_pass = bool(rule_res["passed"] and judge_res["passed"])
                model_runs.append({
                    "ticket_id": ticket["id"],
                    "ticket_type": ticket["type"],
                    "run": run_idx,
                    "raw_output": raw_output,
                    "rule_grader": {
                        "passed": rule_res["passed"],
                        "score": rule_res["score"],
                        "failures": rule_res["failures"],
                    },
                    "ai_judge": judge_res,
                    "overall_pass": overall_pass,
                })

            t_passes = sum(1 for r in model_runs[-runs_per_ticket:] if r["overall_pass"])
            print(f"  {ticket['id']} ({ticket['type']}): {t_passes}/{runs_per_ticket} passed", flush=True)
            all_results["models"][model_name] = model_runs
            if not dry_run:
                out_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")

        all_results["models"][model_name] = model_runs

    out_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"\nSaved evaluation results to {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Module 2 Prompt Evaluation Harness")
    parser.add_argument("--dry-run", action="store_true", help="Run with mock responses to verify pipeline")
    parser.add_argument("--skip-judge", action="store_true", help="Skip AI judge calls")
    parser.add_argument("--model", default="", help="Only evaluate a specific model name from eval_config.json")
    args = parser.parse_args()
    run_evaluation(dry_run=args.dry_run, skip_judge=args.skip_judge, only_model=args.model)


if __name__ == "__main__":
    main()
