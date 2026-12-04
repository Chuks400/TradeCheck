"""Verify Gemini credentials without generating content or spending OCR quota."""
import getpass
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from gemini_key_store import store_api_key

MODEL = os.getenv("GEMINI_OCR_MODEL", "gemini-3.8-flash")
MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
TIMEOUT_SECONDS = 15


def verify_key_and_model(api_key: str) -> dict:
    request = urllib.request.Request(
        MODELS_URL,
        headers={"x-goog-api-key": api_key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read(1_000_000).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {"ok": False, "reason": "AUTH", "message": "Google rejected the API key or project permissions (HTTP %s)." % exc.code}
        if exc.code == 429:
            return {"ok": False, "reason": "QUOTA", "message": "Google rate-limited the Models API check (HTTP 429). No OCR request was made."}
        return {"ok": False, "reason": "HTTP", "message": "Models API returned HTTP %s. No OCR request was made." % exc.code}
    except (TimeoutError, OSError, urllib.error.URLError) as exc:
        return {"ok": False, "reason": "NETWORK", "message": "Could not complete the lightweight Models API check within %s seconds (%s). No OCR request was made." % (TIMEOUT_SECONDS, type(exc).__name__)}
    except (ValueError, UnicodeError):
        return {"ok": False, "reason": "RESPONSE", "message": "Google returned an unreadable Models API response. No OCR request was made."}

    models = payload.get("models", []) if isinstance(payload, dict) else []
    supported = []
    for item in models:
        name = item.get("name", "") if isinstance(item, dict) else ""
        methods = item.get("supportedGenerationMethods", []) if isinstance(item, dict) else []
        if name.startswith("models/") and "generateContent" in methods:
            supported.append(name.split("/", 1)[1])
    if MODEL not in supported:
        return {"ok": False, "reason": "MODEL", "message": "API key authenticated, but model '%s' is not listed as supporting generateContent for this key. Available Flash models: %s" % (MODEL, ", ".join(x for x in supported if "flash" in x.lower()) or "none listed"), "authenticated": True}
    return {"ok": True, "authenticated": True, "model_available": True, "model": MODEL, "models_listed": len(models)}


print("TradeCheck Gemini setup — API key input is hidden.")
print("This step checks key access and model availability only; it does NOT send a document or generate content.")
key = getpass.getpass("Paste your NEW Gemini API key: ").strip()
if not key:
    raise SystemExit("No key entered. Nothing was saved.")

result = verify_key_and_model(key)
print(json.dumps(result, indent=2))
if result.get("ok"):
    store_api_key(key)
    print("SUCCESS: API key encrypted with Windows DPAPI and saved for this Windows account.")
    print("Gemini OCR remains OFF by default. No OCR quota was used by this verification step.")
else:
    print("NOT SAVED: verification failed. No OCR request was made and the key was not stored.")
    raise SystemExit(1)
