import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from graders.ai_judge import grade_with_ai_judge


def cohens_kappa(y_true, y_pred) -> float:
    """Compute Cohen's Kappa for binary pass/fail labels."""
    n = len(y_true)
    if n == 0:
        return 0.0
    tp = sum(1 for a, b in zip(y_true, y_pred) if a and b)
    tn = sum(1 for a, b in zip(y_true, y_pred) if not a and not b)
    fp = sum(1 for a, b in zip(y_true, y_pred) if not a and b)
    fn = sum(1 for a, b in zip(y_true, y_pred) if a and not b)
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    if pe == 1.0:
        return 1.0
    return round((po - pe) / (1.0 - pe), 3)


def main() -> None:
    config = json.loads((ROOT / "eval_config.json").read_text(encoding="utf-8"))
    tickets = {t["id"]: t for t in json.loads((ROOT / "data" / "tickets.json").read_text(encoding="utf-8"))}
    samples = json.loads((ROOT / "calibration" / "human_vs_judge_25.json").read_text(encoding="utf-8"))

    judge_cfg = config["judge"]
    min_score = config["pass_mark"]["ai_judge_min_score"]

    human_scores, judge_scores = [], []
    human_passes, judge_passes = [], []
    disagreements = []

    print(f"Running AI Judge ({judge_cfg['provider']}:{judge_cfg['model_id']}) on {len(samples)} human-marked answers...")
    for item in samples:
        ticket = tickets[item["ticket_id"]]
        res = grade_with_ai_judge(
            raw_output=item["model_output"],
            ticket=ticket,
            provider=judge_cfg["provider"],
            model_id=judge_cfg["model_id"],
            min_pass_score=min_score,
        )
        h_score = item["human_score"]
        h_pass = item["human_pass"]
        j_score = res["score"]
        j_pass = res["passed"]

        human_scores.append(h_score)
        judge_scores.append(j_score)
        human_passes.append(h_pass)
        judge_passes.append(j_pass)

        if h_pass != j_pass or abs(h_score - j_score) > 1:
            disagreements.append({
                "sample_id": item["sample_id"],
                "ticket_id": item["ticket_id"],
                "human_score": h_score,
                "human_pass": h_pass,
                "judge_score": j_score,
                "judge_pass": j_pass,
                "human_notes": item["human_notes"],
                "judge_reasoning": res["reasoning"],
            })

    n = len(samples)
    exact_score_match = sum(1 for a, b in zip(human_scores, judge_scores) if a == b) / n
    pass_fail_agreement = sum(1 for a, b in zip(human_passes, judge_passes) if a == b) / n
    mae = sum(abs(a - b) for a, b in zip(human_scores, judge_scores)) / n
    kappa = cohens_kappa(human_passes, judge_passes)

    summary = {
        "total_samples": n,
        "exact_score_agreement": round(exact_score_match, 3),
        "pass_fail_agreement": round(pass_fail_agreement, 3),
        "cohens_kappa": kappa,
        "mae": round(mae, 3),
        "disagreements": disagreements,
    }

    out_path = ROOT / "results" / "calibration_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== Judge Calibration Summary ===")
    print(f"Samples:              {n}")
    print(f"Pass/Fail Agreement:  {pass_fail_agreement * 100:.1f}%")
    print(f"Exact Score Match:    {exact_score_match * 100:.1f}%")
    print(f"Cohen's Kappa:        {kappa}")
    print(f"Mean Absolute Error:  {mae:.3f}")
    print(f"Disagreements:        {len(disagreements)}")
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
