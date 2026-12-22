# Архитектура

Основное приложение состоит из шести сервисов. Браузер общается с frontend; Nginx передаёт запросы `/api` в FastAPI.

~~~mermaid
flowchart LR
    browser[Браузер] --> frontend[Nginx и интерфейс]
    frontend --> api[FastAPI]
    api --> postgres[(PostgreSQL)]
    api --> redis[(Redis)]
    api --> rabbit[(RabbitMQ)]
    rabbit --> worker[Worker]
    worker --> postgres
~~~

| Сервис | Ответственность |
| --- | --- |
| frontend | Список инцидентов, формы, поиск, фильтр и журнал. |
| api | Проверка полей, SQL-операции, кеш и публикация событий. |
| worker | Получение сообщений, запись аудита и подтверждение обработки. |
| postgres | Инциденты, журнал, outbox и служебные отметки. |
| redis | Кеш списка и карточек с TTL 60 секунд. |
| rabbitmq | Очередь incident.events и отдельная очередь для действия hello. |

Схема PostgreSQL находится в [database/init.sql](../database/init.sql). API применяет её при запуске; [database/seed.sql](../database/seed.sql) добавляет два примера один раз. Данные сервисов лежат в именованных Docker-томах.

## Как проходят запросы

**Чтение.** API сначала ищет список или карточку в Redis. Если записи нет, берёт её из PostgreSQL и сохраняет в кеше. При недоступном Redis чтение из БД продолжается.

**Изменение.** API одной транзакцией меняет инцидент и добавляет событие в таблицу outbox_events. Затем удаляет устаревший кеш и публикует событие в RabbitMQ. Если отправка не удалась, worker повторяет её позже из outbox.

**Журнал.** Worker получает сообщение, сохраняет его в audit_events и только после этого подтверждает обработку брокеру. Уникальный event_id не даёт повторной доставке создать дубликат. Журнал обновляется чуть позже самого инцидента.

При неудачной инвалидации Redis может вернуть прежний ответ до истечения TTL, не более 60 секунд. Во время отказа PostgreSQL операции с инцидентами недоступны. Маршрут /api/health проверяет процесс API, а /api/health/db — соединение с БД.

## Другие режимы

[compose.firewall.yaml](../compose.firewall.yaml) добавляет четыре сети и правила nftables; все соединения перечислены в [network-security.md](network-security.md). [compose.ha.yaml](../compose.ha.yaml) запускает отдельный состав с переключением PostgreSQL и RabbitMQ; его устройство — в [high-availability.md](high-availability.md).

В обычном составе действие hello использует классическую очередь `demo.hello`. В HA-составе используется отдельная quorum queue `demo.hello.quorum`, чтобы worker мог переподключиться после отказа её лидера, не дожидаясь возврата старого узла.

HAProxy в составе задания №5 направляет SQL-запросы к текущему primary PostgreSQL. В [задании №6](assignment-6.md) отдельный HTTP HAProxy распределяет запросы между двумя API-подами minikube.

## Защита и наблюдение

В [защищённом составе](security-controls.md) весь внешний трафик приложения проходит через HTTPS WAF. Там работают IP ACL, ограничение частоты и проверка прав пользователей. В [составе мониторинга](monitoring.md) Prometheus получает метрики приложения, Nginx, HAProxy, PostgreSQL, Redis, RabbitMQ и Linux VM; Grafana показывает их на дашборде. Nginx и HTTP HAProxy обновляют адреса upstream через Docker DNS после пересоздания контейнеров.

[Splunk, ELK и Graylog](security-monitoring.md) запускаются по очереди отдельным Compose-файлом. Скрипт читает реальные Docker-логи всех компонентов и передаёт их в выбранную систему. Splunk настроен на уведомления об ответах API 503 и блокировках WAF.
