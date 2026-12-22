# Задание №9: технический мониторинг

Состав мониторинга добавляется поверх защищённого приложения. Prometheus собирает метрики каждые пять секунд, Grafana показывает доступность компонентов, частоту запросов API и решения ограничителя WAF. Данные Prometheus и настройки Grafana лежат в отдельных Docker-томах.

```bash
python3 scripts/create_env.py
bash scripts/generate_tls.sh
docker compose -f compose.yaml -f compose.secure.yaml -f compose.monitoring.yaml up -d --build
python3 tests/test_monitoring.py
```

Откройте Prometheus на `http://127.0.0.1:9090/targets` и Grafana на `http://127.0.0.1:3000/d/sim-overview/security-incident-manager`. На дашборде значение `1` означает, что Prometheus успешно получил метрики. Значение `0` означает ошибку опроса; её подробности видны на странице Targets.

Чтобы показать собственные счётчики, откройте **Graph** в Prometheus, вставьте запрос ниже, нажмите **Execute** и выберите **Table**. Три строки относятся к API, worker и WAF. Число справа показывает количество временных рядов с разными метками для этого счётчика. [Снимок результата](../evidence/assignments-6-10/9/prometheus-app.jpg).

~~~promql
count by (__name__) ({__name__=~"sim_http_requests_total|sim_worker_events_total|sim_waf_rate_checks_total"})
~~~

| Цель Prometheus | Источник |
| --- | --- |
| `api` | Счётчик запросов, время ответа и операции с инцидентами FastAPI. |
| `worker` | Обработанные и ошибочные события worker. |
| `rate-guard` | Разрешённые и заблокированные запросы по IP. |
| `postgres` | PostgreSQL exporter. |
| `redis` | Redis exporter. |
| `rabbitmq` | Встроенный RabbitMQ Prometheus plugin. |
| `nginx`, `waf-nginx` | Два Nginx exporter со `stub_status`. |
| `haproxy` | Встроенный Prometheus endpoint HTTP HAProxy. |
| `linux-vm` | Node exporter внутри Linux VM Docker Desktop. |
| `grafana`, `prometheus` | Собственные метрики систем мониторинга. |

Проверка задания включает все 12 целей в состоянии `UP`, наличие пользовательских и встроенных метрик и загрузку дашборда через Grafana API. [Снимок дашборда](../evidence/assignments-6-10/9/grafana.jpg) сделан в браузере после запуска. Для демонстрации счётчика WAF выполните `bash tests/test_security.sh waf`, затем обновите дашборд: появятся линии `allowed` и `blocked`.

После показа мониторинга на Mac с ограниченной памятью остановите его компоненты. Приложение при этом останется запущенным, метрики и дашборд сохранятся в Docker-томах:

```bash
docker compose -f compose.yaml -f compose.secure.yaml -f compose.monitoring.yaml stop grafana prometheus node-exporter postgres-exporter redis-exporter nginx-exporter waf-nginx-exporter
```

При последовательном запуске Splunk и мониторинга в одной сессии Docker Desktop наблюдались тайм-ауты сайта; после остановки компонентов мониторинга HTTPS-сайт и API снова отвечали 200. Не держите тяжёлые профили запущенными одновременно во время демонстрации.

Экспортёр Linux видит ядро и файловые системы Linux VM Docker Desktop, а не аппаратные метрики macOS. В этом режиме HTTP HAProxy направляет запросы к одному API; балансировка между двумя Kubernetes-подами проверяется отдельно в задании №6. Prometheus и Grafana здесь одиночные экземпляры, поэтому их собственная отказоустойчивость не обеспечена.
