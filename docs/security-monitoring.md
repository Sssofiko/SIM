# Задание №10: журналы и оповещения

Splunk, ELK и Graylog запускаются по очереди командой `docker compose -f compose.siem.yaml --profile ... up -d`. Их индексы лежат в отдельных Docker-томах и остаются после `stop`. Одновременный запуск трёх систем на Mac с 10 ГБ памяти не нужен для проверки задания. Все опубликованные порты привязаны к `127.0.0.1`; данные для демонстрации вымышленные.

Перед проверкой запустите защищённое приложение и мониторинг по инструкциям [№7–8](security-controls.md) и [№9](monitoring.md). Контейнеры мониторинга после показа графиков можно остановить без удаления томов:

```bash
docker compose -f compose.yaml -f compose.secure.yaml -f compose.monitoring.yaml stop grafana prometheus node-exporter nginx-exporter waf-nginx-exporter postgres-exporter redis-exporter
```

Скрипт [ship_logs.py](../scripts/ship_logs.py) читает настоящие `docker logs` каждого контейнера приложения и мониторинга, помечает запись именем сервиса и отправляет её в выбранную систему. Он пропускает строки с заголовком Authorization и скрывает значения локальных секретов. Без флага `--follow` отправляются последние строки; с ним скрипт продолжает опрос каждые пять секунд. Для непрерывной передачи оставьте команду с `--follow` работающей в отдельном Terminal.

## ELK

```bash
docker compose -f compose.siem.yaml --profile elk up -d
python3 scripts/ship_logs.py elk --tail 5
```

Логи идут в Logstash по локальному порту `18081`, затем в индекс `sim-logs-*` Elasticsearch. Откройте Kibana `http://127.0.0.1:15601/app/discover`; представление `SIM Docker logs` показывает сообщения и их источники. В проведённом тесте индекс содержал 79 строк от 16 компонентов, Kibana показала 79 документов. [Снимок Kibana](../evidence/assignments-6-10/10/elk-kibana.jpg).

Перед переключением остановите ELK без удаления данных:

```bash
docker compose -f compose.siem.yaml --profile elk stop
```

## Graylog

```bash
docker compose -f compose.siem.yaml --profile graylog up -d
python3 scripts/configure_graylog.py
python3 scripts/ship_logs.py graylog --tail 5
```

Graylog хранит настройки в MongoDB, а сообщения индексирует в OpenSearch. OpenSearch требует пароль и использует TLS; Graylog доверяет его CA из [публичного сертификата](../infrastructure/siem/opensearch-root-ca.pem). Скрипт создаёт глобальный вход GELF HTTP на локальном порту `12202`. Откройте `http://127.0.0.1:19000/search`, войдите администратором с паролем из локального `.env` и выберите период **1 hour**. В проверке поиск вернул 79 сообщений от 16 компонентов. [Снимок Graylog](../evidence/assignments-6-10/10/graylog-search.jpg).

```bash
docker compose -f compose.siem.yaml --profile graylog stop
```

## Splunk и два оповещения

```bash
docker compose -f compose.siem.yaml --profile splunk up -d
python3 scripts/ship_logs.py splunk --tail 5
python3 scripts/configure_splunk_alerts.py
```

Splunk принимает события по HEC на `https://127.0.0.1:18088` и предоставляет поиск на `http://127.0.0.1:18000`. Образ Splunk содержит только `amd64`, поэтому на Apple Silicon Docker Desktop запускает его через эмуляцию и первый старт может занять несколько минут. Правила ищут отказ API (HTTP 503) и блокировку потока запросов WAF. Встроенное действие webhook отправляет уведомления в `alert-receiver`; принятые сообщения сохраняются в `evidence/assignments-6-10/10/alerts.jsonl`. Пароли и HEC token создаёт `scripts/create_env.py` в игнорируемом Git файле `.env`.

Чтобы проверить правила на новых событиях, запомните время начала и кратко остановите PostgreSQL. Команда с `trap` запустит БД обратно, даже если проверка завершится ошибкой:

```bash
started_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
(
  compose=(docker compose -f compose.yaml -f compose.secure.yaml)
  restore_db() { "${compose[@]}" up -d postgres; }
  trap restore_db EXIT
  "${compose[@]}" stop postgres
  "${compose[@]}" exec -T api python - <<'PY'
import urllib.error
import urllib.request
try:
    urllib.request.urlopen('http://127.0.0.1:8000/api/health/db', timeout=8)
    raise AssertionError('Ожидался HTTP 503')
except urllib.error.HTTPError as error:
    assert error.code == 503
    print('API при отказе БД:', error.code)
PY
)
bash tests/test_security.sh waf
python3 scripts/ship_logs.py splunk --tail 30
```

WAF-тест делает 12 запросов с одного IP: первые 10 проходят, два следующих получают 403. После передачи логов подождите следующую полную минуту, чтобы Splunk выполнил запланированные поиски, и проверьте доставку webhook:

```bash
python3 scripts/check_siem_alerts.py --since "$started_at"
```

У правил включено подавление повторных уведомлений на один час. Если они уже срабатывали недавно, новые события видны в поиске, но свежего webhook до конца этого часа не будет. Откройте **Alerts** в Splunk и посмотрите **Trigger History** обоих правил с точным временем срабатывания. В проведённой проверке поиск нашёл логи **16 компонентов**, два ответа 503 и две блокировки WAF; `alert-receiver` получил оба webhook. [Источники логов](../evidence/assignments-6-10/10/splunk-sources.jpg), [список правил](../evidence/assignments-6-10/10/splunk-alerts.jpg), [сбой API](../evidence/assignments-6-10/10/splunk-failure-alert.jpg), [предупреждение WAF](../evidence/assignments-6-10/10/splunk-warning-alert.jpg).

После показа остановите Splunk без удаления индекса:

```bash
docker compose -f compose.siem.yaml --profile splunk stop
```

Локальные интерфейсы ELK, Graylog, Splunk, Prometheus и Grafana доступны только с Mac. Для внешнего развёртывания им понадобятся отдельные TLS-сертификаты и ограничение доступа; демонстрационный CA OpenSearch нужно заменить. Скрипты принимают локальный самоподписанный сертификат Splunk HEC без проверки цепочки доверия. Само приложение из задания №7 принимает внешние запросы через HTTPS WAF.
