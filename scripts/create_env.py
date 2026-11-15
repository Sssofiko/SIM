from pathlib import Path
import secrets


ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / ".env.example"
TARGET = ROOT / ".env"


def main() -> None:
    if TARGET.exists():
        content = TARGET.read_text(encoding="utf-8")
        if "RABBITMQ_ERLANG_COOKIE=" not in content:
            with TARGET.open("a", encoding="utf-8") as target:
                target.write(f"RABBITMQ_ERLANG_COOKIE={secrets.token_hex(24)}\n")
            TARGET.chmod(0o600)
            print("В существующий .env добавлен пароль кластера RabbitMQ (значение не выводится)")
        else:
            print(".env уже существует; файл оставлен без изменений")
        return

    values = {
        "POSTGRES_PASSWORD": secrets.token_hex(24),
        "RABBITMQ_PASSWORD": secrets.token_hex(24),
        "RABBITMQ_ERLANG_COOKIE": secrets.token_hex(24),
    }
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

