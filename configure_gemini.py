import getpass, json, os
from pathlib import Path
from gemini_key_store import store_api_key
from gemini_live_smoke import run_live_test

print("TradeCheck Gemini setup — API key input is hidden.")
print("Create a key at https://aistudio.google.com/apikey")
key = getpass.getpass("Paste Gemini API key: ").strip()
if not key:
    raise SystemExit("No key entered.")

os.environ["GEMINI_API_KEY"] = key
report = run_live_test()
if report.get("api_connected"):
    store_api_key(key)
    print("SUCCESS: API key encrypted with Windows DPAPI and saved for this Windows account.")
else:
    print("NOT SAVED: live API test failed.")

output = Path(__file__).resolve().parent / "results" / "gemini_live_api_smoke.json"
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k != "transcription"}, indent=2))
print(f"Report saved to: {output}")
