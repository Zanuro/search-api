"""Validate the file as well as its extracted text before accepting an import."""

import os
import subprocess
import sys
from pathlib import Path

from pydantic import ValidationError

from search_api.domain.documents import FileText

PART_BYTES = 4 * 1024 * 1024
MAX_BYTES = 25 * 1024 * 1024
TOO_LARGE = "Limit exceeded. Use up to 25 MiB, 250 pages, 400,000 characters and 80,000 words."


class UploadError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status


def file_type(name: str) -> str:
    ext = Path(name).suffix.lower().lstrip(".")
    if ext not in {"pdf", "docx", "txt"}:
        raise UploadError(415, "Choose a text PDF, DOCX or UTF-8 TXT file.")
    return ext


def extract(name: str, title: str | None, raw: bytes) -> tuple[FileText, bool]:
    kind = file_type(name)
    pages = 1
    starts: list[int] = []
    if len(raw) > MAX_BYTES:
        raise UploadError(413, TOO_LARGE)
    if kind != "txt":
        # The child has a time budget and no application credentials in its environment.
        try:
            result = subprocess.run(
                [sys.executable, "-P", str(Path(__file__).with_name("parser.py")), kind],
                input=raw,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env={"PYTHONPATH": os.pathsep.join(sys.path)},
                timeout=10,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise UploadError(422, "File took too long to read. Try a smaller export.") from exc
        if result.returncode == 2:
            raise UploadError(413, TOO_LARGE)
        if result.returncode != 0:
            raise UploadError(422, "Cannot read this file. Check its format and remove encryption.")
        count, _, body = result.stdout.partition(b"\n")
        pages, *starts = map(int, count.split())
    else:
        body = raw
    try:
        content = body.decode("utf-8" if starts else "utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UploadError(422, "Text files must use UTF-8.") from exc
    words = len(content.split())
    if len(content) > 400_000 or words > 80_000:
        raise UploadError(413, TOO_LARGE)
    if not content.strip():
        raise UploadError(422, "No readable text. Run OCR on scanned pages before uploading.")
    try:
        doc = FileText(
            title=title or Path(name.replace("\\", "/")).stem,
            content=content,
            pdf_page_starts=starts,
        )
    except ValidationError as exc:
        raise UploadError(
            422, "Check the title (1-300 characters) and remove null characters."
        ) from exc
    large = len(raw) >= 2 * 1024 * 1024 or pages > 20 or len(content) > 20_000 or words > 4000
    return doc, large
