# Сети и Firewall: задание №4

Файл [compose.firewall.yaml](../compose.firewall.yaml) добавляется к обычному compose.yaml. Он сохраняет существующие тома и размещает сервисы в четырёх сетях:

~~~mermaid
flowchart LR
    browser[Браузер :8080] --> frontend
    frontend -->|web_net :8000| api
    api -->|db_net :5432| postgres
    worker -->|db_net :5432| postgres
    api -->|cache_net :6379| redis
    api -->|mq_net :5672| rabbitmq
    worker -->|mq_net :5672| rabbitmq
~~~

web_net соединяет frontend и API. В db_net находятся API, worker и PostgreSQL; в cache_net — API и Redis; в mq_net — API, worker и RabbitMQ. Последние три сети имеют параметр **internal: true**. На Mac открыт только порт frontend на 127.0.0.1:8080.

## Действующие правила

Контейнеры firewall_frontend, firewall_api и firewall_worker разделяют сетевое пространство соответствующего приложения через **network_mode: service:...**. Право NET_ADMIN есть только у этих контейнеров. Скрипт [apply.py](../infrastructure/firewall/apply.py) создаёт таблицу nftables **inet sim_firewall** с политикой **drop** для входящего и исходящего трафика.

| Где действует правило | Разрешён исходящий трафик | Разрешён входящий трафик |
| --- | --- | --- |
| frontend | API:8000 | HTTP на порт 80 |
| api | PostgreSQL:5432, Redis:6379, RabbitMQ:5672 | Только frontend на порт 8000 |
| worker | PostgreSQL:5432, RabbitMQ:5672 | Новые входящие соединения не разрешены |

Для всех трёх пространств также разрешены Docker DNS на 127.0.0.11:53 (TCP/UDP), loopback и ответы по уже установленным соединениям. Остальное отбрасывается. PostgreSQL, Redis и RabbitMQ не получают NET_ADMIN; отдельной nftables-политики внутри них нет.

Два показательных запрета работают **при наличии общей сети**: API → административный порт RabbitMQ 15672 и worker → API:8000. Frontend → PostgreSQL и worker → Redis дополнительно разделены сетями. Это позволяет отличить действие Firewall от простой сетевой изоляции.

## Проверка

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml config --quiet
docker compose -f compose.yaml -f compose.firewall.yaml up -d --build
docker compose -f compose.yaml -f compose.firewall.yaml ps
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_frontend nft -a list table inet sim_firewall
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_api nft -a list table inet sim_firewall
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_worker nft -a list table inet sim_firewall
bash tests/test_firewall.sh
~~~

Девять сервисов должны стать **healthy**. В выводе nft видны адреса, счётчики и завершающее правило drop. Тест проверяет шесть разрешённых пар и четыре запрещённые; ожидается **PASS: 6 allow и 4 deny**.

Чтобы показать, зачем нужно разрешение API → PostgreSQL, запустите **отдельно**:

~~~sh
bash tests/test_firewall_failure.sh
curl -i http://127.0.0.1:8080/api/health/db
~~~

Тест временно добавляет deny на порт 5432, проверяет ответы **200 → 503 → 200** и возвращает исходные правила при завершении. Последний curl должен вернуть 200. Если тест был прерван до восстановления:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_api python /rules/apply.py api --once
curl -i http://127.0.0.1:8080/api/health/db
~~~

После пересоздания frontend, API или worker заново создайте их sidecar-контейнеры: так правила попадут в новое сетевое пространство и получат актуальные адреса.

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml up -d --force-recreate firewall_frontend firewall_api firewall_worker
~~~

На macOS nftables работает внутри Linux VM Docker Desktop, а не в сетевом стеке Mac. Между стартом приложения и применением правил sidecar есть короткое окно без этой политики. Результаты фактических прогонов — в [verification.md](verification.md).
