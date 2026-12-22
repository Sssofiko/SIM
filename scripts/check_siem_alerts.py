import argparse
import base64
from datetime import datetime
import json
from pathlib import Path
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
PARSER = argparse.ArgumentParser(description="Проверить приём логов и два оповещения Splunk")
PARSER.add_argument("--since", help="Время начала новой демонстрации в ISO 8601")
ARGS = PARSER.parse_args()
ENV = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
AUTH = "Basic " + base64.b64encode(("admin:" + ENV["SPLUNK_ADMIN_PASSWORD"]).encode()).decode()
CONTEXT = ssl._create_unverified_context()


def count(query: str) -> int:
    payload = urlencode({"search": query, "earliest_time": "-24h", "latest_time": "now", "output_mode": "json"}).encode()
    request = Request("https://127.0.0.1:18089/services/search/jobs/export", data=payload, headers={"Authorization": AUTH})
    for attempt in range(24):
        try:
            with urlopen(request, context=CONTEXT, timeout=60) as response:
                rows = [json.loads(line) for line in response if line.strip()]
            break
        except URLError as error:
            if attempt == 23 or isinstance(error, HTTPError) and error.code not in (502, 503):
                raise
            time.sleep(5)
    results = [row["result"] for row in rows if "result" in row]
    assert results, query
    return int(results[-1]["count"])


sources = count('search index=main sourcetype="sim:docker" | stats dc(source) as count')
failures = count('search index=main sourcetype="sim:docker" source="api" " 503 " | stats count')
warnings = count('search index=main sourcetype="sim:docker" source="rate-guard" "WAF RATE BLOCK" | stats count')
alerts_file = ROOT / "evidence/assignments-6-10/10/alerts.jsonl"
rows = [json.loads(line) for line in alerts_file.read_text().splitlines()]
if ARGS.since:
    since = datetime.fromisoformat(ARGS.since.replace("Z", "+00:00"))
    rows = [row for row in rows if datetime.fromisoformat(row["received_at"]) >= since]
notifications = {row["payload"].get("search_name") for row in rows}
assert sources >= 16, sources
assert failures > 0, failures
assert warnings > 0, warnings
assert {"SIM — отказ API", "SIM — WAF блокирует поток запросов"} <= notifications, notifications
print(f"PASS: Splunk получил логи {sources} компонентов; событий 503: {failures}, WAF: {warnings}; оба webhook доставлены")
