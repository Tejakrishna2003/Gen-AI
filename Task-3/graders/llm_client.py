import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional


def load_env(env_path: Optional[Path] = None) -> None:
    """Load key=value pairs from .env into os.environ if not already set."""
    path = env_path or Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def call_llm(
    provider: str,
    model_id: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_retries: int = 6,
) -> str:
    """Call Gemini (Google AI Studio) or Groq REST API with basic retry/backoff."""
    load_env()
    provider = provider.lower()

    for attempt in range(max_retries):
        try:
            if provider == "gemini":
                return _call_gemini(model_id, system_prompt, user_prompt, temperature)
            if provider == "groq":
                return _call_groq(model_id, system_prompt, user_prompt, temperature)
            raise ValueError(f"Unsupported provider: {provider}")
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="replace")
            if err.code == 429 and attempt < max_retries - 1:
                m = re.search(r'"retryDelay"\s*:\s*"(\d+)s"', body)
                if m and int(m.group(1)) > 120:
                    raise RuntimeError(f"{provider} daily quota exhausted (retryDelay={m.group(1)}s): {body}") from err
                wait_s = min(65, int(m.group(1)) + 2) if m else min(60, 15 * (attempt + 1))
                time.sleep(wait_s)
                continue
            if err.code in (500, 502, 503, 504) and attempt < max_retries - 1:
                time.sleep(2 ** attempt + 1)
                continue
            raise RuntimeError(f"{provider} HTTP {err.code}: {body}") from err
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt + 1)
                continue
            raise RuntimeError(f"{provider} transient error: {err}") from err

    raise RuntimeError(f"Failed after {max_retries} attempts")


def _call_gemini(model_id: str, system_prompt: str, user_prompt: str, temperature: float) -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env or environment variables.")

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_id}:generateContent?key={api_key}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": temperature},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "PromptEvalHarness/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {data}")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip()


def _call_groq(model_id: str, system_prompt: str, user_prompt: str, temperature: float) -> str:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set. Add it to .env or environment variables.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": model_id,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "PromptEvalHarness/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(f"Groq returned no choices: {data}")
    return choices[0]["message"]["content"].strip()
