"""Decimal 高精度算术与跨单据校验引擎（R01–R13）：只告警不静默改数。"""

from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

CONTAINER_RE = re.compile(r"^[A-Z]{4}\d{7}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HTS_RE = re.compile(r"^(\d{6}|\d{10}|\d{4}\.\d{2}\.\d{4})$")


def _to_decimal(val: Any) -> Decimal | None:
    if val is None or isinstance(val, bool):
        return None
    s = str(val).strip().replace(",", "").replace("$", "").replace("USD", "").strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _decimal_places(val: Any) -> int:
    s = str(val).strip().replace(",", "")
    if "." in s:
        return len(s.split(".", 1)[1])
    return 0


def _quantize_half_up(d: Decimal, dp: int) -> Decimal:
    q = Decimal("1") if dp <= 0 else Decimal("1." + "0" * dp)
    return d.quantize(q, rounding=ROUND_HALF_UP)


def _fmt(d: Decimal | None) -> str | None:
    if d is None:
        return None
    return format(d, "f")


def _all_doc_items(doc: dict[str, Any]) -> list[dict[str, Any]]:
    items = list(doc.get("line_items") or [])
    for c in doc.get("containers") or []:
        items.extend(c.get("items") or [])
    return items


def _doc_total_qty(doc: dict[str, Any]) -> int | None:
    items = _all_doc_items(doc)
    qtys = [int(x["qty"]) for x in items if x.get("qty") is not None]
    if qtys:
        return sum(qtys)
    totals = doc.get("totals") or {}
    if totals.get("qty") is not None:
        return int(totals["qty"])
    return None


def _doc_total_cartons(doc: dict[str, Any]) -> int | None:
    items = _all_doc_items(doc)
    ctns = [int(x["cartons"]) for x in items if x.get("cartons") is not None]
    if ctns:
        return sum(ctns)
    containers = doc.get("containers") or []
    c_ctns = [int(c["cartons"]) for c in containers if c.get("cartons") is not None]
    if c_ctns:
        return sum(c_ctns)
    totals = doc.get("totals") or {}
    if totals.get("cartons") is not None:
        return int(totals["cartons"])
    return None


def _doc_total_gross_weight(doc: dict[str, Any]) -> Decimal | None:
    totals = doc.get("totals") or {}
    if totals.get("gross_weight_kg") is not None:
        return _to_decimal(totals["gross_weight_kg"])
    items = _all_doc_items(doc)
    vals = [_to_decimal(x.get("gross_weight_kg")) for x in items]
    valid = [v for v in vals if v is not None]
    if valid:
        return sum(valid, Decimal("0"))
    containers = doc.get("containers") or []
    cvals = [_to_decimal(c.get("gross_weight_kg")) for c in containers]
    cvalid = [v for v in cvals if v is not None]
    return sum(cvalid, Decimal("0")) if cvalid else None


def _doc_total_cbm(doc: dict[str, Any]) -> Decimal | None:
    totals = doc.get("totals") or {}
    if totals.get("measurement_cbm") is not None:
        return _to_decimal(totals["measurement_cbm"])
    items = _all_doc_items(doc)
    vals = [_to_decimal(x.get("measurement_cbm")) for x in items]
    valid = [v for v in vals if v is not None]
    if valid:
        return sum(valid, Decimal("0"))
    containers = doc.get("containers") or []
    cvals = [_to_decimal(c.get("measurement_cbm")) for c in containers]
    cvalid = [v for v in cvals if v is not None]
    return sum(cvalid, Decimal("0")) if cvalid else None


def _sku_qty_map(doc: dict[str, Any]) -> dict[str, int]:
    acc: dict[str, int] = defaultdict(int)
    for item in _all_doc_items(doc):
        sku = item.get("item_no")
        qty = item.get("qty")
        if sku and qty is not None:
            acc[str(sku).strip()] += int(qty)
    return dict(acc)


def validate_package(pkg: dict[str, Any]) -> dict[str, Any]:
    """对整包缝合后的 JSON 执行 R01–R13 校验，返回独立的 QA 报告对象（不修改源数据）。"""
    checks: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = list(pkg.get("warnings") or [])
    docs = pkg.get("documents") or []
    skipped = pkg.get("skipped_pages") or []
    total_pages = int((pkg.get("source") or {}).get("pages") or 0)

    # === 文档级校验：R01, R02, R03, R04, R08, R09, R10, R11, R12 ===
    for doc in docs:
        doc_id = doc.get("doc_id", "unknown")
        dt = doc.get("doc_type", "unknown")
        pages = doc.get("pages") or []
        items = _all_doc_items(doc)

        # 收集提取阶段告警
        for ew in doc.get("extraction_warnings") or []:
            warnings.append({"code": "EXTRACTION_NOTE", "doc_id": doc_id, "pages": pages, "message": str(ew)})

        # R01 / R08(行)：发票行金额乘积校验
        if dt in ("supplier_invoice", "ht_invoice") and items:
            rule_code = "R08" if dt == "ht_invoice" else "R01"
            line_fails = 0
            line_tol = 0
            unrounded_sum = Decimal("0")
            printed_sum = Decimal("0")
            all_have_nums = True

            for it in items:
                qty = _to_decimal(it.get("qty"))
                up = _to_decimal(it.get("unit_price"))
                amt = _to_decimal(it.get("amount"))
                if qty is None or up is None or amt is None:
                    all_have_nums = False
                    line_fails += 1
                    warnings.append(
                        {
                            "code": "MISSING_NUMERIC_FIELD",
                            "doc_id": doc_id,
                            "page": it.get("src_page"),
                            "row_id": it.get("row_id"),
                            "message": f"Missing qty/unit_price/amount on {it.get('row_id')}",
                        }
                    )
                    continue
                prod = qty * up
                unrounded_sum += prod
                printed_sum += amt
                dp = _decimal_places(it.get("amount"))
                tol = Decimal(10) ** (-dp) if dp > 0 else Decimal("1")
                diff = abs(prod - amt)
                if diff == 0:
                    continue
                if diff <= tol:
                    line_tol += 1
                else:
                    line_fails += 1
                    warnings.append(
                        {
                            "code": "LINE_AMOUNT_MISMATCH",
                            "doc_id": doc_id,
                            "page": it.get("src_page"),
                            "row_id": it.get("row_id"),
                            "message": f"{it.get('row_id')}: {qty} * {up} = {_fmt(prod)} vs printed {_fmt(amt)}",
                        }
                    )

            status = "fail" if line_fails > 0 else ("pass_with_tolerance" if line_tol > 0 else "pass")
            checks.append(
                {
                    "id": f"chk-{doc_id}-{rule_code.lower()}-lines",
                    "rule": rule_code,
                    "doc_id": doc_id,
                    "type": "line_qty_x_price_vs_amount",
                    "status": status,
                    "expected": f"{len(items)} rows",
                    "actual": f"{len(items) - line_fails}/{len(items)} ok ({line_tol} within rounding tol)",
                    "delta": "0" if line_fails == 0 else f"-{line_fails} rows",
                    "pages": pages,
                }
            )

            # R02 / R08(合计)：单据票面总额双重校验（票面行求和 + 未舍入乘积求和四舍五入）
            totals = doc.get("totals") or {}
            printed_total = _to_decimal(totals.get("amount"))
            if printed_total is not None and all_have_nums:
                dp_tot = _decimal_places(totals.get("amount"))
                unit_tol = Decimal(10) ** (-dp_tot) if dp_tot > 0 else Decimal("1")
                max_tol = unit_tol * Decimal(len(items))
                delta = printed_sum - printed_total
                unrounded_rounded = _quantize_half_up(unrounded_sum, dp_tot)

                if delta == 0:
                    tot_status = "pass"
                    msg = "Sum of printed line amounts equals printed total exactly."
                elif abs(delta) <= max_tol and unrounded_rounded == printed_total:
                    tot_status = "pass_with_tolerance"
                    msg = (
                        f"Line rounding delta {_fmt(delta)} within tolerance; "
                        f"unrounded sum {_fmt(unrounded_sum)} rounds exactly to printed total {_fmt(printed_total)}."
                    )
                elif abs(delta) <= max_tol:
                    tot_status = "pass_with_tolerance"
                    msg = f"Delta {_fmt(delta)} within tolerance <= {_fmt(max_tol)}."
                else:
                    tot_status = "fail"
                    msg = f"Total mismatch: printed_sum={_fmt(printed_sum)}, unrounded={_fmt(unrounded_sum)}, printed_total={_fmt(printed_total)}."

                checks.append(
                    {
                        "id": f"chk-{doc_id}-{'r08' if dt == 'ht_invoice' else 'r02'}-total",
                        "rule": "R08" if dt == "ht_invoice" else "R02",
                        "doc_id": doc_id,
                        "type": "sum_lines_vs_printed_total",
                        "status": tot_status,
                        "expected": _fmt(printed_total),
                        "actual": _fmt(printed_sum),
                        "delta": _fmt(delta),
                        "tolerance": _fmt(max_tol),
                        "pages": pages,
                        "message": msg,
                    }
                )
            else:
                checks.append(
                    {
                        "id": f"chk-{doc_id}-r02-total",
                        "rule": "R02",
                        "doc_id": doc_id,
                        "type": "sum_lines_vs_printed_total",
                        "status": "not_checked",
                        "expected": _fmt(printed_total),
                        "actual": None,
                        "delta": None,
                        "pages": pages,
                        "message": "Printed total missing or incomplete line numeric fields.",
                    }
                )

        # R03：页小计核对
        for ps in doc.get("page_subtotals") or []:
            pno = ps.get("page")
            page_items = [it for it in items if it.get("src_page") == pno]
            if not page_items:
                continue
            for field_name in ("cartons", "qty", "net_weight_kg", "gross_weight_kg", "amount"):
                exp = _to_decimal(ps.get(field_name))
                if exp is None:
                    continue
                vals = [_to_decimal(it.get(field_name)) for it in page_items]
                if any(v is None for v in vals):
                    continue
                act = sum(vals, Decimal("0"))
                diff = act - exp
                st = "pass" if diff == 0 else ("pass_with_tolerance" if abs(diff) <= Decimal("0.05") else "fail")
                checks.append(
                    {
                        "id": f"chk-{doc_id}-r03-p{pno}-{field_name}",
                        "rule": "R03",
                        "doc_id": doc_id,
                        "type": f"page_subtotal_{field_name}",
                        "status": st,
                        "expected": _fmt(exp),
                        "actual": _fmt(act),
                        "delta": _fmt(diff),
                        "pages": [pno],
                    }
                )

        # R04：装箱单单箱值 × 箱数 vs 总计值
        if dt == "packing_list" and items:
            r04_fails = 0
            r04_checked = 0
            for it in items:
                ctns = _to_decimal(it.get("cartons"))
                if ctns is None:
                    continue
                for per_f, tot_f, tol in (
                    ("per_carton_qty", "qty", Decimal("0")),
                    ("per_carton_net_weight_kg", "net_weight_kg", Decimal("0.05")),
                    ("per_carton_gross_weight_kg", "gross_weight_kg", Decimal("0.05")),
                ):
                    per_v = _to_decimal(it.get(per_f))
                    tot_v = _to_decimal(it.get(tot_f))
                    if per_v is None or tot_v is None:
                        continue
                    r04_checked += 1
                    diff = abs(ctns * per_v - tot_v)
                    if diff > tol:
                        r04_fails += 1
                        warnings.append(
                            {
                                "code": "PACKING_DUAL_CELL_MISMATCH",
                                "doc_id": doc_id,
                                "page": it.get("src_page"),
                                "row_id": it.get("row_id"),
                                "message": f"{it.get('row_id')} {tot_f}: {ctns} * {per_v} = {_fmt(ctns * per_v)} vs {_fmt(tot_v)}",
                            }
                        )
            if r04_checked > 0:
                checks.append(
                    {
                        "id": f"chk-{doc_id}-r04-packing",
                        "rule": "R04",
                        "doc_id": doc_id,
                        "type": "packing_per_carton_x_cartons_vs_total",
                        "status": "pass" if r04_fails == 0 else "fail",
                        "expected": f"{r04_checked} checks",
                        "actual": f"{r04_checked - r04_fails}/{r04_checked} ok",
                        "delta": str(-r04_fails),
                        "pages": pages,
                    }
                )

        # R09：行标识完整性
        missing_id_rows = [
            it for it in items if not it.get("row_id") or not it.get("row_seq") or not it.get("src_page") or not it.get("item_no")
        ]
        if items:
            checks.append(
                {
                    "id": f"chk-{doc_id}-r09-row-ids",
                    "rule": "R09",
                    "doc_id": doc_id,
                    "type": "row_identity_completeness",
                    "status": "pass" if not missing_id_rows else "fail",
                    "expected": str(len(items)),
                    "actual": str(len(items) - len(missing_id_rows)),
                    "delta": str(-len(missing_id_rows)),
                    "pages": pages,
                }
            )

        # R10：箱号 / HTS 格式提示（仅告警，不阻断）
        for c in doc.get("containers") or []:
            cno = c.get("container_no")
            if cno and not CONTAINER_RE.match(str(cno).strip()):
                warnings.append(
                    {
                        "code": "CONTAINER_FORMAT_UNUSUAL",
                        "doc_id": doc_id,
                        "pages": pages,
                        "message": f"Container number format unusual: {cno!r}",
                    }
                )
        for it in items:
            hts = it.get("hs_code")
            if hts and not HTS_RE.match(str(hts).strip()):
                warnings.append(
                    {
                        "code": "HTS_FORMAT_UNUSUAL",
                        "doc_id": doc_id,
                        "page": it.get("src_page"),
                        "message": f"HTS format unusual: {hts!r}",
                    }
                )

        # R11：日期 ISO 规范化提示
        if doc.get("date") and not ISO_DATE_RE.match(str(doc["date"])):
            warnings.append(
                {
                    "code": "DATE_NOT_ISO",
                    "doc_id": doc_id,
                    "pages": pages,
                    "message": f"Date not ISO YYYY-MM-DD: {doc['date']!r}",
                }
            )

        # R12：空容器模板防漏检（禁止 0 箱/0 件空容器混入 documents）
        empty_containers = [
            c
            for c in (doc.get("containers") or [])
            if not c.get("container_no")
            and not c.get("items")
            and (c.get("cartons") in (None, 0))
            and (c.get("qty") in (None, 0))
        ]
        if empty_containers:
            checks.append(
                {
                    "id": f"chk-{doc_id}-r12-blank-containers",
                    "rule": "R12",
                    "doc_id": doc_id,
                    "type": "no_empty_template_containers",
                    "status": "fail",
                    "expected": "0 empty containers",
                    "actual": f"{len(empty_containers)} empty containers leaked",
                    "delta": str(len(empty_containers)),
                    "pages": pages,
                }
            )

    # === 跨单据闭环校验：R05, R06, R07 ===
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in docs:
        by_type[d.get("doc_type", "unknown")].append(d)

    # R05：Supplier Invoice vs Packing List vs FPD 总件数/总箱数核对
    inv_qty = sum((_doc_total_qty(d) or 0) for d in by_type["supplier_invoice"]) if by_type["supplier_invoice"] else None
    pl_qty = sum((_doc_total_qty(d) or 0) for d in by_type["packing_list"]) if by_type["packing_list"] else None
    fpd_qty = sum((_doc_total_qty(d) or 0) for d in by_type["factory_pack_declaration"]) if by_type["factory_pack_declaration"] else None
    pl_ctns = sum((_doc_total_cartons(d) or 0) for d in by_type["packing_list"]) if by_type["packing_list"] else None
    fpd_ctns = sum((_doc_total_cartons(d) or 0) for d in by_type["factory_pack_declaration"]) if by_type["factory_pack_declaration"] else None

    qty_pairs = [(k, v) for k, v in (("supplier_invoice", inv_qty), ("packing_list", pl_qty), ("fpd", fpd_qty)) if v is not None]
    if len(qty_pairs) >= 2:
        vals = {v for _, v in qty_pairs}
        checks.append(
            {
                "id": "chk-pkg-r05-cross-qty",
                "rule": "R05",
                "doc_id": "package",
                "type": "cross_doc_total_qty",
                "status": "pass" if len(vals) == 1 else "warning",
                "expected": f"{qty_pairs[0][0]}={qty_pairs[0][1]}",
                "actual": ", ".join(f"{k}={v}" for k, v in qty_pairs),
                "delta": "0" if len(vals) == 1 else "mismatch",
                "pages": [],
            }
        )
    if pl_ctns is not None and fpd_ctns is not None:
        checks.append(
            {
                "id": "chk-pkg-r05-cross-cartons",
                "rule": "R05",
                "doc_id": "package",
                "type": "cross_doc_total_cartons",
                "status": "pass" if pl_ctns == fpd_ctns else "warning",
                "expected": str(pl_ctns),
                "actual": str(fpd_ctns),
                "delta": str(fpd_ctns - pl_ctns),
                "pages": [],
            }
        )

    # R06：Packing List / FPD vs Sea Waybill / B/L 毛重与体积核对
    transport_docs = by_type["sea_waybill"] + by_type["bill_of_lading"]
    if transport_docs:
        t_gw = sum((_doc_total_gross_weight(d) or Decimal("0")) for d in transport_docs)
        t_cbm = sum((_doc_total_cbm(d) or Decimal("0")) for d in transport_docs)
        ref_docs = by_type["packing_list"] or by_type["factory_pack_declaration"]
        if ref_docs and t_gw > 0:
            r_gw = sum((_doc_total_gross_weight(d) or Decimal("0")) for d in ref_docs)
            diff_gw = r_gw - t_gw
            checks.append(
                {
                    "id": "chk-pkg-r06-gross-weight",
                    "rule": "R06",
                    "doc_id": "package",
                    "type": "cross_doc_gross_weight_kg",
                    "status": "pass" if diff_gw == 0 else ("pass_with_tolerance" if abs(diff_gw) <= Decimal("0.1") else "warning"),
                    "expected": _fmt(t_gw),
                    "actual": _fmt(r_gw),
                    "delta": _fmt(diff_gw),
                    "pages": [],
                }
            )
        if ref_docs and t_cbm > 0:
            r_cbm = sum((_doc_total_cbm(d) or Decimal("0")) for d in ref_docs)
            diff_cbm = r_cbm - t_cbm
            checks.append(
                {
                    "id": "chk-pkg-r06-cbm",
                    "rule": "R06",
                    "doc_id": "package",
                    "type": "cross_doc_measurement_cbm",
                    "status": "pass" if diff_cbm == 0 else ("pass_with_tolerance" if abs(diff_cbm) <= Decimal("0.05") else "warning"),
                    "expected": _fmt(t_cbm),
                    "actual": _fmt(r_cbm),
                    "delta": _fmt(diff_cbm),
                    "pages": [],
                }
            )

    # R07：Supplier Invoice vs H&T Invoice 按 SKU 核对件数（不比对金额）
    if by_type["supplier_invoice"] and by_type["ht_invoice"]:
        sup_skus: dict[str, int] = defaultdict(int)
        for d in by_type["supplier_invoice"]:
            for k, v in _sku_qty_map(d).items():
                sup_skus[k] += v
        ht_skus: dict[str, int] = defaultdict(int)
        for d in by_type["ht_invoice"]:
            for k, v in _sku_qty_map(d).items():
                ht_skus[k] += v
        same = dict(sup_skus) == dict(ht_skus)
        checks.append(
            {
                "id": "chk-pkg-r07-ht-vs-supplier-qty",
                "rule": "R07",
                "doc_id": "package",
                "type": "ht_invoice_vs_supplier_invoice_sku_qty",
                "status": "pass" if same else "warning",
                "expected": f"total={sum(sup_skus.values())} ({len(sup_skus)} SKUs)",
                "actual": f"total={sum(ht_skus.values())} ({len(ht_skus)} SKUs)",
                "delta": str(sum(ht_skus.values()) - sum(sup_skus.values())),
                "pages": [],
                "message": "Per-SKU qty exact match across both invoice tiers (amounts intentionally not compared)." if same else "SKU quantity mismatch between supplier_invoice and ht_invoice.",
            }
        )

    # R13：页面 100% 覆盖完整性（无消失页）
    if total_pages > 0:
        expected_set = set(range(1, total_pages + 1))
        doc_pages = [p for d in docs for p in (d.get("pages") or [])]
        skip_pages = [int(s["page"]) for s in skipped if s.get("page") is not None]
        covered = set(doc_pages) | set(skip_pages)
        missing = sorted(expected_set - covered)
        checks.append(
            {
                "id": "chk-pkg-r13-page-coverage",
                "rule": "R13",
                "doc_id": "package",
                "type": "page_coverage_completeness",
                "status": "pass" if not missing else "fail",
                "expected": f"1..{total_pages}",
                "actual": f"{len(covered)}/{total_pages} covered (skipped={sorted(skip_pages)})",
                "delta": "0" if not missing else f"missing={missing}",
                "pages": missing,
            }
        )

    # 汇总整体 qa_status
    statuses = [c["status"] for c in checks]
    if "fail" in statuses:
        qa_status = "fail"
    elif "warning" in statuses:
        qa_status = "warning"
    elif "pass_with_tolerance" in statuses:
        qa_status = "pass_with_tolerance"
    else:
        qa_status = "pass"

    return {
        "source": pkg.get("source"),
        "qa_status": qa_status,
        "summary": {
            "total_checks": len(checks),
            "pass": statuses.count("pass"),
            "pass_with_tolerance": statuses.count("pass_with_tolerance"),
            "warning": statuses.count("warning"),
            "fail": statuses.count("fail"),
            "warnings_count": len(warnings),
        },
        "checks": checks,
        "warnings": warnings,
    }
