from datetime import datetime
from pathlib import Path
import tarfile
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", ".git", ".pytest_cache", "__pycache__", "backups", "dist", ".codex", ".agents", ".aws"}
SKIP_FILES = {".env", ".DS_Store", "AGENTS.md"}


def main() -> None:
    destination = ROOT / "dist"
    destination.mkdir(exist_ok=True)
    stamp = datetime.now(ZoneInfo("Europe/Moscow")).strftime("%Y%m%dT%H%M%S")
    archive = destination / f"security-incident-manager-source-{stamp}.tar.gz"
    if archive.exists():
        raise SystemExit(f"Архив уже существует: {archive.name}; файл не перезаписан")
    with tarfile.open(archive, "w:gz") as output:
        for path in sorted(ROOT.rglob("*")):
            relative = path.relative_to(ROOT)
            if any(part in SKIP_DIRS for part in relative.parts) or path.name in SKIP_FILES:
                continue
            if path.is_symlink():
                continue
            output.add(path, arcname=Path("security-incident-manager") / relative, recursive=False)
    archive.chmod(0o600)
    print(f"Создан {archive.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
