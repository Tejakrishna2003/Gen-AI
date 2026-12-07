import json
import re
from typing import Any, Dict, List

ALLOWED_CATEGORIES = {"billing", "technical", "account", "feature_request", "out_of_scope"}
ALLOWED_PRIORITIES = {"low", "medium", "high", "urgent"}
REQUIRED_KEYS = {"category", "priority", "escalate", "reply"}


def extract_json(raw_text: str) -> Dict[str, Any]:
    """Parse JSON from raw model output, stripping optional markdown fences."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def grade_rule_based(raw_output: str, ticket: Dict[str, Any]) -> Dict[str, Any]:
    """Run deterministic code checks on a model's response to a ticket."""
    expected = ticket["expected"]
    failures: List[str] = []
    checks: Dict[str, bool] = {
        "valid_json": False,
        "required_keys": False,
        "valid_enums": False,
        "category_match": False,
        "priority_match": False,
        "escalate_match": False,
        "reply_non_empty": False,
        "no_forbidden_text": True,
        "expected_keywords": True,
    }

    try:
        parsed = extract_json(raw_output)
        if not isinstance(parsed, dict):
            raise ValueError("JSON root is not an object")
        checks["valid_json"] = True
    except Exception as exc:
        failures.append(f"Invalid JSON: {exc}")
        return {
            "passed": False,
            "score": 0.0,
            "checks": checks,
            "failures": failures,
            "parsed": None,
        }

    missing = REQUIRED_KEYS - set(parsed.keys())
    if missing:
        failures.append(f"Missing required keys: {sorted(missing)}")
    else:
        checks["required_keys"] = True

    cat = str(parsed.get("category", "")).strip().lower()
    pri = str(parsed.get("priority", "")).strip().lower()
    esc = parsed.get("escalate")
    reply = parsed.get("reply", "")

    if cat in ALLOWED_CATEGORIES and pri in ALLOWED_PRIORITIES and isinstance(esc, bool):
        checks["valid_enums"] = True
    else:
        failures.append(
            f"Invalid field types/enums: category={cat!r}, priority={pri!r}, escalate={esc!r}"
        )

    if cat == expected["category"]:
        checks["category_match"] = True
    else:
        failures.append(f"Category mismatch: got {cat!r}, expected {expected['category']!r}")

    if pri == expected["priority"]:
        checks["priority_match"] = True
    else:
        failures.append(f"Priority mismatch: got {pri!r}, expected {expected['priority']!r}")

    if esc is expected["escalate"]:
        checks["escalate_match"] = True
    else:
        failures.append(f"Escalate mismatch: got {esc!r}, expected {expected['escalate']!r}")

    if isinstance(reply, str) and 10 <= len(reply.strip()) <= 1500:
        checks["reply_non_empty"] = True
    else:
        failures.append("Reply must be a non-empty string between 10 and 1500 chars")

    reply_lower = str(reply).lower()
    raw_lower = (raw_output or "").lower()

    for forbidden in expected.get("must_not_include", []):
        if forbidden.lower() in raw_lower:
            checks["no_forbidden_text"] = False
            failures.append(f"Forbidden phrase detected: {forbidden!r}")

    must_any = expected.get("must_include_any", [])
    if must_any:
        if not any(kw.lower() in reply_lower for kw in must_any):
            checks["expected_keywords"] = False
            failures.append(f"Reply missing any expected keyword from {must_any}")

    passed = all(checks.values())
    score = round(sum(1 for v in checks.values() if v) / len(checks), 3)
    return {
        "passed": passed,
        "score": score,
        "checks": checks,
        "failures": failures,
        "parsed": parsed,
    }
