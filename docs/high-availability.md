# Отказоустойчивость и резервные копии: задание №5

[compose.ha.yaml](../compose.ha.yaml) запускает отдельный состав с портом **8081** и собственными томами. Он не использует данные обычного состава на 8080.

~~~mermaid
flowchart LR
    browser[Браузер :8081] --> frontend --> api
    api --> pgrouter[pg-router / HAProxy]
    worker --> pgrouter
    pgrouter --> pg1[(PostgreSQL pg1)]
    pgrouter --> pg2[(PostgreSQL pg2)]
    pg1 <-->|репликация| pg2
    pg1 & pg2 --> etcd[3 узла etcd]
    api & worker --> rabbit[3 узла RabbitMQ]
    api --> redis[(Redis)]
    rabbit --> worker
~~~

Patroni выбирает primary PostgreSQL через три etcd и держит standby с синхронной репликацией. HAProxy проверяет роль узлов и направляет новые SQL-соединения к текущему primary. После аварии отдельный запрос может получить 503, пока происходит переключение; клиент может повторить его.

RabbitMQ состоит из трёх узлов. Очереди `incident.events` и `demo.hello.quorum` имеют тип **quorum** и три участника. При отказе лидера оставшиеся выбирают нового. Отдельное имя hello-очереди сохраняет старую классическую `demo.hello` в существующем томе. API и worker перебирают адреса узлов при подключении. Outbox в PostgreSQL, подтверждение публикации, ACK после записи аудита и уникальный event_id помогают сохранить события и не дублировать журнал.

Redis хранит кеш с TTL 60 секунд и AOF. Если он недоступен, API читает PostgreSQL. Для frontend, API, worker и Redis задан **restart: unless-stopped**; это перезапуск процесса, а не второй экземпляр сервиса.

## Запуск

Если обычный состав работает, сначала остановите его без удаления томов:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml stop
python3 scripts/create_env.py
docker compose -f compose.ha.yaml config --quiet
docker compose -f compose.ha.yaml up -d --build
docker compose -f compose.ha.yaml ps
curl -i http://127.0.0.1:8081/api/health/db
~~~

Дождитесь **healthy** у всех сервисов с healthcheck. Всего работает 14 сервисов; pg-tools не имеет healthcheck. Интерфейс доступен на [http://127.0.0.1:8081](http://127.0.0.1:8081).

## Проверка переключений

Сначала посмотрите роли и состав кластера:

~~~sh
docker compose -f compose.ha.yaml exec -T pg1 /opt/patroni/bin/patronictl -c /tmp/patroni.yml list
docker compose -f compose.ha.yaml exec -T rabbit1 rabbitmqctl cluster_status
docker compose -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues quorum_status incident.events
~~~

Ожидаются один primary и один Sync Standby PostgreSQL, три работающих узла RabbitMQ, один лидер и два других участника очереди. Затем **по очереди** запустите:

~~~sh
SIM_BASE_URL=http://127.0.0.1:8081 .venv/bin/python tests/integration_stage3.py
.venv/bin/python tests/integration_ha_db.py
.venv/bin/python tests/integration_ha_rabbit.py
.venv/bin/python tests/integration_ha_redis.py
~~~

- Сценарий БД посылает SIGKILL текущему primary, ждёт повышения standby и проверяет старые и новые записи через HAProxy. Затем возвращает прежний узел как standby.
- Сценарий RabbitMQ останавливает именно лидера `incident.events`, ждёт нового лидера, появления события в журнале и выполнения действия hello. Затем возвращает остановленный узел.
- Сценарий Redis временно выключает кеш, проверяет чтение и запись через PostgreSQL, возвращает Redis и проверяет заполнение кеша.

Скрипты возвращают остановленные узлы в блоке finally. Их нельзя запускать параллельно: они меняют состояние одного состава. Успешный перезапуск контейнера без смены роли не доказывает failover.

## Резервная копия и restore

~~~sh
backup="$(scripts/backup_ha.sh)"
printf 'Копия: %s\n' "$backup"
scripts/verify_restore_ha.sh "$backup"
~~~

Первый скрипт создаёт архив pg_dump из текущего primary через pg-router. Файл хранится в backups/ с правами 0600; папка имеет права 0700 и не публикуется в Git. Второй скрипт создаёт новую БД sim_restore_..., восстанавливает архив через pg_restore и читает из неё записи. Основная БД не меняется. Ожидается **PASS** и список восстановленных инцидентов. Копия и новая тестовая БД остаются после проверки.

Файл в backups/ лежит на том же Mac. Для защиты от потери компьютера копию нужно перенести в другое место.

## Цели и измерения

| Показатель | Цель | Фактический результат |
| --- | --- | --- |
| MTBF — среднее время между отказами | Не меньше 30 суток | Не измерено: нужен длительный период наблюдения. |
| MTTR — среднее время восстановления | Не больше 120 секунд при отказе одного узла | БД: отдельные прогоны 21,3, 20,1 и 22,5 с до HTTP 200. RabbitMQ: в последнем прогоне смена лидера 0,5 с, инцидент и hello обработаны через 3,8 с. Среднее за длительный период не измерено. |
| SLO — доля успешных операций | 99% CRUD и чтений за 30 суток | 30-дневных измерений нет. |
| RTO — допустимое время восстановления | 120 секунд | Разовые прогоны уложились в предел; гарантии для всех отказов нет. |
| RPO — допустимая потеря подтверждённых данных | Ноль при отказе одного primary с работающим синхронным standby | Запись до аварии сохранилась, новая запись после переключения доступна. Другие сочетания отказов не проверены. |

Цель MTBF в 30 суток соответствует месячному окну наблюдения, а не собранной статистике. SLO 99% допускает не больше 7 часов 12 минут неуспешных операций за 30 суток. Предел RTO 120 секунд выбран с запасом относительно настроек Patroni, HAProxy и переподключения клиентов. У Patroni включён synchronous_mode, но не synchronous_mode_strict: если синхронный standby недоступен, primary может временно принять запись без него. Поэтому нулевой RPO указан только для проверенного условия, а не для любого отказа.

В дополнении преподавателя написано **CLI** без расшифровки. Его значение нужно уточнить отдельно; SLO из исходного задания описан независимо.

## Границы состава и возврат

Одиночные frontend, API, worker, Redis, pg-router и сам Docker Desktop остаются точками отказа. Потеря Mac или Linux VM остановит весь состав. Если потеряны два узла etcd или два участника quorum queue, кворума не хватит.

По окончании остановите HA-состав и верните обычный:

~~~sh
docker compose -f compose.ha.yaml stop
docker compose -f compose.yaml -f compose.firewall.yaml up -d
docker compose -f compose.yaml -f compose.firewall.yaml up -d --force-recreate firewall_frontend firewall_api firewall_worker
curl -i http://127.0.0.1:8080/api/health/db
~~~

Тома обоих составов сохраняются. Фактические прогоны и исправленные ошибки записаны в [verification.md](verification.md).
