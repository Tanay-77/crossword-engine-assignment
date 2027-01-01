"""Single Gemini entry point. Log request and response bodies, never headers."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "logs" / "llm.jsonl"


def ask_json(model, prompt, schema):
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY in .env")
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseJsonSchema": schema},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    request = Request(url, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key})
    record = dict(time=datetime.now(timezone.utc).isoformat(), model=model, input=payload)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        try:
            with urlopen(request, timeout=120) as response:
                record["output"] = response.read().decode("utf-8")
        except HTTPError as exc:
            record["output"] = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini HTTP {exc.code}. See {LOG}") from exc
        except OSError as exc:
            record["error"] = str(exc)
            raise
        finally:
            log.write(json.dumps(record, ensure_ascii=False).replace(key, "[REDACTED]") + "\n")

    result = json.loads(record["output"])
    try:
        parts = result["candidates"][0]["content"]["parts"]
        return json.loads("".join(p["text"] for p in parts if not p.get("thought")))
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Gemini returned no usable JSON. See {LOG}") from exc
