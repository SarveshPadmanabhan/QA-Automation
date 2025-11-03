import os
import csv
import json
import time
from datetime import datetime
from difflib import SequenceMatcher
import re
from typing import Tuple, Dict, Any, List
from json import JSONDecodeError

import requests
try:
    # Load env from parent project root (E:\QA\.env) and local dir as fallbacks.
    from dotenv import load_dotenv, find_dotenv  # type: ignore
    BASE_DIR = os.path.dirname(__file__)
    ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, os.pardir))
    candidate_paths = [
        os.path.join(ROOT_DIR, ".env"),    # E:\QA\.env
        os.path.join(BASE_DIR, ".env"),    # E:\QA\QA Test\.env (optional)
        os.path.join(BASE_DIR, ".env", ".env"),
        ".env",
        find_dotenv(usecwd=True),
    ]
    loaded = False
    for candidate in candidate_paths:
        if candidate and isinstance(candidate, str) and os.path.isfile(candidate):
            load_dotenv(dotenv_path=candidate, override=True)
            loaded = True
            break
    # Manual fallback parse if still missing
    if not os.getenv("GEMINI_API_KEY"):
        for candidate in candidate_paths:
            if candidate and isinstance(candidate, str) and os.path.isfile(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip().startswith("GEMINI_API_KEY="):
                                os.environ["GEMINI_API_KEY"] = line.split("=", 1)[1].strip()
                                loaded = True
                                break
                    if loaded:
                        break
                except Exception:
                    pass
except Exception:
    pass


# Gemini configuration via environment variables
# MODEL examples: "gemini-1.5-flash", "gemini-1.5-pro"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", "")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
THRESHOLD = float(os.getenv("THRESHOLD", "60"))  # default 60%
PROMPT_STYLE = os.getenv(
    "PROMPT_STYLE",
    "Please reply with a short, concise phrase only, without extra punctuation.",
)


def normalize(text: str) -> str:
    t = text.lower()
    # Remove all non-word, non-space characters (punctuation, symbols)
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    # Collapse whitespace
    t = re.sub(r"\s+", " ", t).strip()
    return t


def similar(a: str, b: str) -> float:
    return round(SequenceMatcher(None, normalize(a), normalize(b)).ratio() * 100, 2)


def load_tests(path: str) -> List[Dict[str, Any]]:
    try:
        with open(os.path.join(os.path.dirname(__file__), path), "r", encoding="utf-8") as f:
            return json.load(f)
    except JSONDecodeError as e:
        raise RuntimeError(
            f"Invalid JSON in {path}: {e.msg} (line {e.lineno}, column {e.colno})"
        )


def extract_text_from_gemini(response_json: Dict[str, Any]) -> str:
    try:
        candidates = response_json.get("candidates", [])
        if not candidates:
            return str(response_json)
        parts = candidates[0].get("content", {}).get("parts", [])
        texts = [p.get("text", "") for p in parts if isinstance(p, dict)]
        return " ".join(t for t in texts if t).strip() or str(response_json)
    except Exception:
        return str(response_json)


def call_gemini(query: str) -> Tuple[str, float, Dict[str, Any]]:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "Missing GEMINI_API_KEY/GOOGLE_API_KEY environment variable for Gemini API."
        )

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": f"{PROMPT_STYLE}\n\nUser: {query}"}
                ]
            }
        ]
    }

    start = time.time()
    resp = requests.post(
        GEMINI_URL,
        params={"key": GEMINI_API_KEY},
        json=payload,
        timeout=60,
    )
    latency = time.time() - start
    if not resp.ok:
        snippet = resp.text[:500]
        return (
            f"HTTP {resp.status_code}: {snippet}",
            latency,
            {"status": resp.status_code, "text": snippet},
        )
    try:
        output = resp.json()
    except Exception:
        output = {"error": f"Non-JSON response: {resp.text[:200]}"}

    reply = extract_text_from_gemini(output)
    return reply, latency, output


def main() -> None:
    tests = load_tests("test_cases.json")
    results: List[Dict[str, Any]] = []
    failures = 0

    for t in tests:
        query = t["query"]
        expected = t["expected"]

        try:
            reply, latency, raw = call_gemini(query)
        except Exception as e:
            reply = f"REQUEST_ERROR: {e}"
            latency = 0.0
            raw = {"error": str(e)}

        score = similar(reply, expected)
        # Keyword/substring rule
        expected_norm = normalize(expected)
        reply_norm = normalize(reply)
        keyword_pass = expected_norm and expected_norm in reply_norm
        status = "PASS" if (score >= THRESHOLD or keyword_pass) else "FAIL"
        if status == "FAIL":
            failures += 1

        results.append(
            {
                "id": t["id"],
                "query": query,
                "expected": expected,
                "actual": reply,
                "similarity": score,
                "status": status,
                "latency": round(latency, 2),
            }
        )

        time.sleep(0.2)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_name = os.path.join(os.path.dirname(__file__), f"results_{ts}.csv")
    with open(csv_name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    # Console summary
    total = len(results)
    passed = total - failures
    pass_rate = round((passed / total) * 100, 1) if total else 0.0
    print(f"\nTest completed. Results saved in {csv_name}")
    print(
        f"Model: {GEMINI_MODEL}  Threshold: {THRESHOLD}%  Total: {total}  Passed: {passed}  Failed: {failures}  Pass%: {pass_rate}"
    )


if __name__ == "__main__":
    main()


