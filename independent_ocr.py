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
