import os
import re
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parent.parent
DECK = "presentation/output/Security-Incident-Manager-1-10.pptx"
PROJECT_FILES = (
    "README.md", "DEMO.md", ".env.example", ".dockerignore", ".gitignore",
    "compose.yaml", "compose.firewall.yaml", "compose.ha.yaml", "compose.secure.yaml",
    "compose.monitoring.yaml", "compose.siem.yaml", "backend/Dockerfile",
    "backend/requirements*.txt", "backend/app/*.py", "frontend/Dockerfile",
    "frontend/*.html", "frontend/*.css", "frontend/*.js", "frontend/*.conf",
    "database/*.sql", "scripts/*.py", "scripts/*.sh", "tests/*.py", "tests/*.sh",
    "docs/*.md", "source_materials/*.docx", "infrastructure/k8s/*.yaml",
    "infrastructure/firewall/Dockerfile", "infrastructure/firewall/*.py",
    "infrastructure/ha/*.cfg", "infrastructure/ha/*.conf", "infrastructure/ha/patroni/Dockerfile",
    "infrastructure/ha/patroni/*.py", "infrastructure/ha/patroni/*.sh",
    "infrastructure/monitoring/*.yaml", "infrastructure/monitoring/*.cfg",
    "infrastructure/monitoring/*.conf", "infrastructure/monitoring/*.json",
    "infrastructure/monitoring/enabled_plugins", "infrastructure/security/waf-*.template",
    "infrastructure/security/waf-rules.conf", "infrastructure/siem/logstash.conf",
    "infrastructure/siem/opensearch-root-ca.pem", "presentation/terminal-screenshots/*.png",
    "evidence/assignments-6-10/6/load-*.txt", "evidence/assignments-6-10/6/recheck-minikube.txt",
    "evidence/assignments-6-10/10/alerts.jsonl", DECK,
)
SCREENSHOTS = {
    6: ("browser.jpg", "browser-recheck.jpg", "audit-recheck.jpg", "load-test.png", "pods-and-balancing.png",
        "kubernetes-endpoints.jpg", "kubernetes-incident-card.jpg"),
    7: ("rbac.png", "tls-acl.png", "certificate-rotation.png", "role-http-results.jpg"),
    8: ("waf-rules.png", "grafana-rate-limit.jpg", "waf-decisions.jpg"),
    9: ("grafana.jpg", "prometheus-app.jpg", "prometheus-targets.jpg"),
    10: ("elk-kibana.jpg", "graylog-search.jpg", "splunk-sources.jpg", "splunk-alerts.jpg",
         "splunk-failure-alert.jpg", "splunk-warning-alert.jpg", "kibana-worker-events.jpg",
         "kibana-event-document.jpg"),
}
PRIVATE_KEY = re.compile(rb"-{5}BEGIN [A-Z0-9 ]*PRIVATE KEY-{5}")


def project_files():
    patterns = list(PROJECT_FILES)
    for stage, names in SCREENSHOTS.items():
        patterns.extend(f"evidence/assignments-6-10/{stage}/{name}" for name in names)
    selected = set()
    for pattern in patterns:
        matches = sorted(ROOT.glob(pattern))
        if not matches:
            raise SystemExit(f"Для сборки не хватает файла: {pattern}")
        for path in matches:
            if not path.is_file() or path.resolve() != path:
                raise SystemExit(f"Ожидался обычный файл проекта: {path.relative_to(ROOT)}")
            if PRIVATE_KEY.search(path.read_bytes()):
                raise SystemExit(f"Обнаружен закрытый ключ в {path.relative_to(ROOT)}")
            selected.add(path)
    return sorted(selected)


def main() -> None:
    files = project_files()
    directory = ROOT / "dist"
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = directory / f"security-incident-manager-source-{stamp}.tar.gz"
    with NamedTemporaryFile(dir=directory, suffix=".tmp") as temp:
        with tarfile.open(fileobj=temp, mode="w:gz", compresslevel=6) as output:
            for path in files:
                relative = path.relative_to(ROOT)
                info = output.gettarinfo(str(path), arcname=str(Path("security-incident-manager") / relative))
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with path.open("rb") as source:
                    output.addfile(info, source)
        temp.flush()
        try:
            os.link(temp.name, archive)
        except FileExistsError:
            raise SystemExit(f"Архив с этим временем уже создан: {archive.name}") from None
    print(f"Создан {archive.relative_to(ROOT)} ({len(files)} файлов)")


if __name__ == "__main__":
    main()
