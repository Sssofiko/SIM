# Протокол фактической проверки семинара 7

Дата локального запуска: 20 ноября 2026 года (Europe/Moscow). Стенд запущен в Docker Desktop; RBAC проверен в отдельном minikube-профиле `seminar7` на Kubernetes v1.37.0. В `screenshots/` лежат настоящие снимки окон Terminal.app, а в `command-output/` — текстовый экспорт тех же окон.

## Проверки

| Действие | Результат |
| --- | --- |
| `docker compose config --quiet` | Код 0, ошибок конфигурации нет |
| `python3 -m py_compile app.py webhook.py` | Код 0 |
| `openssl verify -CAfile certs/ca.crt certs/client.crt` | `certs/client.crt: OK` |
| `docker compose up -d`, затем `docker compose ps` | Пять контейнеров `Up` |
| `kubectl --context seminar7 wait --for=condition=Ready node/seminar7` | Нода `Ready` |
| `kubectl describe role` и `rolebinding` | `pods` с `get/list/watch`, субъект `app-sa` |
| `kubectl auth can-i` | `list pods=yes`, `delete pods=no`, `list secrets=no`, `default list pods=no` |
| Сертификат сервера и HTTPS | `CN=app.local`, `SAN=DNS:app.local`; `curl -k` и `curl --cacert` с именем `app.local` вернули `ok`; обычный `curl` вернул ошибку 60 для самоподписанного сертификата |
| После `docker compose restart nginx` | `nginx -t` успешен; без сертификата HTTP 400, с клиентским сертификатом HTTP 200 |
| `promtool check rules` | `SUCCESS: 1 rules found` |
| Первый полный прогон нагрузки | 120 из 120 запросов через mTLS получили HTTP 500 |
| Prometheus и Alertmanager | `HighErrorRate` наблюдался в `pending`, затем в `firing`; Alertmanager API показал `active` с получателем `seminar` |
| Webhook первого прогона | `21:35:48 firing HighErrorRate`, `21:40:48 resolved HighErrorRate` (UTC) |
| Повторный короткий прогон | 100 из 100 запросов получили HTTP 500; затем `fail_mode=false` |

Ориентир методички для `resolved` — 1–2 минуты. С исходным `alertmanager.yml` уведомление пришло через пять минут после `firing`; конфигурацию ради ожидаемого времени не меняли.

## Исправленные сбои собственной автоматизации снимков

- Первый сценарий RBAC остановился на ожидаемом `no`: `kubectl auth can-i` возвращает код 1 при отказе. Сценарий исправлен, затем все четыре команды повторены и сняты.
- Первый сценарий нагрузки остановился после одного запроса: в zsh переменная `status` зарезервирована. Она переименована в `http_status`; повторный полный прогон дал 120 из 120 ответов HTTP 500.

В учебном Compose порт `8000` опубликован напрямую, а сертификаты самоподписанные. Это соответствует упражнениям, но mTLS на NGINX не защищает прямой доступ к `app:8000`. Закрытые ключи находятся только локально в `seminar7-stand/certs/` и исключены из пакета для передачи.
