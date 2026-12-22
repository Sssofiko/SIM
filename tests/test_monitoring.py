import json
import time
from urllib.request import urlopen


def get_json(url: str) -> dict:
    with urlopen(url, timeout=10) as response:
        return json.load(response)


def main() -> None:
    required = {"api", "worker", "rate-guard", "postgres", "redis", "rabbitmq", "nginx", "waf-nginx", "haproxy", "linux-vm", "grafana", "prometheus"}
    for attempt in range(15):
        targets = get_json("http://127.0.0.1:9090/api/v1/targets")["data"]["activeTargets"]
        states = {target["labels"]["job"]: target["health"] for target in targets}
        if set(states) == required and all(state == "up" for state in states.values()):
            break
        if attempt < 14:
            time.sleep(2)
    assert set(states) == required, states
    assert all(state == "up" for state in states.values()), states
    for metric in ("sim_http_requests_total", "sim_worker_events_total", "sim_waf_rate_checks_total", "pg_up", "redis_up", "rabbitmq_identity_info", "nginx_up", "haproxy_backend_status", "node_cpu_seconds_total"):
        data = get_json(f"http://127.0.0.1:9090/api/v1/query?query={metric}")
        assert data["status"] == "success" and data["data"]["result"], metric
    dashboard = get_json("http://127.0.0.1:3000/api/dashboards/uid/sim-overview")
    assert dashboard["dashboard"]["title"] == "Security Incident Manager"
    print(f"PASS: {len(states)} targets UP; метрики API, worker, WAF и инфраструктуры доступны; дашборд Grafana загружен")


if __name__ == "__main__":
    main()
