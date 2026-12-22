"""Page-level PDF coverage, local Qwen3-VL and separately opted-in Gemini."""
from __future__ import annotations
from time import perf_counter
import pymupdf as fitz
from independent_ocr import windows_ocr, transcripts_agree, inspect_field_evidence
from qwen3_vl_ocr import DEFAULT_VISION_MODEL
from engine import MAX_FILE_BYTES, MAX_TEXT

MAX_GEMINI_PAGES_PER_REVIEW = 2


def extract_bundle(pdfs, use_gemini=False, transcriber=None,
                   use_local_vision=False, local_transcriber=None,
                   local_vision_model=DEFAULT_VISION_MODEL, independent_transcriber=None):
    from gemini_ocr import transcribe_pdf, GeminiUnavailable
    from qwen3_vl_ocr import transcribe_pdf_page, LocalVisionUnavailable
    transcriber = transcriber or transcribe_pdf
    local_transcriber = local_transcriber or transcribe_pdf_page
    independent_transcriber = independent_transcriber or windows_ocr
    started = perf_counter()
    texts, coverage, issues = {}, {}, []
    processed = []
    attempted_pages = set()
    local_failed = False
    gemini_failed = False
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
                corroboration = "not_applicable"
                evidence = None
                text = native
                if needs_review:
                    mode = "unverified"
                    page_bytes = None
                    def single_page_bytes():
                        nonlocal page_bytes
                        if page_bytes is None:
                            with fitz.open() as one:
                                one.insert_pdf(doc, from_page=i, to_page=i)
                                page_bytes = one.tobytes()
                        return page_bytes

                    page_key = (kind, i + 1)
                    page_allowed = False
                    if use_local_vision or use_gemini:
                        if page_key in attempted_pages:
                            page_allowed = True
                        elif len(attempted_pages) < MAX_GEMINI_PAGES_PER_REVIEW:
                            attempted_pages.add(page_key)
                            page_allowed = True
                        else:
                            limited = True

                    # Local Qwen3-VL is attempted first and never sends content to a cloud.
                    if use_local_vision and not local_failed and page_allowed:
                        try:
                            text = local_transcriber(single_page_bytes(), kind, local_vision_model)
                            if not isinstance(text, str) or not text.strip():
                                raise LocalVisionUnavailable("Empty local vision transcript.")
                            processed.append({"document": kind, "page": i + 1, "provider": "ollama", "model": local_vision_model})
                            mode = "qwen3-vl"
                            # Do not trust even plausible AI output until a separate
                            # OCR engine independently reads the original page.
                            try:
                                independent = independent_transcriber(single_page_bytes())
                                corroboration = "matched" if transcripts_agree(text, independent) else "mismatch"
                                evidence = inspect_field_evidence(text, independent)
                            except Exception:
                                corroboration = "unavailable"
                            if corroboration != "matched":
                                targets = (", ".join(evidence["unconfirmed_fields"][:8]) if evidence else "")
                                detail = (f"Page {i+1}: independent OCR {corroboration}. "
                                          + (f"Prioritise these unconfirmed labels/cells: {targets}. " if targets else "")
                                          + "Inspect source for omitted rows and verify any remaining uncertainty.")
                                flag(kind, "LOCAL_VISION_UNCORROBORATED", detail)
                        except (LocalVisionUnavailable, ValueError, OSError):
                            local_failed = True
                    elif use_local_vision and not page_allowed:
                        limited = True

                    # Gemini is an independent opt-in and may serve as fallback only if enabled.
                    if mode == "unverified" and use_gemini and not gemini_failed and page_allowed:
                        try:
                            text = transcriber(single_page_bytes(), kind)
                            if not isinstance(text, str) or not text.strip():
                                raise GeminiUnavailable("Empty OCR transcript.")
                            processed.append({"document": kind, "page": i + 1, "provider": "gemini"})
                            mode = "gemini"
                            flag(kind, "AI_OCR_TRANSCRIPTION_REVIEW",
                                 f"Page {i+1}: Gemini transcription is cloud-assisted; verify its extracted values against the original.")
                        except (GeminiUnavailable, ValueError, OSError):
                            gemini_failed = True
                            text = native

                    if mode == "unverified" and (use_local_vision or use_gemini) and len(processed) >= MAX_GEMINI_PAGES_PER_REVIEW:
                        limited = True
                    if mode == "unverified":
                        if use_local_vision and local_failed and not use_gemini:
                            flag(kind, "LOCAL_VISION_STOPPED",
                                 f"Page {i+1}: local vision processing failed or stopped; this page remains unverified.")
                        elif use_gemini and gemini_failed:
                            flag(kind, "GEMINI_OCR_STOPPED",
                                 f"Page {i+1}: Gemini OCR stopped after an earlier request failed; this page remains unverified.")
                        elif limited:
                            flag(kind, "VISION_PAGE_BUDGET_REACHED",
                                 f"Page {i+1}: the two-page vision limit for this review was reached; this page was not sent.")
                        else:
                            flag(kind, "PDF_PAGE_UNVERIFIED",
                                 f"Page {i+1}: no vision provider processed this scanned/image-heavy page.")
                        text = native + "\n[UNREADABLE]"
                    elif "[UNREADABLE]" in text.upper():
                        flag(kind, "AI_OCR_UNREADABLE",
                             f"Page {i+1}: vision OCR marked one or more cells unreadable; only those uncertain values require review.")
                parts.append(text)
                records.append({"page": i+1, "method": mode,
                                "native_characters": len(native.strip()),
                                "image_dominant": image_dominant,
                                "independent_corroboration": corroboration,
                                "independent_field_evidence": evidence})
            text = "\n".join(parts)
            if len(text) > MAX_TEXT:
                flag(kind, "PDF_TEXT_TRUNCATED", "Extracted text exceeded the processing limit.")
                text = text[:MAX_TEXT]
            texts[kind] = text or "[UNREADABLE]"
            coverage[kind] = records
    failed = local_failed or gemini_failed
    status = {"local_vision_stopped_on_error": local_failed, "gemini_stopped_on_error": gemini_failed, "enabled": bool(use_gemini or use_local_vision), "local_vision_enabled": bool(use_local_vision), "gemini_enabled": bool(use_gemini), "status": ("partial_failure" if (failed or limited) and processed else
              "fallback" if failed or limited else "applied" if processed else
              "not_needed" if (use_gemini or use_local_vision) else "disabled"),
              "documents_processed": sorted({p["document"] for p in processed}),
              "pages_processed": processed, "page_coverage": coverage,
              "page_limit_per_review": MAX_GEMINI_PAGES_PER_REVIEW,
              "extraction_ms": round((perf_counter() - started) * 1000, 1)}
    warnings = []
    if failed:
        warnings.append("Each failed vision provider stops after its first error; only an independently enabled provider may continue.")
    if limited:
        warnings.append(f"Vision OCR page limit ({MAX_GEMINI_PAGES_PER_REVIEW} per review) reached; remaining scanned pages were not sent.")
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
