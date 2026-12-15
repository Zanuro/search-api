"""One isolated parser process per binary file. No extraction to disk or external links."""

import io
import resource
import sys
import zipfile

from defusedxml.ElementTree import fromstring

MAX_CHARS = 400_000
MAX_PAGES = 250
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def pdf_text(raw: bytes) -> tuple[list[int], str]:
    import pypdfium2 as pdf

    if not raw.startswith(b"%PDF-"):
        raise ValueError
    with pdf.PdfDocument(raw) as document:
        pages = len(document)
        if pages > MAX_PAGES:
            raise OverflowError
        starts = []
        texts = []
        size = 0
        for page in document:
            try:
                textpage = page.get_textpage()
                if textpage.count_chars() > MAX_CHARS - size:
                    raise OverflowError
                text = textpage.get_text_bounded().replace("\r\n", "\n")
                starts.append(size + len(texts))  # one newline between pages
                size += len(text)
                texts.append(text)
            finally:
                page.close()
        return starts, "\n".join(texts)


def word_text(raw: bytes) -> tuple[int, str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > 8 * 1024 * 1024 or len(archive.infolist()) > 4096:
            raise OverflowError
        if info.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED):
            raise ValueError
        root = fromstring(archive.read(info), forbid_dtd=True)
    if root.tag != WORD + "document":
        raise ValueError
    pages = 1
    text = []
    for event in root.iter():
        if event.tag == WORD + "t":
            text.append(event.text or "")
        elif event.tag in {WORD + "p", WORD + "br", WORD + "tab", WORD + "lastRenderedPageBreak"}:
            text.append("\n")
            if event.tag == WORD + "lastRenderedPageBreak" or event.get(WORD + "type") == "page":
                pages += 1
    return pages, "".join(text).strip()


if __name__ == "__main__":
    if sys.platform == "linux":
        memory = 512 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    raw = sys.stdin.buffer.read()
    try:
        if sys.argv[1] == "pdf":
            starts, text = pdf_text(raw)
            pages = len(starts)
        else:
            pages, text = word_text(raw)
            starts = []
        if pages > MAX_PAGES or len(text) > MAX_CHARS:
            raise OverflowError
    except OverflowError:
        sys.exit(2)
    header = " ".join(map(str, [pages, *starts]))
    sys.stdout.buffer.write(f"{header}\n{text}".encode())
