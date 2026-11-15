# Security Incident Manager

Security Incident Manager помогает вести список инцидентов: создавать записи, менять статус, искать их и смотреть историю изменений. Проект сделан для курса «Безопасность ВС» и использует только вымышленные данные.

## Как он устроен

| Сервис | Что делает |
| --- | --- |
| frontend | Показывает интерфейс и передаёт запросы к API. |
| api | Проверяет данные, выполняет CRUD, работает с кешем и публикует события. |
| worker | Получает события из RabbitMQ и записывает их в журнал. |
| postgres | Хранит инциденты, журнал и события, ожидающие публикации. |
| redis | Кеширует список и карточки на 60 секунд. |
| rabbitmq | Передаёт события от API к worker. |

## Запуск

Нужны Docker Desktop и Python 3. В Terminal откройте папку проекта:

~~~sh
cd ~/Desktop/security-incident-manager
command -v docker || export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker version
python3 scripts/create_env.py
docker compose config --quiet
docker compose up -d --build
docker compose ps
~~~

После запуска дождитесь состояния **healthy** у шести сервисов и откройте [http://127.0.0.1:8080](http://127.0.0.1:8080).

Быстрая проверка API и отдельного действия worker:

~~~sh
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS -X POST http://127.0.0.1:8080/api/actions/hello
docker compose logs --tail=30 worker
~~~

Первый запрос возвращает приветствие, третий — task_id. В логах worker должна появиться строка с тем же task_id.

## Что показать в приложении

На странице **«Инциденты»** нажмите **«+ Новый инцидент»**, заполните форму и сохраните запись. Откройте её из списка, измените статус, проверьте поиск и фильтр. Во вкладке **«Журнал событий»** покажите создание и изменение. Затем удалите запись через подтверждение: она исчезнет из списка, а история останется.

## Проверки

Для локальных Python-тестов один раз установите зависимости:

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
PYTHONPATH=backend .venv/bin/python -m pytest -q tests
~~~

При работающем базовом составе проверьте весь путь от создания инцидента до записи в журнал:

~~~sh
.venv/bin/python tests/integration_stage3.py
docker compose logs --tail=100 api worker
~~~

Режим задания №4 добавляет четыре Docker-сети и правила nftables:

~~~sh
docker compose -f compose.yaml -f compose.firewall.yaml up -d --build
bash tests/test_firewall.sh
bash tests/test_firewall_failure.sh
~~~

Запускайте два теста Firewall по очереди. Первый проверяет шесть разрешённых и четыре запрещённых соединения. Второй временно блокирует доступ API к PostgreSQL и требует ответы 200 → 503 → 200. 

Для задания №5 есть отдельный состав на порту 8081 с двумя PostgreSQL и тремя RabbitMQ.

## Остановка

~~~sh
docker compose down
~~~

Эта команда сохраняет тома с данными. Не добавляйте флаг **-v**, если хотите сохранить инциденты. Отдельный состав задания №5 останавливается командой **docker compose -f compose.ha.yaml stop**.
