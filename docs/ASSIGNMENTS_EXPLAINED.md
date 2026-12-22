# Как устроен Security Incident Manager и как показать задания №1–10

Это руководство совмещает объяснение проекта и сценарий защиты. Команды выполняются в Terminal из папки security-incident-manager. Для примеров используйте вымышленные инциденты. Результаты прежних запусков записаны в [протоколе](verification.md); каждый новый запуск проверяйте заново.

## Перед началом

Запустите Docker Desktop и дождитесь, пока он будет готов. Затем:

~~~sh
cd ~/Desktop/security-incident-manager
pwd
command -v docker || export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker version
docker compose version
python3 scripts/create_env.py
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
~~~

Последние две команды нужны для тестов. Если .venv уже создана, их можно пропустить. Скрипт create_env.py не перезаписывает существующий .env и не показывает пароли.

## №1 — выбрать проект и объяснить его устройство

Нужно было предложить приложение с несколькими сервисами и объяснить, зачем они нужны. Мы выбрали реестр инцидентов: человек видит записи в браузере, меняет их и смотрит историю. Тема позволяет показать работу БД, кеша, очереди, сетевых правил и переключения после отказа без лишних функций.

Схема потока:

~~~text
браузер → frontend → API → PostgreSQL
                       ↘ Redis
                       ↘ RabbitMQ → worker → журнал в PostgreSQL
~~~

Frontend показывает страницу; API проверяет запросы; PostgreSQL хранит записи; Redis ускоряет повторное чтение; RabbitMQ передаёт события worker; worker записывает историю. Подробная схема — в [architecture.md](architecture.md).

**Проверка:** откройте README и architecture.md, назовите роль каждого из шести сервисов и пройдите по стрелкам. Затем покажите исходные требования в [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Формат работы — индивидуально или в группе — ещё не зафиксирован.

## №2 — запустить сервисы и Hello World

Нужно было подготовить запуск frontend, backend, отдельного обработчика действий, PostgreSQL, Redis и RabbitMQ. В [compose.yaml](../compose.yaml) описаны шесть контейнеров. Frontend построен на Nginx и обычных HTML/CSS/JavaScript, API — на FastAPI, worker — отдельный Python-процесс.

Маршрут **GET /api/hello** возвращает приветствие. Маршрут **POST /api/actions/hello** отправляет сообщение в RabbitMQ; worker получает его и записывает результат в лог. Так можно показать, что процесс отдельного действия действительно работает.

~~~sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS -X POST http://127.0.0.1:8080/api/actions/hello
docker compose logs --tail=30 worker
~~~

Дождитесь **healthy** у frontend, api, worker, postgres, redis и rabbitmq. Первый curl должен вернуть сообщение Hello from Security Incident Manager. POST вернёт task_id; тот же ID должен появиться в логе worker рядом с «Действие hello выполнено». Откройте [http://127.0.0.1:8080](http://127.0.0.1:8080) и проверьте, что страница загрузилась.

## №3 — инциденты, PostgreSQL, Redis и RabbitMQ

### Что хранится

В [database/init.sql](../database/init.sql) лежит схема БД. Таблица **incidents** содержит ID, название, описание, категорию, критичность, статус и две даты. **audit_events** хранит историю. **outbox_events** хранит события, которые ещё нужно отправить в очередь. Два вымышленных инцидента добавляются один раз из [database/seed.sql](../database/seed.sql).

Маршруты в [backend/app/main.py](../backend/app/main.py) выполняют настоящий SQL: **POST** делает INSERT, **GET** — SELECT, **PATCH** — UPDATE, **DELETE** — DELETE. Журнал после удаления инцидента остаётся.

### Что нажать в браузере

1. Откройте вкладку **«Инциденты»** и нажмите **«+ Новый инцидент»**.
2. Введите название «Проверка доступа к порталу», описание «Не удалось войти после смены пароля», выберите категорию «Доступ» и критичность «Высокая». Нажмите **«Сохранить»**.
3. Откройте новую строку. Покажите ID, все поля и даты создания и изменения.
4. Нажмите **«Изменить»**, смените статус на **«В работе»**, сохраните.
5. Найдите запись через поле **«Поиск по ID или названию»**. Выберите **«В работе»** в фильтре статуса, затем очистите поиск и фильтр.
6. Откройте **«Журнал событий»**. Если событие ещё не появилось, нажмите **«Обновить журнал»**: worker записывает историю после получения сообщения.
7. Вернитесь к карточке, нажмите **«Удалить»** и сначала отмените действие. Проверьте, что запись осталась. Повторите удаление и подтвердите его. Запись исчезнет, событие удаления останется в журнале.

Перед удалением записи можно увидеть её непосредственно в PostgreSQL:

~~~sh
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, title, status FROM incidents ORDER BY id DESC LIMIT 5;"'
~~~

После изменения статуса повторите SELECT. После удаления запись пропадёт из incidents, но история будет видна здесь:

~~~sh
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT incident_id, event_type, processed_at FROM audit_events ORDER BY id DESC LIMIT 10;"'
~~~

PostgreSQL использует постоянный Docker-том. Для проверки сохранности создайте запись, выполните **docker compose restart postgres**, дождитесь HTTP 200 от **curl -i http://127.0.0.1:8080/api/health/db** и найдите запись снова. Не удаляйте тома.

### Как работает кеш

При чтении API сначала спрашивает Redis. Если данных нет, это **CACHE MISS**: API читает PostgreSQL и кладёт ответ в Redis. Следующий запрос к той же карточке обычно даёт **CACHE HIT**. После создания, изменения и удаления API убирает кеш списка и затронутой карточки — **CACHE INVALIDATED**. Срок хранения записи в кеше — 60 секунд. Если Redis недоступен, чтение идёт из PostgreSQL; при неудачной инвалидации старый ответ может сохраняться до окончания срока.

### Как работает очередь и журнал

Изменение инцидента и запись в outbox происходят в одной транзакции PostgreSQL. После неё API удаляет устаревший кеш и отправляет событие в RabbitMQ с подтверждением публикации. Если RabbitMQ временно недоступен, событие остаётся в outbox и worker попробует отправить его позже.

Worker получает сообщение, пишет строку в audit_events и лишь затем отправляет **ACK** брокеру. Если БД недоступна, сообщение возвращается в очередь. У каждого события есть уникальный event_id: повторная доставка не создаёт второй записи журнала. Для смены статуса используется событие **incident.updated**; в его данных есть прежний статус.

Проверьте весь путь одним скриптом. Он создаёт собственную запись, читает её дважды, обновляет, удаляет и ждёт три события журнала:

~~~sh
.venv/bin/python tests/integration_stage3.py
docker compose logs --tail=100 api worker
docker compose exec -T rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
~~~

Ищите **PASS** в тесте, **CACHE MISS/HIT/INVALIDATED** и **EVENT PUBLISHED** в логах API, **EVENT PROCESSED** в логах worker. Пустая очередь сама по себе не доказывает обработку: проверьте также записи журнала.

Отдельно проверьте сохранение события, когда брокер временно остановлен:

~~~sh
.venv/bin/python tests/integration_outbox.py
docker compose ps
~~~

Скрипт возвращает RabbitMQ и должен закончиться **PASS**. Не запускайте его одновременно с другими интеграционными тестами.

## №4 — разделить сети и проверить Firewall

Одних Docker-сетей недостаточно: задание требует исполняемые разрешающие и запрещающие правила. [compose.firewall.yaml](../compose.firewall.yaml) создаёт четыре сегмента:

| Сеть | Участники |
| --- | --- |
| web_net | frontend, API |
| db_net | API, worker, PostgreSQL |
| cache_net | API, Redis |
| mq_net | API, worker, RabbitMQ |

Три sidecar-контейнера применяют nftables в сетевых пространствах frontend, API и worker. Для них задан **drop** по умолчанию; нужные соединения разрешены явно. В частности, API может обращаться к RabbitMQ на порт 5672, но не на административный порт 15672. Worker и API делят сеть, однако прямой вызов worker → API:8000 запрещён правилом Firewall. Полная таблица входящих и исходящих правил — в [network-security.md](network-security.md).

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml up -d --build
docker compose -f compose.yaml -f compose.firewall.yaml ps
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_api nft -a list table inet sim_firewall
bash tests/test_firewall.sh
bash tests/test_firewall_failure.sh
curl -i http://127.0.0.1:8080/api/health/db
~~~

Дождитесь **healthy** у девяти контейнеров. Первый тест должен показать **6 allow и 4 deny**. Второй временно запрещает нужное соединение API → PostgreSQL:5432: ответ проверки БД меняется **200 → 503 → 200**. Последний curl должен вернуть 200. Запускайте тесты строго по очереди.

Если временное правило осталось после прерывания теста, восстановите политику:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml exec -T firewall_api python /rules/apply.py api --once
curl -i http://127.0.0.1:8080/api/health/db
~~~

Правила работают внутри Linux VM Docker Desktop, в пространствах контейнеров. Настройки Firewall самого Mac не меняются. После пересоздания сервисов переустановите sidecar-контейнеры, чтобы правила получили новые адреса:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml up -d --force-recreate firewall_frontend firewall_api firewall_worker
~~~

## №5 — переключение после отказа и резервные копии

### PostgreSQL

[compose.ha.yaml](../compose.ha.yaml) запускает отдельный состав на порту **8081** со своими томами. PostgreSQL работает на двух узлах **pg1/pg2** под управлением Patroni. Три etcd помогают выбрать primary; standby получает изменения через репликацию. HAProxy по имени **pg-router** направляет SQL-запросы API и worker на текущий primary.

Для экономии памяти остановите обычный состав. Данные при этом сохранятся:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml stop
docker compose -f compose.ha.yaml config --quiet
docker compose -f compose.ha.yaml up -d --build
docker compose -f compose.ha.yaml ps
curl -i http://127.0.0.1:8081/api/health/db
docker compose -f compose.ha.yaml exec -T pg1 /opt/patroni/bin/patronictl -c /tmp/patroni.yml list
~~~

Ожидаются 14 работающих сервисов; у pg-tools нет healthcheck, остальные должны стать **healthy**. В списке Patroni должны быть primary и Sync Standby.

~~~sh
.venv/bin/python tests/integration_ha_db.py
~~~

Тест аварийно завершает найденный primary, ждёт переключения, проверяет старую и новую записи через HAProxy и возвращает прежний узел как standby. Во время переключения отдельный запрос может кратковременно не пройти. Итог теста — **PASS** с измеренным временем.

### RabbitMQ, Redis и процессы

Три узла RabbitMQ держат очереди **incident.events** и **demo.hello.quorum** типа quorum. После потери лидера оставшиеся выбирают нового; API и worker перебирают доступные узлы при подключении. Если Redis отключён, API продолжает читать PostgreSQL. Для API, worker, Redis и frontend задан автоматический перезапуск после выхода процесса.

~~~sh
docker compose -f compose.ha.yaml exec -T rabbit1 rabbitmqctl cluster_status
docker compose -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues quorum_status incident.events
.venv/bin/python tests/integration_ha_rabbit.py
.venv/bin/python tests/integration_ha_redis.py
~~~

Первые команды показывают три узла, лидера очереди и участников. Первый тест завершает текущего лидера, ждёт нового, проверяет запись события в журнале и действие hello. Второй останавливает Redis, проверяет чтение и запись через PostgreSQL, затем возвращает кеш. Оба теста должны закончиться **PASS**. Не запускайте их параллельно с тестом БД или друг с другом.

Это не защита от любого отказа. Все контейнеры живут в одной Docker VM; frontend, API, worker, Redis и pg-router существуют в одном экземпляре. Потеря Mac или VM остановит систему.

### Резервная копия и восстановление

Скрипт backup_ha.sh берёт копию текущего primary через pg-router. Второй скрипт восстанавливает её **в новую тестовую БД** и читает оттуда инциденты. Основная БД не заменяется.

~~~sh
backup="$(scripts/backup_ha.sh)"
printf 'Копия: %s\n' "$backup"
scripts/verify_restore_ha.sh "$backup"
~~~

Ожидается **PASS** и список восстановленных записей. Архив остаётся в backups/, тестовая БД — в HA-составе. Файл копии стоит хранить отдельно от Mac, если нужно пережить его потерю.

### Показатели

| Показатель | Цель | Что измерено |
| --- | --- | --- |
| MTBF — среднее время между отказами | 30 суток | Не измерено: нужна длительная история. |
| MTTR — среднее время восстановления | Не больше 120 секунд | БД: отдельные прогоны 21,3, 20,1 и 22,5 с; брокер: 3,8 с до инцидента и hello в последнем прогоне. Это не средние значения. |
| SLO — доля успешных запросов | 99% за 30 суток | Период ещё не наблюдался. |
| RTO — допустимое время восстановления | 120 секунд | Два разовых прогона уложились в цель. |
| RPO — допустимая потеря подтверждённых данных | Ноль при отказе одного primary с работающим синхронным standby | В проверенном сценарии старая запись сохранилась; общая гарантия не заявляется. |

Обоснования и границы метрик — в [high-availability.md](high-availability.md). В дополнении преподавателя отдельно написано **CLI**. Значение термина пока неизвестно; его нужно уточнить. Подменять его SLO нельзя.

После проверки верните обычный состав:

~~~sh
docker compose -f compose.ha.yaml stop
docker compose -f compose.yaml -f compose.firewall.yaml up -d
docker compose -f compose.yaml -f compose.firewall.yaml up -d --force-recreate firewall_frontend firewall_api firewall_worker
docker compose -f compose.yaml -f compose.firewall.yaml ps
curl -i http://127.0.0.1:8080/api/health/db
~~~

Последний ответ должен быть **HTTP 200**. Не используйте **docker compose down -v**: он удалит данные в томах.

## Как уложиться в пять минут

1. Покажите работающую страницу и шесть основных сервисов в **docker compose ps**.
2. Создайте инцидент, откройте карточку, измените статус, найдите запись, покажите журнал и удалите запись.
3. Покажите SELECT в PostgreSQL и строки CACHE HIT/MISS, EVENT PUBLISHED/PROCESSED в логах.
4. Покажите четыре сети, таблицу nftables и результаты 6 allow/4 deny, 200 → 503 → 200.
5. Покажите заранее сохранённые результаты переключения PostgreSQL, RabbitMQ и восстановления копии.

Полные тесты отказов могут занять больше времени. Выполните их заранее и снимите результаты. Для презентации нужны кадры: список шести контейнеров; создание и карточка; журнал; SQL-запись; логи кеша и событий; реальные правила nftables; результаты обоих тестов Firewall; роли PostgreSQL и лидер RabbitMQ до и после отказа; успешный restore. Материалы для предзащиты по исходному заданию нужно отправить **15 ноября 2026 года до 17:00**.

## Где лежит код

~~~text
security-incident-manager/
├── README.md
├── compose.yaml, compose.firewall.yaml, compose.ha.yaml
├── backend/
│   ├── Dockerfile, requirements.txt, requirements-dev.txt
│   └── app/
│       ├── main.py, database.py, cache.py
│       └── messaging.py, worker.py
├── frontend/
│   ├── Dockerfile, nginx.conf
│   └── index.html, style.css, app.js
├── database/
│   └── init.sql, seed.sql
├── infrastructure/
│   ├── firewall/Dockerfile, apply.py
│   └── ha/haproxy.cfg, rabbitmq.conf, patroni/
├── scripts/
│   └── create_env.py, package_source.py, backup_ha.sh, verify_restore_ha.sh
├── tests/
│   └── test_api.py, integration_*.py, test_firewall*.sh
├── docs/
│   ├── PROJECT_CONTEXT.md, ASSIGNMENTS_EXPLAINED.md, architecture.md
│   └── network-security.md, high-availability.md, verification.md, assignment-6.md
├── evidence/assignments-6-10/
│   └── снимки и результаты проверок
├── presentation/output/
│   └── итоговая презентация по заданиям №1–10
└── source_materials/
    └── исходные задания
~~~

Это карта основных файлов. Команда `rg --files | sort` покажет содержимое вашей копии.

## Итоговая защита

| Задание | Что сделали | Как проверить |
| --- | --- | --- |
| 6. Балансировка | HAProxy по очереди передаёт запросы двум подам API. | Открыть сайт через minikube, показать имена обработчиков и сравнить нагрузку на один и два пода. [Команды и результаты](assignment-6.md). |
| 7. Защита приложения | Роли ограничивают действия пользователей, IP ACL проверяет адрес, внешний шлюз принимает HTTPS. | Проверить права читателя и редактора, запросы с разрешённого и запрещённого адресов, затем замену сертификата. [Команды](security-controls.md). |
| 8. WAF | Шлюз ограничивает частоту запросов и распознаёт два запрещённых вида обращений. | Отправить серию с одного адреса и проверить два дополнительных правила. Тест выводит коды ответов. [Проверка правил](security-controls.md). |
| 9. Технический мониторинг | Prometheus опрашивает 12 источников, Grafana показывает состояние сервисов и графики. | Открыть Targets, затем дашборд и запрос к счётчикам приложения. [Команды](monitoring.md). |
| 10. Мониторинг ИБ | ELK, Graylog и Splunk принимают логи. Splunk сообщает о сбое БД и блокировках WAF. | В каждом интерфейсе найти записи контейнеров, затем в Splunk открыть историю двух правил и проверить доставку webhook. [Сценарий](security-monitoring.md). |
