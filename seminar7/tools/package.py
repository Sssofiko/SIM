"""Собрать пакет семинара без локальных закрытых ключей и временных файлов."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


root = Path(__file__).resolve().parents[2]
output = root / "seminar7" / "seminar7-submission-20261120.zip"

seminar_files = [
    path
    for path in (root / "seminar7").rglob("*")
    if path.is_file() and path.suffix != ".zip" and "__pycache__" not in path.parts
]
stand_files = [path for path in (root / "seminar7-stand").iterdir() if path.is_file()]
source_document = root / "source_materials" / "Seminar_7_komandy_studentam.docx"
files = sorted(seminar_files + stand_files + [source_document])

with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for path in files:
        archive.write(path, path.relative_to(root))

with ZipFile(output) as archive:
    names = archive.namelist()
    assert archive.testzip() is None
    assert not any("/certs/" in name or name.endswith((".key", ".csr", ".srl")) for name in names)
    assert len(names) == len(files)

print(f"Пакет создан: {output} ({len(files)} файлов)")
