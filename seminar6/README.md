# Семинар №6: HPA, перегрузка и Istio

Этот опыт проведён 12–13 ноября 2026 года на отдельном minikube с `nginx:alpine`. Он показывает поведение HPA и Istio под нагрузкой. Проектное задание №6 для API Security Incident Manager пока не выполнено: для него нужны несколько экземпляров API и HTTP-балансировка через HAProxy. Разница описана в [задании №6](../docs/assignment-6.md).

## Что получилось

| Шаг | Измерение и свидетельство |
| --- | --- |
| HPA при `wrk` | Число `web`-подов выросло 2 → 4 → 8 → 10. [Снимок](screenshots-to-send-final/01-hpa-rps-growth.png), [вывод](evidence/command-output/01-hpa-watch-full.txt). |
| Перегрузка памяти | Каждый `web`-pod заполнял 180 MiB tmpfs. При росте до 16 реплик нода сообщила `MemoryPressure=True`, один pod стал `Pending`. Первый прогон дал 93,63% успеха, то есть ещё не полный отказ. [Снимок](screenshots-to-send-final/02-web-memorypressure-live.png), [отчёт](evidence/command-output/05-before-heavy-final-report.txt). |
| Намеренно неверный лимит | Лимит 128 MiB при потребности 180 MiB привёл сначала к `Pending`, затем к `OOMKilled`/`CrashLoopBackOff`. Два состояния наблюдались последовательно. Из 240 000 запросов ни один не получил 200: 206 330 ответили 503, остальные завершились транспортной ошибкой. [Последовательность](screenshots-to-send-final/03-web-collapse-sequence.png), [OOMKilled](screenshots-to-send-final/04-web-oomkilled-live.png), [отчёт](evidence/command-output/06-oom-collapse-final-report.txt). |
| Восстановление | HPA max 10, лимит памяти 256 MiB и [DestinationRule](manifests/destinationrule.yaml) применены вместе. Из 240 000 запросов 239 999 получили 200, один — 503; p95 1,562 мс. Все 10 подов были `2/2 Running`, нода — `Ready`, `MemoryPressure=False`. [Поды и отчёт](screenshots-to-send-final/06-recovered-pods-and-vegeta.png), [полный отчёт](evidence/command-output/07-after-heavy-final-report.txt). |

Единственный 503 длился 82,854 мс и имел `X-Envoy-Overloaded: true`, `reset reason: overflow`: это ограничение `connectionPool`. Срабатывание `outlierDetection` не доказано. Изменились сразу ресурсы, число подов и правило Istio, поэтому нельзя приписать улучшение одному Circuit Breaker. [Снимок 503](screenshots-to-send-final/07-fast-503.png), [анализ](evidence/command-output/07-after-heavy-503-analysis.txt), [применённое правило](screenshots-to-send-final/05-destinationrule.png).

Исходный статический nginx при 2000 RPS не терял доступность: прежний прогон дал 240 000 HTTP 200. Поэтому для воспроизводимого отказа использовались потребление памяти и заведомо малый лимит. Ранний опыт с диагностическими подами отдельно показал `MemoryPressure`, но HTTP-сервис тогда оставался доступен. Эти прогоны сохранены в [evidence/command-output](evidence/command-output/) и не используются как доказательство коллапса `web`.

Семь скриншотов для защиты лежат в [screenshots-to-send-final](screenshots-to-send-final/). Их вместе с текстовым выводом команд собрали в [архив](seminar6-submission-final.zip). Исходный объединённый вывод — [seminar6-full-command-output.txt](seminar6-full-command-output.txt). Большие бинарные результаты Vegeta остаются в `evidence/` для повторного анализа.

## Как посмотреть существующий кластер

Команды ниже выполняются из корня проекта. Если minikube ещё работает:

~~~sh
seminar6/tools/kube.sh kubectl get nodes
seminar6/tools/kube.sh kubectl get pods -l app=web
seminar6/tools/kube.sh kubectl get hpa web
seminar6/tools/kube.sh kubectl get destinationrule web -o yaml
curl http://127.0.0.1:18080/
~~~

Обёртка [kube.sh](tools/kube.sh) использует отдельные `MINIKUBE_HOME`, `KUBECONFIG` и профиль `sim-seminar6` в `/private/tmp`. После очистки временной папки кластер нужно поднять заново. Для повторения нужны Docker Desktop, `minikube`, `kubectl`, `istioctl`, `helm`, `wrk` и `vegeta`. В проведённом опыте использовались minikube 1.39.0, kubectl 1.37.2, istioctl 1.32.0, helm 4.3.1, wrk 4.2.0 и vegeta 12.13.0; Docker Desktop имел 10 GiB памяти.

## Как повторить опыт

Запускайте из корня проекта. Сначала создайте кластер и установите необходимые компоненты:

~~~sh
seminar6/tools/kube.sh minikube start --profile sim-seminar6 --driver=docker --cpus=4 --memory=8192 --container-runtime=containerd --preload=false --base-image=kicbase/stable:v0.0.51 --cni=bridge
seminar6/tools/kube.sh minikube addons enable metrics-server --profile sim-seminar6
seminar6/tools/kube.sh istioctl install --set profile=demo -y
seminar6/tools/kube.sh kubectl label namespace default istio-injection=enabled --overwrite
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/prometheus.yaml
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
seminar6/tools/kube.sh helm install prometheus-adapter prometheus-community/prometheus-adapter --version 5.4.0 -n monitoring --create-namespace -f seminar6/manifests/adapter-values.yaml
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/web.yaml
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/gateway.yaml
seminar6/tools/kube.sh kubectl rollout status deployment/web
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/hpa.yaml
seminar6/tools/start-load-gateway.sh
~~~

Проверьте наличие метрики через `seminar6/tools/kube.sh kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1`. Для пункта HPA используйте `wrk -t4 -c100 -d60s http://127.0.0.1:8080/` и [watch-hpa.command](tools/watch-hpa.command); ingress Gateway должен быть проброшен на 8080 в другом терминале. Сохранённые команды первого развёртывания лежат в [evidence/setup](evidence/setup/).

Для опыта с отказом `web` используйте готовые скрипты по очереди. `set-heavy-memory-threshold.sh` временно меняет порог kubelet только внутри локального minikube и сохраняет исходный файл; в конце обязательно вызовите восстановление.

~~~sh
seminar6/tools/kube.sh kubectl apply -f seminar6/manifests/web-memory-heavy.yaml
seminar6/tools/kube.sh kubectl patch hpa web --type=merge -p '{"spec":{"maxReplicas":50}}'
seminar6/tools/kube.sh kubectl delete destinationrule web --ignore-not-found
seminar6/tools/set-heavy-memory-threshold.sh
seminar6/tools/kube.sh kubectl rollout status deployment/web
open -a Terminal seminar6/tools/attack-heavy-before.command
~~~

После первого двухминутного теста начните второй и примерно через 10 секунд примените неверный лимит. Дождитесь `06-oom-collapse-final-report.txt`, затем восстановите Deployment и повторите тест:

~~~sh
open -a Terminal seminar6/tools/attack-oom-collapse.command
sleep 10
seminar6/tools/trigger-web-oom.sh
~~~

Когда второй тест завершится и появится `06-oom-collapse-final-report.txt`, запустите восстановление и контрольный тест:

~~~sh
seminar6/tools/recover-heavy-web.sh
open -a Terminal seminar6/tools/attack-heavy-after.command
~~~

После появления `07-after-heavy-final-report.txt` верните исходный порог kubelet:

~~~sh
seminar6/tools/restore-heavy-memory-threshold.sh
~~~

При повторе на уже настроенном `web` перед первым тестом удалите старые `resources` контейнера: `seminar6/tools/kube.sh kubectl patch deployment web --type=json -p '[{"op":"remove","path":"/spec/template/spec/containers/0/resources"}]'`. Для сравнения запросы идут через локальный HAProxy на Istio Gateway и затем к `web`; `kubectl port-forward service/web` направил бы трафик к одному pod.

После защиты профиль можно удалить командой `seminar6/tools/kube.sh minikube delete --profile sim-seminar6`. Если больше не нужен локальный шлюз нагрузки, удалите только его: `docker rm -f sim-seminar6-load-gateway`. Эти команды не затрагивают основной состав Security Incident Manager.
