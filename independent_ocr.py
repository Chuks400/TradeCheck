"""Conservative cross-check of local vision against independent Windows OCR."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unicodedata

import pymupdf


def _normalized_lines(text: str) -> tuple[str, ...]:
    # Retain case, punctuation, digits, signs, cell separators and row order.
    # In particular, a blank cell must not disappear during comparison.
    text = unicodedata.normalize("NFC", text)
    return tuple("|".join(" ".join(cell.split()) for cell in line.split("|"))
                 for line in text.splitlines() if line.strip())


def transcripts_agree(vision: str, independent: str) -> bool:
    if not isinstance(vision, str) or not isinstance(independent, str):
        return False
    if not vision.strip() or not independent.strip():
        return False
    if "[UNREADABLE]" in vision.upper() or "[UNREADABLE]" in independent.upper():
        return False
    left = _normalized_lines(vision)
    return bool(left) and left == _normalized_lines(independent)


def windows_ocr(pdf_bytes: bytes) -> str:
    """Read page pixels using the built-in Windows OCR engine; no network."""
    if os.name != "nt":
        raise RuntimeError("Windows OCR is unavailable on this platform.")
    script = Path(__file__).with_name("windows_ocr.ps1")
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    with tempfile.TemporaryDirectory(prefix="tradecheck-ocr-") as folder:
        image = Path(folder) / "page.png"
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.page_count != 1 or doc.needs_pass:
                raise ValueError("Expected one unencrypted PDF page.")
            page = doc[0]
            scale = min(2.5, 3000 / max(page.rect.width, page.rect.height))
            page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).save(str(image))
        completed = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-File", str(script), "-ImagePath", str(image)],
            capture_output=True, timeout=25, check=True, encoding="utf-8", errors="strict",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if not completed.stdout.strip() or len(completed.stdout) > 100_000:
        raise RuntimeError("Independent OCR returned no usable text.")
    return completed.stdout.strip()


def inspect_field_evidence(vision: str, independent: str) -> dict:
    """Identify which AI-read labels/table cells lack exact independent OCR evidence.

    This narrows human review targets but NEVER overrides the conservative
    full-page agreement gate. Windows OCR may skip a whole row or misread a
    field, so a reported match is not an independent approval.
    """
    import re
    def compact(value: str) -> str:
        value = unicodedata.normalize("NFC", value).casefold().strip()
        value = re.sub(r"\s*([-/.])\s*", r"\1", value)
        return " ".join(value.split())
    def contains_cell(line: str, value: str) -> bool:
        value = compact(value)
        if not value:
            return False
        hay = compact(line)
        return re.search(r"(?<![a-z0-9])" + re.escape(value) + r"(?![a-z0-9])", hay) is not None
    src = [line.strip() for line in independent.splitlines() if line.strip()]
    lines = [line.strip() for line in vision.splitlines() if line.strip()]
    unconfirmed = []
    supported = 0
    examined = 0
    for line in lines:
        if "|" in line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        if not value.strip() or len(key) > 60:
            continue
        examined += 1
        candidates = [row.split(":", 1)[1] for row in src
                      if ":" in row and compact(row.split(":", 1)[0]) == compact(key)]
        if len(candidates) == 1 and compact(candidates[0]) == compact(value):
            supported += 1
        else:
            unconfirmed.append(key.strip())
    header = None
    for line in lines:
        if "|" not in line:
            continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 3 and any("description" in c.lower() for c in cells) and any("quantity" in c.lower() for c in cells):
            header = cells
            continue
        if header is None or len(cells) != len(header) or line.lower().startswith("total"):
            continue
        sku = cells[0].strip()
        if not sku or sku.lower() in ("style no", "sku", "item"):
            continue
        rows = [row for row in src if contains_cell(row, sku)]
        if len(rows) > 1 and len(cells) >= 4:
            # Repeated style codes require an unambiguous size/colour variant.
            rows = [row for row in rows if contains_cell(row, cells[2]) and contains_cell(row, cells[3])]
        for column, value in zip(header, cells):
            if not value:
                continue
            examined += 1
            if len(rows) == 1 and contains_cell(rows[0], value):
                supported += 1
            else:
                unconfirmed.append(sku + ": " + column)
    return {
        "supported_values": supported, "examined_values": examined,
        "unconfirmed_fields": list(dict.fromkeys(unconfirmed))[:25],
        "unconfirmed_count": len(set(unconfirmed)),
    }
