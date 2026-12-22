import json
from pathlib import Path
import ssl
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPBasicAuthHandler, HTTPPasswordMgrWithDefaultRealm, Request, build_opener, HTTPSHandler


ROOT = Path(__file__).resolve().parent.parent
VALUES = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
BASE = "https://127.0.0.1:18089/servicesNS/admin/search/saved/searches"
passwords = HTTPPasswordMgrWithDefaultRealm()
passwords.add_password(None, "https://127.0.0.1:18089/", "admin", VALUES["SPLUNK_ADMIN_PASSWORD"])
opener = build_opener(HTTPBasicAuthHandler(passwords), HTTPSHandler(context=ssl._create_unverified_context()))


def call(url: str, values: dict[str, str] | None = None) -> dict:
    payload = urlencode(values).encode() if values else None
    request = Request(url + "?output_mode=json", data=payload)
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    with opener.open(request, timeout=30) as response:
        return json.load(response)


for name, query, severity in (
    ("SIM — отказ API", 'index=main sourcetype="sim:docker" source="api" " 503 "', "5"),
    ("SIM — WAF блокирует поток запросов", 'index=main sourcetype="sim:docker" source="rate-guard" "WAF RATE BLOCK"', "3"),
):
    data = {
        "name": name,
        "search": query,
        "is_scheduled": "1",
        "cron_schedule": "* * * * *",
        "dispatch.earliest_time": "-10m",
        "dispatch.latest_time": "now",
        "alert_type": "number of events",
        "alert_comparator": "greater than",
        "alert_threshold": "0",
        "alert.severity": severity,
        "alert.track": "1",
        "alert.suppress": "1",
        "alert.suppress.period": "1h",
        "actions": "webhook",
        "action.webhook": "1",
        "action.webhook.param.url": "http://alert-receiver:18090/",
    }
    try:
        result = call(BASE, data)
    except HTTPError as exc:
        if exc.code != 409:
            raise
        data.pop("name")
        result = call(BASE + "/" + quote(name, safe=""), data)
    assert result.get("entry"), name
    print(f"Создано или обновлено: {name}")
