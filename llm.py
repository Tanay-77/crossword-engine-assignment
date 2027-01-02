"""Single Gemini entry point. Log request and response bodies, never headers."""

import hashlib
import json
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import count
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "logs" / "llm.jsonl"
_session = ContextVar("checkpoints", default=None)


@contextmanager
def checkpoints(folder):
    """Replay only matching calls in this run, round and phase, in order."""
    folder.mkdir(parents=True, exist_ok=True)
    token = _session.set((folder, count(1)))
    try:
        yield
    finally:
        _session.reset(token)


def _retry_delay(body):
    try:
        details = json.loads(body)["error"]["details"]
        if any(str(v.get("quotaValue")) == "0"
               for d in details for v in d.get("violations", [])):
            return None
        for detail in details:
            if "retryDelay" in detail:
                seconds = float(detail["retryDelay"].removesuffix("s"))
                if seconds >= 0:
                    return int(seconds) + 1
        if any("perday" in v.get("quotaId", "").lower()
               for d in details for v in d.get("violations", [])):
            return 3600
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return 61


def ask_json(model, prompt, schema, *, temperature=None):
    session = _session.get()
    if session is None:
        return _request(model, prompt, schema, temperature)
    folder, sequence = session
    path = folder / f"{next(sequence):03d}.json"
    request = json.dumps([model, prompt, schema, temperature], sort_keys=True)
    digest = hashlib.sha256(request.encode()).hexdigest()
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["request"] != digest:
            raise ValueError(f"Request changed since checkpoint {path}")
        return saved["response"]
    result = _request(model, prompt, schema, temperature)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(request=digest, response=result)), encoding="utf-8")
    temp.replace(path)
    return result


def _request(model, prompt, schema, temperature):
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY in .env")
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseJsonSchema": schema},
    }
    if temperature is not None:
        payload["generationConfig"]["temperature"] = temperature
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    request = Request(url, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key})
    LOG.parent.mkdir(parents=True, exist_ok=True)
    for attempt in count(1):
        record = dict(time=datetime.now(timezone.utc).isoformat(), model=model, input=payload)
        try:
            with urlopen(request, timeout=120) as response:
                record["output"] = response.read().decode("utf-8")
            break
        except HTTPError as exc:
            record["output"] = exc.read().decode("utf-8", errors="replace")
            if exc.code != 429:
                raise RuntimeError(f"Gemini HTTP {exc.code}. See {LOG}") from exc
            delay = _retry_delay(record["output"])
            if delay is None:
                raise RuntimeError(f"Gemini HTTP 429: quota exceeded. Check usage or limits. See {LOG}") from exc
        except OSError as exc:
            record["error"] = str(exc)
            raise
        finally:
            with LOG.open("a", encoding="utf-8") as log:
                log.write(json.dumps(record, ensure_ascii=False).replace(key, "[REDACTED]") + "\n")
        print(f"Gemini rate limit. Retrying in {delay}s (retry {attempt}).", file=sys.stderr)
        time.sleep(delay)

    result = json.loads(record["output"])
    try:
        parts = result["candidates"][0]["content"]["parts"]
        return json.loads("".join(p["text"] for p in parts if not p.get("thought")))
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Gemini returned no usable JSON. See {LOG}") from exc
