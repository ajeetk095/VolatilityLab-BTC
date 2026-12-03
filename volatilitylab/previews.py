"""Safe in-app previews of the project's research files (allow-listed folder, size-capped, e-mails redacted)."""
from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

from defusedxml import ElementTree as SafeET

from .config import RESEARCH_DIR
from .security import redact_emails

ALLOWED_SUFFIXES = {".ipynb", ".docx", ".pptx", ".pdf", ".md"}
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_XML_BYTES = 8 * 1024 * 1024  # per XML part, guards against decompression bombs
MAX_TEXT_CHARS = 200_000
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


@dataclass(frozen=True)
class ResearchFile:
    path: Path
    name: str
    size: int
    kind: str  # notebook | report | slides | pdf | text


def list_research_files(folder: Path = RESEARCH_DIR) -> list[ResearchFile]:
    """Only regular files directly inside the research folder, with allow-listed extensions."""
    if not folder.is_dir():
        return []
    kinds = {".ipynb": "notebook", ".docx": "report", ".pptx": "slides", ".pdf": "pdf", ".md": "text"}
    out = []
    for p in sorted(folder.iterdir()):
        if p.is_symlink() or not p.is_file() or p.name.startswith(".") or p.suffix.lower() not in ALLOWED_SUFFIXES:
            continue
        size = p.stat().st_size
        if size <= MAX_FILE_BYTES:
            out.append(ResearchFile(p, p.name, size, kinds[p.suffix.lower()]))
    return out


def notebook_cells(path: Path) -> list[tuple[str, str, str]]:
    """(cell_type, source, text_output) for each cell, with e-mail addresses redacted."""
    nb = json.loads(path.read_text(encoding="utf-8"))
    cells = []
    for cell in nb.get("cells", []):
        src = redact_emails("".join(cell.get("source", [])))[:20_000]
        outs = "".join("".join(o.get("text", [])) for o in cell.get("outputs", []) if isinstance(o, dict))
        cells.append((cell.get("cell_type", "code"), src, redact_emails(outs)[:5_000]))
    return cells


def _read_part(archive: zipfile.ZipFile, name: str) -> bytes:
    info = archive.getinfo(name)
    if info.file_size > MAX_XML_BYTES:
        raise ValueError(f"{name} is too large to preview")
    return archive.read(name)


def office_text(path: Path) -> list[tuple[str, str]]:
    """Readable text from a .docx (one block of paragraphs) or .pptx (one block per slide)."""
    blocks: list[tuple[str, str]] = []
    total = 0
    with zipfile.ZipFile(path) as archive:
        if path.suffix.lower() == ".docx":
            root = SafeET.fromstring(_read_part(archive, "word/document.xml"))
            paras = ["".join(t.text or "" for t in p.iter(f"{_W}t")) for p in root.iter(f"{_W}p")]
            text = redact_emails("\n\n".join(x.strip() for x in paras if x.strip()))
            blocks.append(("Document text", text[:MAX_TEXT_CHARS]))
        else:
            slides = sorted((n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
            for n in slides:
                root = SafeET.fromstring(_read_part(archive, n))
                text = redact_emails(" ".join((t.text or "").strip() for t in root.iter(f"{_A}t") if (t.text or "").strip()))
                total += len(text)
                if text and total < MAX_TEXT_CHARS:
                    number = re.findall(r"\d+", n)[-1]
                    blocks.append((f"Slide {number}", text))
    return blocks
