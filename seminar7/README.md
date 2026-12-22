# Семинар 7 — права, сертификаты и оповещения

Это отдельный учебный стенд по [методичке](../source_materials/Seminar_7_komandy_studentam.docx). Он не меняет Security Incident Manager и не заменяет ещё не полученное проектное задание №7. Используются только учебные сертификаты и вымышленные данные.

## Состав и результаты

В `../seminar7-stand/` находятся пять сервисов Compose: `app`, `nginx`, `prometheus`, `alertmanager`, `webhook`, а также манифесты Kubernetes RBAC. Оба окружения действительно запускались локально 20 ноября 2026 года на macOS: Docker Desktop и отдельный профиль minikube `seminar7`.

| Проверка | Фактический результат | Настоящий снимок Terminal |
| --- | --- | --- |
| Стенд | Пять контейнеров запущены, приложение отвечает `ok` | [Контейнеры и ответы](evidence/screenshots/00-stand.png) |
| RBAC | Роль `pod-reader` содержит `get`, `list`, `watch`; ServiceAccount `app-sa` привязана к ней | [Роль и привязка](evidence/screenshots/01-rbac-role.png) |
| Проверка прав | `list pods` — `yes`; `delete pods`, `list secrets` и права `default` — `no` | [Четыре can-i](evidence/screenshots/02-rbac-can-i.png) |
| TLS | `CN=app.local`, `SAN=DNS:app.local`; HTTPS отвечает `ok` | [Сертификат и HTTPS](evidence/screenshots/03-tls.png) |
| mTLS | Без клиентского сертификата — HTTP 400, с `partner-svc` — HTTP 200 и `ok` | [Два запроса](evidence/screenshots/04-mtls.png) |
| Prometheus | `promtool` сообщает `SUCCESS: 1 rules found` | [Правило и метрика](evidence/screenshots/05-promtool.png) |
| Нагрузка | 120 из 120 запросов с клиентским сертификатом получили HTTP 500 | [Итог нагрузки](evidence/screenshots/08-generate-errors.png) |
| Окно `for` | Второй контролируемый прогон показал состояние `pending` | [Pending](evidence/screenshots/06-alert-pending.png) |
| Оповещение | `HighErrorRate` перешёл в `firing`, webhook получил событие | [Firing и webhook](evidence/screenshots/07-alert-firing.png) |
| Alertmanager | API Alertmanager показал активный `HighErrorRate` с получателем `seminar` | [Alertmanager](evidence/screenshots/10-alertmanager.png) |
| Восстановление | После `fail_mode=false` алерт исчез из Prometheus, webhook получил `resolved` | [Firing и resolved](evidence/screenshots/09-alert-resolved.png) |

У каждого снимка есть текстовый экспорт той же вкладки в `evidence/command-output/`. Команды запуска снимков находятся в `tools/`.
Полный перечень фактических команд, результатов и исправленных ошибок — в [протоколе](evidence/verification.md).

Первая доставка `firing` была в 21:35:48 UTC, `resolved` — в 21:40:48 UTC: ровно через пять минут. Методичка ориентирует на 1–2 минуты, но её исходный `alertmanager.yml` задаёт только `group_wait: 5s`; фактическая доставка восстановления с этой конфигурацией заняла пять минут. Конфиг не менялся ради ожидаемого результата.

## Задание в парах

Три отдельных документа по вымышленному онлайн-кинотеатру:

1. [Ролевая модель](pair/01-role-model.md): четыре командные роли, минимальные права и обоснования. [Снимок Terminal](evidence/screenshots/12-pair-role.png).
2. [Карта шифрования](pair/02-encryption-map.md): TLS, mTLS, точки терминации и единственный локальный канал без шифрования. [Снимок Terminal](evidence/screenshots/13-pair-encryption.png).
3. [Три алерта](pair/03-alerts.md): симптом, метрика и порог, severity, получатель и первое действие. [Снимок Terminal](evidence/screenshots/14-pair-alerts.png).

За три минуты защиты можно объяснить три решения: поддержке не требуется доступ к Kubernetes; внешний TLS заканчивается на Edge и дальше начинается mTLS; незашифрованным остаётся только локальный `127.0.0.1` внутри pod. Для каждого алерта первое действие указано рядом с симптомом.

## Повторение стенда

Нужны Docker Desktop, `minikube`, `kubectl`, `openssl`, `curl` и около 2 ГБ места для первой загрузки образов. Из корня проекта:

```sh
cd seminar7-stand
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/app.key -out certs/app.crt -days 365 -subj '/CN=app.local' -addext 'subjectAltName=DNS:app.local'
openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/ca.key -out certs/ca.crt -days 365 -subj '/CN=demo-ca'
openssl req -newkey rsa:2048 -nodes -keyout certs/client.key -out certs/client.csr -subj '/CN=partner-svc'
openssl x509 -req -in certs/client.csr -CA certs/ca.crt -CAkey certs/ca.key -CAcreateserial -out certs/client.crt -days 365
chmod 600 certs/*.key
cp nginx.tls.conf nginx.conf
docker compose up -d
docker compose ps
curl -k https://localhost:8443/
```

Эти ключи учебные, но `certs/` исключён из репозитория и архива. `curl -k` нужен только для первого теста самоподписанного сертификата. Проверка с доверием к конкретному сертификату и совпадением имени:

```sh
curl --noproxy '*' --resolve app.local:8443:127.0.0.1 --cacert certs/app.crt https://app.local:8443/
```

RBAC в отдельном кластере:

```sh
minikube start -p seminar7 --driver=docker --cpus=2 --memory=3072
kubectl --context seminar7 create namespace demo
kubectl --context seminar7 create serviceaccount app-sa -n demo
kubectl --context seminar7 apply -f role.yaml -f binding.yaml
kubectl --context seminar7 auth can-i list pods -n demo --as=system:serviceaccount:demo:app-sa
kubectl --context seminar7 auth can-i delete pods -n demo --as=system:serviceaccount:demo:app-sa
kubectl --context seminar7 auth can-i list secrets -n demo --as=system:serviceaccount:demo:app-sa
```

После проверки обычного HTTPS включить mTLS:

```sh
cp nginx.mtls.conf nginx.conf
docker compose restart nginx
curl -ki https://localhost:8443/
curl -ki --cert certs/client.crt --key certs/client.key https://localhost:8443/
```

Проверка правила и перехода в алерт:

```sh
docker compose exec -T prometheus promtool check rules /etc/prometheus/rules.yml
curl 'http://localhost:8000/fail?mode=on'
for i in $(seq 1 120); do curl -sk --cert certs/client.crt --key certs/client.key https://localhost:8443/ -o /dev/null; sleep 0.5; done
curl -s http://localhost:9090/api/v1/alerts
curl -s http://localhost:9093/api/v2/alerts
docker compose logs --tail=20 webhook
curl 'http://localhost:8000/fail?mode=off'
docker compose logs --tail=20 webhook
```

В учебном стенде порт приложения `8000` открыт напрямую для `/fail` и сбора простых проверок. Поэтому mTLS защищает вход через NGINX, но прямой доступ к `app:8000` остаётся демонстрационным обходом. Не переносите эту публикацию порта в реальный сервис.

Остановка после защиты:

```sh
docker compose down
minikube delete -p seminar7
```

Запуск собственных скриншотов на macOS: `tools/capture-terminal.sh <имя> <абсолютный-путь-к-*.command>`. Скрипт открывает отдельное окно Terminal, выполняет реальные команды, сохраняет PNG и текстовый экспорт. Для него требуется доступ macOS к автоматизации Terminal и записи экрана.
