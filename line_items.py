"""Conservative multi-line textile trade-document extraction and reconciliation.

Only structured tables with an identifiable header are parsed. Ambiguous rows
are surfaced for manual review; row order is never used as an item identifier.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
import re
from typing import Any

# Aliases are deliberately explicit. Add a new alias only with a regression test.
ALIASES = {
    "line_no": {"no", "line", "line no", "line number", "item no", "item number", "序号", "项次"},
    "sku": {"sku", "style", "style no", "style number", "style code", "article", "article no",
            "item code", "product code", "material no", "款号", "货号", "产品编号", "商品编码"},
    "description": {"description", "product", "goods description", "item description",
                    "product description", "product name", "description of goods",
                    "商品名称", "商品名称及规格型号", "品名", "产品名称"},
    "hs_code": {"hs", "hs code", "hs no", "hs number", "hts", "hts code", "commodity code",
                "商品编号", "税则号列"},
    "quantity": {"qty", "quantity", "qty pcs", "quantity pcs", "quantity (pcs)", "pcs",
                 "pieces", "数量", "数量及单位", "成交数量"},
    "unit": {"unit", "uom", "unit of measure", "单位"},
    "size": {"size", "尺码", "规格"},
    "color": {"color", "colour", "颜色"},
    "unit_price": {"unit price", "unit price usd", "price per unit", "unit value", "单价"},
    "line_total": {"amount", "line amount", "line total", "total price", "total amount",
                   "value", "amount usd", "金额", "总价"},
    "cartons": {"cartons", "ctn", "ctns", "carton qty", "packages", "package count", "件数", "箱数"},
    "gross_kg": {"gross weight", "gross weight kg", "gross wt", "gross wt kg", "gross kg", "g w", "g w kg", "毛重"},
    "net_kg": {"net weight", "net weight kg", "net wt", "net wt kg", "net kg", "n w", "n w kg", "净重"},
}
LABELS = {
    "sku": "SKU / style", "description": "Product description", "hs_code": "HS code",
    "quantity": "Quantity", "unit": "Unit", "size": "Size", "color": "Colour",
    "unit_price": "Unit price", "line_total": "Line amount", "cartons": "Cartons",
    "gross_kg": "Gross weight", "net_kg": "Net weight",
}
NUMERIC_FIELDS = {"quantity", "unit_price", "line_total", "cartons", "gross_kg", "net_kg"}
MAX_ROWS = 200


def _normalise_header(value: str) -> str:
    value = value.casefold().replace("&", " and ")
    value = value.replace("（", "(").replace("）", ")")
    value = re.sub(r"\s+", " ", value).strip()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", value)


_ALIAS_LOOKUP = {
    _normalise_header(alias): field
    for field, aliases in ALIASES.items()
    for alias in aliases
}


def _split_cells(line: str) -> tuple[list[str], str] | None:
    stripped = line.strip()
    if not stripped:
        return None
    if "|" in stripped:
        # Preserve empty boundary cells unless both Markdown borders are present.
        body = stripped[1:-1] if stripped.startswith("|") and stripped.endswith("|") else stripped
        cells = [cell.strip() for cell in body.split("|")]
        return cells, "pipe"
    if "\t" in stripped:
        return [cell.strip() for cell in stripped.split("\t")], "tab"
    if re.search(r"\s{2,}", stripped):
        return [cell.strip() for cell in re.split(r"\s{2,}", stripped)], "spaces"
    return None


def _header_map(cells: list[str]) -> dict[int, str] | None:
    mapping: dict[int, str] = {}
    for index, cell in enumerate(cells):
        field = _ALIAS_LOOKUP.get(_normalise_header(cell))
        if field and field not in mapping.values():
            mapping[index] = field
    fields = set(mapping.values())
    if len(cells) >= 3 and {"description", "quantity"}.issubset(fields):
        return mapping
    return None


def _is_separator(line: str) -> bool:
    compact = line.replace("|", "").replace(":", "").replace("-", "").replace(" ", "")
    return not compact


def _cell_value(cells: list[str], mapping: dict[int, str], field: str) -> str | None:
    for index, name in mapping.items():
        if name == field and index < len(cells):
            value = re.sub(r"\s+", " ", cells[index]).strip()
            return value or None
    return None


def _variant_key(row: dict[str, Any]) -> str:
    parts = [str(row.get(name) or "").casefold().strip() for name in ("size", "color")]
    return "|".join(parts)


def _description_key(row: dict[str, Any]) -> str:
    value = str(row.get("description") or "").casefold()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", value)
    return " ".join(value.split())


def _candidate(row: dict[str, Any], strategy: str) -> str | None:
    variant = _variant_key(row)
    if strategy == "sku" and row.get("sku"):
        return "sku:" + str(row["sku"]).casefold().strip() + "|" + variant
    if strategy == "hs_description" and row.get("hs_code") and row.get("description"):
        hs = re.sub(r"\W", "", str(row["hs_code"])).casefold()
        return "hs:" + hs + "|desc:" + _description_key(row) + "|" + variant
    if strategy == "description" and row.get("description"):
        return "desc:" + _description_key(row) + "|" + variant
    return None


def extract_line_items(text: str, document_kind: str) -> dict:
    """Extract rows only from a recognised table header; never guess column order."""
    if not isinstance(text, str):
        raise ValueError("Document text is invalid.")
    lines = text[:150_000].replace("\u00a0", " ").splitlines()
    header_index = None
    header_cells = None
    mapping = None
    delimiter = None

    for index, line in enumerate(lines):
        split = _split_cells(line)
        if not split:
            continue
        cells, style = split
        candidate = _header_map(cells)
        if candidate:
            header_index, header_cells, mapping, delimiter = index, cells, candidate, style
            break

    result = {
        "document": document_kind, "table_detected": header_index is not None,
        "items": [], "issues": [], "header": header_cells or [],
        "parsed_rows": 0, "unparsed_rows": 0,
    }
    if header_index is None:
        return result

    for line_index in range(header_index + 1, len(lines)):
        line = lines[line_index].strip()
        if not line or _is_separator(line):
            continue
        if re.match(r"^(?:grand\s+)?(?:sub\s*)?total\b|^合计", line, re.I):
            if any(_header_map(cells) for later in lines[line_index+1:]
                   if (parsed := _split_cells(later)) for cells in [parsed[0]]):
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_ADDITIONAL_TABLE",
                    "field": "line_items", "label": f"{document_kind.title()} additional table",
                    "detail": "A further table appears after a subtotal or total; coverage is incomplete.",
                    "action": "Review the additional product table manually.",
                    "source_documents": [document_kind],
                })
            break
        split = _split_cells(line)
        if not split:
            # Continuation text may belong to a wrapped description. Do not silently
            # append it to a neighbouring product; surface it as an ambiguous row.
            if line and result["items"] and not re.match(r"^(?:page\s+\d+|continued)$", line, re.I):
                result["unparsed_rows"] += 1
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_CONTINUATION_UNCERTAIN",
                    "field": "line_items", "label": f"{document_kind.title()} line-item table",
                    "detail": f"Unstructured continuation text on line {line_index + 1} could not be assigned safely to a product row.",
                    "action": "Check the original table and confirm whether this text continues the preceding product description.",
                    "invoice_value": None, "packing_value": None, "confidence": None,
                    "source_documents": [document_kind],
                })
            continue
        cells, style = split
        if _header_map(cells):
            if _header_map(cells) != mapping or len(cells) != len(header_cells):
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_HEADER_CHANGED",
                    "field": "line_items", "label": f"{document_kind.title()} changed table header",
                    "detail": "A later table has a different column arrangement.",
                    "action": "Review the remaining rows manually.",
                    "source_documents": [document_kind],
                })
                break
            continue
        # Some vision OCR engines collapse the pipe for a genuinely blank price.
        # Recover ONLY the uniquely aligned SKU/description/variant/quantity prefix,
        # never infer whether the dangling amount is unit price or line amount.
        uncertain_tail = False
        if len(cells) == len(header_cells) - 1 and delimiter == style == "pipe":
            field_positions = {field: position for position, field in mapping.items()}
            qty_index = field_positions.get("quantity")
            price_index = field_positions.get("unit_price")
            amount_index = field_positions.get("line_total")
            if (qty_index is not None and qty_index == len(header_cells) - 3
                    and price_index == len(header_cells) - 2
                    and amount_index == len(header_cells) - 1
                    and len(cells) >= 5 and cells[0] and cells[1]
                    and re.fullmatch(r"\d+(?:[.,]\d+)?", cells[qty_index])
                    and re.fullmatch(r"\d+(?:[.,]\d+)?", cells[-1])):
                unplaced = cells[-1]
                cells = cells[:qty_index + 1] + ["", ""]
                uncertain_tail = True
                result["unparsed_rows"] += 1
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_PRICE_AMOUNT_ALIGNMENT_UNCERTAIN",
                    "field": "line_items", "label": f"{document_kind.title()} line {line_index + 1}",
                    "detail": f"One table cell was omitted by OCR. Stable identity/quantity cells were retained; the trailing number {unplaced[:45]!r} could be a price or an amount.",
                    "action": "Confirm this item's unit price and amount in the original PDF. Do not fill either value by guessing.",
                    "invoice_value": None, "packing_value": None, "confidence": None,
                    "source_documents": [document_kind],
                })
        if len(cells) != len(header_cells):
            # Ignore ordinary footer text, but flag a likely data row containing numbers.
            if re.search(r"\d", line) and len(cells) >= 2:
                result["unparsed_rows"] += 1
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_ROW_UNPARSED",
                    "field": "line_items", "label": f"{document_kind.title()} line-item row",
                    "detail": f"Table row on line {line_index + 1} has {len(cells)} cells; the header defines {len(header_cells)} columns.",
                    "action": "Inspect the original row; TradeCheck will not guess how shifted or wrapped cells should be assigned.",
                    "invoice_value": None, "packing_value": None, "confidence": None,
                    "source_documents": [document_kind],
                })
            continue

        row = {field: _cell_value(cells, mapping, field) for field in LABELS}
        row["row_number"] = len(result["items"]) + 1
        row["source_line"] = line_index + 1
        if not row.get("description") and not row.get("sku"):
            result["unparsed_rows"] += 1
            result["issues"].append({
                "severity": "amber", "code": "LINE_ITEM_IDENTITY_MISSING",
                "field": "line_items", "label": f"{document_kind.title()} line {line_index+1}",
                "detail": "A table row lacks both SKU and description; it cannot be safely ignored.",
                "action": "Review the source row and identify its product.",
                "source_documents": [document_kind],
            })
            continue
        if not row.get("description") or not row.get("quantity"):
            result["issues"].append({
                "severity": "amber", "code": "LINE_ITEM_REQUIRED_VALUE_MISSING",
                "field": "line_items", "label": f"{document_kind.title()} line {row['row_number']}",
                "detail": "A product row is missing its description or quantity.",
                "action": "Confirm the product description and quantity on the original document.",
                "invoice_value": None, "packing_value": None, "confidence": None,
                "source_documents": [document_kind],
            })
        if any("[UNREADABLE]" in str(value).upper() for value in row.values() if value):
            result["issues"].append({
                "severity": "amber", "code": "LINE_ITEM_UNREADABLE_CELL",
                "field": "line_items", "label": f"{document_kind.title()} line {row['row_number']}",
                "detail": "At least one product-row cell was marked unreadable by extraction.",
                "action": "Inspect the original document and manually confirm every cell in this product row.",
                "invoice_value": None, "packing_value": None, "confidence": None,
                "source_documents": [document_kind],
            })
        for field in NUMERIC_FIELDS & set(mapping.values()):
            if not row.get(field):
                if uncertain_tail and field in ("unit_price", "line_total"):
                    continue
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_PRINTED_COLUMN_EMPTY",
                    "field": field, "label": f"{document_kind.title()} line {row['row_number']}: {LABELS[field]}",
                    "detail": "A recognised numeric column has an empty cell.",
                    "action": "Confirm the missing value from the original document.",
                    "source_documents": [document_kind],
                })
        result["items"].append(row)
        result["parsed_rows"] += 1
        if len(result["items"]) >= MAX_ROWS:
            result["issues"].append({
                "severity": "amber", "code": "LINE_ITEM_ROW_LIMIT",
                "field": "line_items", "label": f"{document_kind.title()} line-item table",
                "detail": f"Only the first {MAX_ROWS} product rows were processed.",
                "action": "Split the document into smaller files and review the remaining rows separately.",
                "invoice_value": None, "packing_value": None, "confidence": None,
                "source_documents": [document_kind],
            })
            break

    if not result["items"] and not result["issues"]:
        result["issues"].append({
            "severity": "amber", "code": "LINE_ITEM_TABLE_EMPTY",
            "field": "line_items", "label": f"{document_kind.title()} line-item table",
            "detail": "A product table header was detected, but no product rows could be extracted.",
            "action": "Inspect the original table and confirm that product rows are visible and readable.",
            "invoice_value": None, "packing_value": None, "confidence": None,
            "source_documents": [document_kind],
        })
    return result


def _field_status(field: str, left: str, right: str, compare_values, description_similarity) -> tuple[str, float | None]:
    if field == "description":
        similarity, _ = description_similarity(left, right)
        return ("match" if similarity >= 0.83 else "review" if similarity >= 0.48 else "mismatch"), similarity
    return compare_values(field, left, right)[0], None


def compare_line_items(invoice: dict, packing: dict, compare_values, description_similarity) -> dict:
    """Pair rows by unique SKU, then HS+description, then unique description."""
    result = {"comparisons": [], "issues": [], "checks": 0, "passed": 0,
              "invoice_rows": len(invoice["items"]), "packing_rows": len(packing["items"]),
              "table_detected": invoice["table_detected"] or packing["table_detected"]}

    result["issues"].extend(invoice["issues"])
    result["issues"].extend(packing["issues"])
    if not result["table_detected"]:
        return result
    if invoice["table_detected"] != packing["table_detected"]:
        result["issues"].append({
            "severity": "amber", "code": "LINE_ITEM_TABLE_MISSING_FROM_DOCUMENT",
            "field": "line_items", "label": "Line-item table coverage",
            "detail": "A product table was detected in only one of the two documents.",
            "action": "Confirm whether the other document contains an item table and provide a readable copy before relying on this review.",
            "invoice_value": invoice["parsed_rows"], "packing_value": packing["parsed_rows"],
            "confidence": None, "source_documents": ["invoice", "packing"],
        })
        return result

    left = invoice["items"]
    right = packing["items"]
    remaining_left = set(range(len(left)))
    remaining_right = set(range(len(right)))
    ambiguous_left: set[int] = set()
    ambiguous_right: set[int] = set()

    for strategy in ("sku", "hs_description", "description"):
        left_groups: dict[str, list[int]] = {}
        right_groups: dict[str, list[int]] = {}
        for index in remaining_left:
            key = _candidate(left[index], strategy)
            if key:
                left_groups.setdefault(key, []).append(index)
        for index in remaining_right:
            key = _candidate(right[index], strategy)
            if key:
                right_groups.setdefault(key, []).append(index)
        for key in set(left_groups) & set(right_groups):
            li, ri = left_groups[key], right_groups[key]
            if len(li) == len(ri) == 1:
                remaining_left.remove(li[0])
                remaining_right.remove(ri[0])
                a, b = left[li[0]], right[ri[0]]
                row_checks = []
                for field in ("sku", "description", "hs_code", "size", "color", "quantity",
                              "unit", "unit_price", "line_total", "cartons", "gross_kg", "net_kg"):
                    av, bv = a.get(field), b.get(field)
                    if av and bv:
                        status, similarity = _field_status(field, av, bv, compare_values, description_similarity)
                        row_checks.append({"field": field, "label": LABELS.get(field, field),
                                           "invoice": av, "packing": bv, "status": status,
                                           "similarity": round(similarity, 3) if similarity is not None else None})
                        result["checks"] += 1
                        if status == "match":
                            result["passed"] += 1
                        elif status == "mismatch":
                            result["issues"].append({
                                "severity": "red", "code": "LINE_ITEM_FIELD_MISMATCH",
                                "field": field, "label": f"Line {a['row_number']}: {LABELS.get(field, field)}",
                                "detail": f"Matched product line differs for {LABELS.get(field, field).lower()}.",
                                "action": "Verify the product row against the original invoice and packing list, then correct the source document.",
                                "invoice_value": av, "packing_value": bv, "confidence": similarity,
                                "source_documents": ["invoice", "packing"],
                            })
                        else:
                            result["issues"].append({
                                "severity": "amber", "code": "LINE_ITEM_FIELD_REVIEW",
                                "field": field, "label": f"Line {a['row_number']}: {LABELS.get(field, field)}",
                                "detail": f"Matched product line needs manual confirmation for {LABELS.get(field, field).lower()}.",
                                "action": "Check both original cells; do not assume the values are equivalent.",
                                "invoice_value": av, "packing_value": bv, "confidence": similarity,
                                "source_documents": ["invoice", "packing"],
                            })
                    elif (field in ("description", "quantity") and bool(av) != bool(bv)):
                        result["checks"] += 1
                        result["issues"].append({
                            "severity": "amber", "code": "LINE_ITEM_REQUIRED_VALUE_MISSING",
                            "field": field, "label": f"Line {a['row_number']}: {LABELS.get(field, field)}",
                            "detail": f"One document is missing the {LABELS.get(field, field).lower()} for a matched product.",
                            "action": "Confirm the missing value from the original source document.",
                            "invoice_value": av, "packing_value": bv, "confidence": None,
                            "source_documents": ["invoice", "packing"],
                        })
                row_status = ("red" if any(x["status"] == "mismatch" for x in row_checks)
                              else "review" if any(x["status"] == "review" for x in row_checks)
                              else "match")
                result["comparisons"].append({
                    "key": key, "invoice_row": a, "packing_row": b,
                    "fields": row_checks, "status": row_status,
                })
            else:
                ambiguous_left.update(li)
                ambiguous_right.update(ri)

    for side, rows, remaining, ambiguous, other in (
        ("invoice", left, remaining_left, ambiguous_left, "packing list"),
        ("packing", right, remaining_right, ambiguous_right, "invoice"),
    ):
        for index in sorted(remaining):
            row = rows[index]
            is_ambiguous = index in ambiguous
            severity = "amber" if is_ambiguous else "red"
            code = "LINE_ITEM_MATCH_AMBIGUOUS" if is_ambiguous else "LINE_ITEM_MISSING_FROM_OTHER_DOCUMENT"
            result["checks"] += 1
            result["issues"].append({
                "severity": severity, "code": code, "field": "line_items",
                "label": f"{side.title()} line {row['row_number']}: {row.get('sku') or row.get('description') or 'Unidentified item'}",
                "detail": ("Multiple rows share the same matching key; TradeCheck cannot pair them safely."
                           if is_ambiguous else f"This product row was not matched in the {other}."),
                "action": ("Add a unique style/SKU and size/colour identifier or review the rows manually."
                           if is_ambiguous else f"Check whether this product is missing from the {other} or was extracted incorrectly."),
                "invoice_value": row.get("description") if side == "invoice" else None,
                "packing_value": row.get("description") if side == "packing" else None,
                "confidence": None, "source_documents": ["invoice", "packing"],
            })
            result["comparisons"].append({
                "key": None, "invoice_row": row if side == "invoice" else None,
                "packing_row": row if side == "packing" else None,
                "fields": [], "status": "review" if is_ambiguous else "mismatch",
            })

    # Per-line weight checks also apply when only the packing list carries weights.
    for side, rows in (("invoice", left), ("packing", right)):
        for row in rows:
            gross, net = row.get("gross_kg"), row.get("net_kg")
            if gross and net:
                result["checks"] += 1
                g = compare_values("gross_kg", gross, gross)[1]
                n = compare_values("net_kg", net, net)[1]
                if g is None or n is None:
                    severity, code = "amber", "LINE_ITEM_WEIGHT_UNREADABLE"
                elif g < n or g < 0 or n < 0:
                    severity, code = "red", "LINE_ITEM_WEIGHT_RULE"
                else:
                    result["passed"] += 1
                    continue
                result["issues"].append({
                    "severity": severity, "code": code, "field": "gross_kg",
                    "label": f"{side.title()} line {row['row_number']}: weights",
                    "detail": "Gross and net weights must be readable, non-negative, and gross must be at least net.",
                    "action": "Confirm the actual product-row weights in the source.",
                    "invoice_value": gross, "packing_value": net, "confidence": None,
                    "source_documents": [side],
                })
    # Per-line arithmetic check: quantity x unit price must reconcile to the row amount.
    for row in left:
        qty, price, amount = (row.get(k) for k in ("quantity", "unit_price", "line_total"))
        if qty and price and amount:
            result["checks"] += 1
            q, p, total = (compare_values("quantity", qty, qty)[1],
                           compare_values("unit_price", price, price)[1],
                           compare_values("line_total", amount, amount)[1])
            if None in (q, p, total):
                result["issues"].append({
                    "severity": "amber", "code": "LINE_ITEM_CALCULATION_UNREADABLE",
                    "field": "line_total", "label": f"Invoice line {row['row_number']}: line amount",
                    "detail": "Quantity, unit price or line amount could not be parsed for arithmetic validation.",
                    "action": "Confirm all three values on the original invoice.",
                    "invoice_value": amount, "packing_value": None, "confidence": None,
                    "source_documents": ["invoice"],
                })
            elif abs(q * p - total) > Decimal("0.02"):
                result["issues"].append({
                    "severity": "red", "code": "LINE_ITEM_CALCULATION_MISMATCH",
                    "field": "line_total", "label": f"Invoice line {row['row_number']}: line amount",
                    "detail": f"Line amount is {total}, but quantity × unit price = {q * p}.",
                    "action": "Check the line calculation and document any discounts or charges separately.",
                    "invoice_value": str(total), "packing_value": str(q * p), "confidence": None,
                    "source_documents": ["invoice"],
                })
            else:
                result["passed"] += 1

    result["summary"] = {
        "invoice_rows": result["invoice_rows"], "packing_rows": result["packing_rows"],
        "matched_rows": sum(1 for row in result["comparisons"] if row["invoice_row"] and row["packing_row"]),
        "checks": result["checks"], "passed": result["passed"],
    }
    return result
