"""Page-level PDF coverage checks and opt-in Gemini transcription."""
from __future__ import annotations
from time import perf_counter
import fitz
from engine import MAX_FILE_BYTES, MAX_TEXT

MAX_GEMINI_PAGES_PER_REVIEW = 2


def extract_bundle(pdfs, use_gemini=False, transcriber=None):
    from gemini_ocr import transcribe_pdf, GeminiUnavailable
    transcriber = transcriber or transcribe_pdf
    started = perf_counter()
    texts, coverage, issues = {}, {}, []
    processed = []
    failed = False
    limited = False

    def flag(kind, code, detail):
        issues.append(dict(severity="amber", code=code, field=kind,
                           label=f"{kind.title()} PDF coverage", detail=detail,
                           action="Check the original PDF page and confirm all values before finalising.",
                           invoice_value=None, packing_value=None, confidence=None,
                           source_documents=[kind]))

    for kind, blob in pdfs.items():
        if not blob or len(blob) > MAX_FILE_BYTES:
            raise ValueError("PDF is empty or exceeds 8 MB.")
        try:
            doc = fitz.open(stream=blob, filetype="pdf")
        except Exception as exc:
            raise ValueError("Cannot open PDF.") from exc
        with doc:
            if doc.needs_pass or not 1 <= doc.page_count <= 10:
                raise ValueError("PDF must be unencrypted and contain 1 to 10 pages.")
            parts, records = [], []
            for i, page in enumerate(doc):
                native = page.get_text(sort=True)
                # A large raster image with a sparse text overlay may hide an entire table.
                image_area = max(((r & page.rect).get_area()
                                  for info in page.get_image_info()
                                  for r in [fitz.Rect(info["bbox"])]), default=0)
                image_dominant = image_area >= 0.25 * page.rect.get_area()
                needs_review = not native.strip() or image_dominant
                mode = "native"
                text = native
                if needs_review:
                    mode = "unverified"
                    if use_gemini and not failed and len(processed) < MAX_GEMINI_PAGES_PER_REVIEW:
                        try:
                            with fitz.open() as one:
                                one.insert_pdf(doc, from_page=i, to_page=i)
                                text = transcriber(one.tobytes(), kind)
                            if not isinstance(text, str) or not text.strip():
                                raise GeminiUnavailable("Empty OCR transcript.")
                            processed.append({"document": kind, "page": i + 1})
                            mode = "gemini"
                            flag(kind, "AI_OCR_TRANSCRIPTION_REVIEW",
                                 f"Page {i+1}: AI transcription requires comparison with the original.")
                        except (GeminiUnavailable, ValueError, OSError):
                            failed = True
                            text = native
                    if mode == "unverified":
                        if use_gemini and failed:
                            flag(kind, "GEMINI_OCR_STOPPED",
                                 f"Page {i+1}: Gemini OCR was stopped after an earlier request failed. This page and subsequent scanned pages were not sent.")
                        elif use_gemini and len(processed) >= MAX_GEMINI_PAGES_PER_REVIEW:
                            limited = True
                            flag(kind, "GEMINI_PAGE_BUDGET_REACHED",
                                 f"Page {i+1}: the {MAX_GEMINI_PAGES_PER_REVIEW}-page Gemini limit for this review was reached. This page was not sent.")
                        else:
                            flag(kind, "PDF_PAGE_UNVERIFIED",
                                 f"Page {i+1}: missing selectable text or substantial raster content; extraction coverage is uncertain.")
                        text += "\n[UNREADABLE]"
                parts.append(text)
                records.append({"page": i+1, "method": mode,
                                "native_characters": len(native.strip()),
                                "image_dominant": image_dominant})
            text = "\n".join(parts)
            if len(text) > MAX_TEXT:
                flag(kind, "PDF_TEXT_TRUNCATED", "Extracted text exceeded the processing limit.")
                text = text[:MAX_TEXT]
            texts[kind] = text or "[UNREADABLE]"
            coverage[kind] = records
    status = {"enabled": use_gemini, "status": ("partial_failure" if (failed or limited) and processed else
              "fallback" if failed or limited else "applied" if processed else
              "not_needed" if use_gemini else "disabled"),
              "documents_processed": sorted({p["document"] for p in processed}),
              "pages_processed": processed, "page_coverage": coverage,
              "page_limit_per_review": MAX_GEMINI_PAGES_PER_REVIEW,
              "extraction_ms": round((perf_counter() - started) * 1000, 1)}
    warnings = []
    if failed:
        warnings.append("Gemini OCR stopped after the first failed request; remaining scanned pages were not sent.")
    if limited:
        warnings.append(f"Gemini OCR page limit ({MAX_GEMINI_PAGES_PER_REVIEW} per review) reached; remaining scanned pages were not sent.")
    if warnings:
        status["warning"] = " ".join(warnings) + " Unverified pages require manual review."
    return texts, status, issues


def apply_coverage(result, status, issues):
    result["ocr"] = status
    result["issues"].extend(issues)
    summary = result["summary"]
    summary["checks"] += len(issues)
    summary["flags"] = len(result["issues"])
    summary["critical"] = sum(i["severity"] == "red" for i in result["issues"])
    summary["review"] = sum(i["severity"] == "amber" for i in result["issues"])
    result["status"] = "red" if summary["critical"] else "amber" if summary["review"] else "green"
    summary["review_engine_ms"] = summary["processing_ms"]
    summary["processing_ms"] = round(summary["processing_ms"] + status["extraction_ms"], 1)
    return result
