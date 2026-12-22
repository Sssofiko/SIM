import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import ssl
import subprocess
import sys
import time
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
COMPOSE = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.secure.yaml", "-f", "compose.monitoring.yaml"]


def load_local_env() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


def request(url: str, payload: bytes, headers: dict[str, str], insecure_local_tls: bool = False) -> bytes:
    context = ssl._create_unverified_context() if insecure_local_tls else None
    with urlopen(Request(url, data=payload, headers=headers), timeout=20, context=context) as response:
        return response.read()


def records(tail: int, values: dict[str, str], since: float | None = None):
    output = subprocess.check_output(COMPOSE + ["ps", "-a", "--format", "json"], cwd=ROOT, text=True)
    containers = [json.loads(line) for line in output.splitlines()]
    secrets = [value for key, value in values.items() if any(token in key for token in ("PASSWORD", "TOKEN", "SECRET", "COOKIE")) and value]
    for container in containers:
        service = container["Service"]
        command = ["docker", "logs", "--timestamps"]
        command += ["--since", str(since)] if since is not None else ["--tail", str(tail)]
        logs = subprocess.run(command + [container["Name"]], capture_output=True, text=True, check=True)
        raw = logs.stdout + logs.stderr
        for line in raw.splitlines():
            if re.search(r"authorization|basic\s+[A-Za-z0-9+/=]+", line, re.IGNORECASE):
                continue
            stamp, _, message = line.partition(" ")
            for secret in secrets:
                message = message.replace(secret, "[REDACTED]")
            if not message.strip():
                continue
            try:
                timestamp = datetime.fromisoformat(re.sub(r"Z$", "+00:00", stamp)).timestamp()
            except ValueError:
                timestamp = None
            yield {"service": service, "container": container["Name"], "message": message, "timestamp": timestamp}


def send(mode: str, batch: list[dict], values: dict[str, str]) -> None:
    if mode == "splunk":
        events = []
        for row in batch:
            event = {"host": row["container"], "source": row["service"], "sourcetype": "sim:docker", "event": row["message"]}
            if row["timestamp"] is not None:
                event["time"] = row["timestamp"]
            events.append(json.dumps(event, ensure_ascii=False))
        result = json.loads(request("https://127.0.0.1:18088/services/collector/event", "\n".join(events).encode(), {"Authorization": f"Splunk {values['SPLUNK_HEC_TOKEN']}", "Content-Type": "application/json"}, True))
        if result.get("code") != 0:
            raise RuntimeError(f"Splunk HEC error: {result}")
    elif mode == "elk":
        for row in batch:
            result = request("http://127.0.0.1:18081", json.dumps(row, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
    elif mode == "graylog":
        for row in batch:
            event = {"version": "1.1", "host": row["container"], "short_message": row["message"][:250], "full_message": row["message"], "_service": row["service"]}
            if row["timestamp"] is not None:
                event["timestamp"] = row["timestamp"]
            request("http://127.0.0.1:12202/gelf", json.dumps(event, ensure_ascii=False).encode(), {"Content-Type": "application/json"})


def ensure_kibana_data_view() -> None:
    base = "http://127.0.0.1:15601/api/data_views"
    for attempt in range(10):
        try:
            with urlopen(base, timeout=5) as response:
                views = json.load(response).get("data_view", [])
            if not any(view.get("title") == "sim-logs-*" for view in views):
                body = {"data_view": {"title": "sim-logs-*", "name": "SIM Docker logs", "timeFieldName": "@timestamp"}}
                request(base + "/data_view", json.dumps(body).encode(), {"Content-Type": "application/json", "kbn-xsrf": "sim"})
            print("Kibana: представление SIM Docker logs готово")
            return
        except Exception:
            if attempt == 9:
                raise
            time.sleep(2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Передать реальные Docker-логи в выбранную систему мониторинга ИБ")
    parser.add_argument("mode", choices=["splunk", "elk", "graylog"])
    parser.add_argument("--tail", type=int, default=5)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    values = load_local_env()
    seen = set()
    since = None
    while True:
        next_since = datetime.now(timezone.utc).timestamp() - 1
        counts = Counter()
        batch = []
        for row in records(args.tail, values, since):
            key = (row["container"], row["timestamp"], row["message"])
            if key in seen:
                continue
            seen.add(key)
            batch.append(row)
            counts[row["service"]] += 1
            if len(batch) >= 50:
                send(args.mode, batch, values)
                batch.clear()
        if batch:
            send(args.mode, batch, values)
        print(f"{args.mode}: отправлено {sum(counts.values())} строк из {len(counts)} контейнеров", flush=True)
        for service, count in sorted(counts.items()):
            print(f"  {service}: {count}", flush=True)
        if not args.follow:
            if args.mode == "elk":
                ensure_kibana_data_view()
            break
        since = next_since
        if len(seen) > 20000:
            seen.clear()
        time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Экспорт не выполнен: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
