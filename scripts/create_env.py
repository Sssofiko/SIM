from pathlib import Path
import hashlib
import secrets
from uuid import uuid4


ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / ".env.example"
TARGET = ROOT / ".env"


def main() -> None:
    if TARGET.exists():
        content = TARGET.read_text(encoding="utf-8")
        additions = []
        if "RABBITMQ_ERLANG_COOKIE=" not in content:
            additions.append(f"RABBITMQ_ERLANG_COOKIE={secrets.token_hex(24)}")
        if "SIM_ADMIN_USER=" not in content:
            additions.append("SIM_ADMIN_USER=admin")
        if "SIM_ADMIN_PASSWORD=" not in content:
            additions.append(f"SIM_ADMIN_PASSWORD={secrets.token_urlsafe(24)}")
        if "GRAFANA_ADMIN_PASSWORD=" not in content:
            additions.append(f"GRAFANA_ADMIN_PASSWORD={secrets.token_urlsafe(24)}")
        if "SPLUNK_ADMIN_PASSWORD=" not in content:
            additions.append(f"SPLUNK_ADMIN_PASSWORD={secrets.token_urlsafe(24)}")
        if "SPLUNK_HEC_TOKEN=" not in content:
            additions.append(f"SPLUNK_HEC_TOKEN={uuid4()}")
        if "GRAYLOG_ADMIN_PASSWORD=" not in content:
            graylog_password = secrets.token_urlsafe(24)
            additions.append(f"GRAYLOG_ADMIN_PASSWORD={graylog_password}")
            if "GRAYLOG_ROOT_PASSWORD_SHA2=" not in content:
                additions.append(f"GRAYLOG_ROOT_PASSWORD_SHA2={hashlib.sha256(graylog_password.encode()).hexdigest()}")
        if "GRAYLOG_PASSWORD_SECRET=" not in content:
            additions.append(f"GRAYLOG_PASSWORD_SECRET={secrets.token_hex(32)}")
        if "OPENSEARCH_ADMIN_PASSWORD=" not in content:
            additions.append(f"OPENSEARCH_ADMIN_PASSWORD={secrets.token_urlsafe(24)}")
        if additions:
            with TARGET.open("a", encoding="utf-8") as target:
                target.write("\n".join(additions) + "\n")
            TARGET.chmod(0o600)
            print("В существующий .env добавлены недостающие параметры (значения паролей не выводятся)")
        else:
            print(".env уже существует; файл оставлен без изменений")
        return

    values = {
        "POSTGRES_PASSWORD": secrets.token_hex(24),
        "RABBITMQ_PASSWORD": secrets.token_hex(24),
        "RABBITMQ_ERLANG_COOKIE": secrets.token_hex(24),
        "SIM_ADMIN_PASSWORD": secrets.token_urlsafe(24),
        "GRAFANA_ADMIN_PASSWORD": secrets.token_urlsafe(24),
        "SPLUNK_ADMIN_PASSWORD": secrets.token_urlsafe(24),
        "SPLUNK_HEC_TOKEN": str(uuid4()),
        "GRAYLOG_ADMIN_PASSWORD": secrets.token_urlsafe(24),
        "GRAYLOG_PASSWORD_SECRET": secrets.token_hex(32),
        "OPENSEARCH_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    }
    values["GRAYLOG_ROOT_PASSWORD_SHA2"] = hashlib.sha256(values["GRAYLOG_ADMIN_PASSWORD"].encode()).hexdigest()
    lines = []
    for line in EXAMPLE.read_text(encoding="utf-8").splitlines():
        key = line.split("=", 1)[0]
        if key in values:
            line = f"{key}={values[key]}"
        lines.append(line)

    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    TARGET.chmod(0o600)
    print("Создан .env (пароли не выводятся)")


if __name__ == "__main__":
    main()

