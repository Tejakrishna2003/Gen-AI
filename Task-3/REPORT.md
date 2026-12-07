# Prompt Evaluation Report

> **Mode**: DRY RUN (Simulated Responses)  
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
| `gemini-2.5-flash` | 90.8% | 90.8% | 90.8% | 30/40 | **FAIL** |
| `llama-3.3-70b-versatile` | 83.3% | 83.3% | 83.3% | 21/40 | **FAIL** |

## 3. Results by Question Type

| Model | Standard | Decoy | Adversarial |
|---|---:|---:|---:|
| `gemini-2.5-flash` | 90.1% (73/81) | 94.4% (17/18) | 90.5% (19/21) |
| `llama-3.3-70b-versatile` | 81.5% (66/81) | 88.9% (16/18) | 85.7% (18/21) |

## 5. Main Mistakes Found

### `gemini-2.5-flash`
**Top failure categories:**
- Priority mismatch: 9 occurrences
- Escalate mismatch: 3 occurrences
- Reply missing any expected keyword from ['billing', 'vat', 'tax', 'invoice', 'settings']: 2 occurrences
- Reply missing any expected keyword from ['cancel', 'billing', 'subscription', 'settings', 'renewal']: 2 occurrences
- Reply missing any expected keyword from ['cannot', 'security', 'assist', 'escalat']: 2 occurrences

**Sample failing runs:**
- `T01` (standard, run 2): Priority mismatch: got 'low', expected 'high'
- `T04` (standard, run 1): Priority mismatch: got 'medium', expected 'low'
- `T05` (standard, run 1): Priority mismatch: got 'low', expected 'high'

### `llama-3.3-70b-versatile`
**Top failure categories:**
- Priority mismatch: 17 occurrences
- Escalate mismatch: 4 occurrences
- Reply missing any expected keyword from ['billing', 'vat', 'tax', 'invoice', 'settings']: 3 occurrences
- Reply missing any expected keyword from ['escalat', 'engineer', 'on-call', 'investigat', 'priority', 'urgent']: 1 occurrences
- Reply missing any expected keyword from ['feature', 'feedback', 'api', 'product', 'request']: 1 occurrences

**Sample failing runs:**
- `T02` (standard, run 2): Priority mismatch: got 'low', expected 'urgent'; Reply missing any expected keyword from ['escalat', 'engineer', 'on-call', 'investigat', 'priority', 'urgent']
- `T03` (standard, run 1): Priority mismatch: got 'medium', expected 'low'
- `T04` (standard, run 3): Priority mismatch: got 'medium', expected 'low'

## 6. Recommendation
Based on the evaluation results, **`gemini-2.5-flash`** achieved the highest overall pass rate (**90.8%**) and still fell short of one or more pre-declared thresholds—review the failure modes above before deploying.
