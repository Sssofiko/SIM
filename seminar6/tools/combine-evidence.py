#!/usr/bin/env python3

from pathlib import Path
import re


project = Path(__file__).resolve().parents[2]
seminar = project / "seminar6"
output = seminar / "seminar6-full-command-output.txt"
source_dirs = [seminar / "evidence" / "setup", seminar / "evidence" / "command-output"]
extensions = {".txt", ".json", ".jsonl"}
sources = [
    path
    for directory in source_dirs
    for path in sorted(directory.iterdir())
    if path.is_file() and path.suffix in extensions
]
if not sources:
    raise SystemExit("Текстовые выводы не найдены")

ansi = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
terminal_metadata = re.compile(
    r"^\s*(?:Хост:|Время(?:\s*\([^)]*\))?:|Дата(?:\s*\([^)]*\))?:)"
)

with output.open("w", encoding="utf-8", newline="\n") as destination:
    for source in sources:
        original = source.read_bytes().decode("utf-8", errors="replace")
        readable = ansi.sub("", original.replace("\r\n", "\n").replace("\r", "\n"))
        readable = "".join(
            line for line in readable.splitlines(keepends=True)
            if not terminal_metadata.match(line)
        )
        destination.write(readable)
        if not readable.endswith("\n"):
            destination.write("\n")
        destination.write("\n")

print(f"Создан {output} из {len(sources)} исходных файлов")
