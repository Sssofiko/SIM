import socket
import subprocess
import sys
import time


POLICY = {
    "frontend": [("api", 8000)],
    "api": [("postgres", 5432), ("redis", 6379), ("rabbitmq", 5672)],
    "worker": [("postgres", 5432), ("rabbitmq", 5672)],
}
TABLE = "sim_firewall"


def resolve(name: str) -> str:
    return socket.gethostbyname(name)


def nft(script: str) -> None:
    subprocess.run(["nft", "-f", "-"], input=script, text=True, check=True)


def apply(role: str) -> None:
    destinations = [(name, resolve(name), port) for name, port in POLICY[role]]
    frontend_ip = resolve("frontend") if role == "api" else None
    rules = [
        f"table inet {TABLE} {{",
        "  chain output {",
        "    type filter hook output priority 0; policy drop;",
        '    ip daddr 127.0.0.11 udp dport 53 counter accept comment "docker-dns-udp"',
        '    ip daddr 127.0.0.11 tcp dport 53 counter accept comment "docker-dns-tcp"',
        '    oifname "lo" counter accept comment "loopback-health"',
        '    ct state established,related counter accept comment "existing-connections"',
    ]
    for name, address, port in destinations:
        rules.append(f'    ip daddr {address} tcp dport {port} counter accept comment "{role}-to-{name}"')
    rules.extend([
        '    counter drop comment "deny-other-egress"',
        "  }",
        "  chain input {",
        "    type filter hook input priority 0; policy drop;",
        '    iifname "lo" counter accept comment "loopback-health"',
        '    ct state established,related counter accept comment "existing-connections"',
    ])
    if role == "frontend":
        rules.append('    tcp dport 80 counter accept comment "browser-to-frontend"')
    elif role == "api":
        rules.append(f'    ip saddr {frontend_ip} tcp dport 8000 counter accept comment "frontend-to-api"')
    rules.extend([
        '    counter drop comment "deny-other-ingress"',
        "  }",
        "}",
    ])
    subprocess.run(["nft", "delete", "table", "inet", TABLE], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    nft("\n".join(rules) + "\n")
    print(f"Applied {role} firewall: " + ", ".join(f"{name}:{port}@{address}" for name, address, port in destinations), flush=True)


def block_db() -> None:
    address = resolve("postgres")
    nft(f'insert rule inet {TABLE} output ip daddr {address} tcp dport 5432 counter drop comment "temporary-db-deny"\n')
    print(f"Temporary deny api -> postgres:5432 ({address})", flush=True)


def probe(host: str, port_text: str, expected: str) -> None:
    port = int(port_text)
    try:
        with socket.create_connection((host, port), timeout=2):
            actual = "allow"
    except OSError:
        actual = "deny"
    print(f"{host}:{port} expected={expected} actual={actual}")
    raise SystemExit(0 if actual == expected else 1)


def main() -> None:
    if sys.argv[1:2] == ["probe"]:
        if len(sys.argv) != 5:
            raise SystemExit("Expected probe HOST PORT allow|deny")
        probe(*sys.argv[2:5])
        return
    role = sys.argv[1] if len(sys.argv) > 1 else ""
    if role not in POLICY:
        raise SystemExit("Expected role: frontend, api, worker")
    if sys.argv[2:] == ["--block-db"]:
        if role != "api":
            raise SystemExit("Temporary DB deny is only valid for api")
        block_db()
        return
    apply(role)
    if sys.argv[2:] != ["--once"]:
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    main()

