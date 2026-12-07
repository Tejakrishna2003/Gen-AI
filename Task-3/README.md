# Prompt Evaluation Harness

A lightweight, zero-dependency Python harness to evaluate a Module 2 prompt across **40 tickets** (30 original: 18 standard, 6 decoy, 6 adversarial; plus 10 Module 4 regression cases), **2 graders** (rule-based + AI judge), **25-answer judge calibration**, **3 runs per ticket**, and **2 models** (Gemini + Groq).

## Setup

1. Copy `.env.example` to `.env` and add your free API keys (`GEMINI_API_KEY` and `GROQ_API_KEY`).
2. Put your Module 2 prompt in `prompts/module2_prompt.txt` (a default AcmeCloud Support Triage prompt is included).
3. Review the locked thresholds in `PASS_MARK.md` and `eval_config.json`.

## Usage

```powershell
# 1. Verify the pipeline locally without API keys (dry-run)
py run_eval.py --dry-run
py generate_report.py

# 2. Calibrate the AI Judge against 25 human-marked answers
py calibration/calibrate_judge.py

# 3. Run the live evaluation (40 tickets x 3 runs x 2 models)
py run_eval.py

# 4. Generate the final report (REPORT.md)
py generate_report.py
```
