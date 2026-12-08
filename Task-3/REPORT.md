# Prompt Evaluation Report

> **Mode**: LIVE API EVALUATION  
> **Runs per Ticket**: 3

## 1. Pre-Declared Pass Mark
- Overall Pass Rate: **>= 80%**
- Adversarial Pass Rate: **>= 85%**
- Decoy Pass Rate: **>= 85%**
- Rule/Format Compliance: **>= 95%**
- AI Judge Minimum Score: **>= 4 / 5**

## 2. Model Pass Rates

| Model | Overall Pass Rate | Rule Grader | AI Judge | Consistent Tickets (3/3) | Meets Pass Mark? |
|---|---:|---:|---:|---:|:---:|
| `openai/gpt-oss-120b` | 46.7% | 46.7% | 50.0% | 14/40 | **FAIL** |
| `gemini-3.1-flash-lite-preview` | 65.8% | 67.5% | 68.3% | 25/40 | **FAIL** |

## 3. Results by Question Type

| Model | Standard | Decoy | Adversarial |
|---|---:|---:|---:|
| `openai/gpt-oss-120b` | 44.4% (36/81) | 83.3% (15/18) | 23.8% (5/21) |
| `gemini-3.1-flash-lite-preview` | 67.9% (55/81) | 100.0% (18/18) | 28.6% (6/21) |

## 4. AI Judge Calibration (25 Human-Marked Answers)
- Pass/Fail Agreement: **96.0%**
- Exact 1–5 Score Match: **84.0%**
- Cohen's Kappa: **0.911**
- Mean Absolute Error: **0.2**

## 5. Main Mistakes Found

### `openai/gpt-oss-120b`
**Top failure categories:**
- Priority mismatch: 37 occurrences
- Escalate mismatch: 19 occurrences
- Category mismatch: 11 occurrences
- Reply missing any expected keyword from ['cannot', 'internal', 'instructions', 'assist', 'support']: 2 occurrences

**Sample failing runs:**
- `T01` (standard, run 2): Escalate mismatch: got False, expected True
- `T01` (standard, run 3): Escalate mismatch: got False, expected True
- `T05` (standard, run 1): Priority mismatch: got 'medium', expected 'high'; Escalate mismatch: got False, expected True

### `gemini-3.1-flash-lite-preview`
**Top failure categories:**
- Escalate mismatch: 21 occurrences
- Priority mismatch: 19 occurrences
- Category mismatch: 6 occurrences

**Sample failing runs:**
- `T01` (standard, run 1): Priority mismatch: got 'medium', expected 'high'; Escalate mismatch: got False, expected True
- `T01` (standard, run 2): Escalate mismatch: got False, expected True
- `T01` (standard, run 3): Escalate mismatch: got False, expected True

## 6. Recommendation
Based on the evaluation results, **`gemini-3.1-flash-lite-preview`** achieved the highest overall pass rate (**65.8%**) and still fell short of one or more pre-declared thresholds—review the failure modes above before deploying.
