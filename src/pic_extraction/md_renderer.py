"""确定性 JSON + QA → 规范化 Markdown 渲染器（测试版全量保留银行账号与联系人信息）。"""

from __future__ import annotations

from typing import Any


def _esc(val: Any) -> str:
    if val is None:
        return "—"
    s = str(val).replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()
    return s if s else "—"


def _pages_str(pages: list[int] | None) -> str:
    if not pages:
        return "—"
    ps = sorted(set(pages))
    if len(ps) == 1:
        return f"p{ps[0]}"
    if ps == list(range(ps[0], ps[-1] + 1)):
        return f"p{ps[0]}–p{ps[-1]}"
    return ", ".join(f"p{p}" for p in ps)


def _render_party_lines(label: str, party: dict[str, Any] | None) -> list[str]:
    if not party:
        return []
    lines: list[str] = []
    name_en = party.get("name_en") or party.get("name")
    name_zh = party.get("name_zh")
    title = f"`{name_en}`" if name_en else ""
    if name_zh:
        title = f"{title}（`{name_zh}`）" if title else f"`{name_zh}`"
    if title:
        lines.append(f"- **{label}**: {title}")
    if party.get("address_en") or party.get("address"):
        lines.append(f"  - **Address (EN)**: {party.get('address_en') or party.get('address')}")
    if party.get("address_zh"):
        lines.append(f"  - **Address (ZH)**: {party['address_zh']}")
    if party.get("factory_name") or party.get("factory_address"):
        fn = f"{party['factory_name']} — " if party.get("factory_name") else ""
        lines.append(f"  - **Factory**: {fn}{party.get('factory_address') or ''}".rstrip())
    for c in party.get("contacts") or []:
        parts = []
        if c.get("role"):
            parts.append(f"[{c['role']}]")
        if c.get("name"):
            parts.append(f"Attn/Name `{c['name']}`")
        if c.get("tel"):
            parts.append(f"Tel `{c['tel']}`")
        if c.get("fax"):
            parts.append(f"Fax `{c['fax']}`")
        if c.get("email"):
            parts.append(f"Email `{c['email']}`")
        if c.get("website"):
            parts.append(f"Web `{c['website']}`")
        if parts:
            lines.append(f"  - **Contacts**: {' | '.join(parts)}")
    return lines


def _render_bank_info(bank: dict[str, Any] | None) -> list[str]:
    if not bank:
        return []
    parts = []
    for lbl, key in (
        ("Bank", "bank_name"),
        ("Address", "bank_address"),
        ("Company", "company_name"),
        ("A/C Name", "account_name"),
        ("A/C Type", "account_type"),
        ("A/C No.", "account_no"),
        ("SWIFT", "swift_code"),
    ):
        if bank.get(key):
            parts.append(f"{lbl}: `{bank[key]}`")
    if not parts and bank.get("raw_lines"):
        parts = [f"`{x}`" for x in bank["raw_lines"]]
    if not parts:
        return []
    return [
        "### 银行与汇款信息（测试版全量保留）",
        "- " + " | ".join(parts),
        "",
    ]


def _doc_summary_metric(doc: dict[str, Any]) -> str:
    dt = doc.get("doc_type")
    totals = doc.get("totals") or {}
    if dt in ("supplier_invoice", "ht_invoice"):
        cur = totals.get("currency") or doc.get("currency") or ""
        amt = totals.get("amount") or "—"
        n = len(doc.get("line_items") or [])
        return f"{n} 行 / {cur} {amt}".strip()
    if dt == "packing_list":
        parts = []
        if totals.get("cartons") is not None:
            parts.append(f"{totals['cartons']} CTNS")
        if totals.get("qty") is not None:
            parts.append(f"{totals['qty']} PCS")
        if totals.get("gross_weight_kg"):
            parts.append(f"G.W. {totals['gross_weight_kg']} kg")
        if totals.get("measurement_cbm"):
            parts.append(f"{totals['measurement_cbm']} CBM")
        return " / ".join(parts) or f"{len(doc.get('line_items') or [])} 项"
    if dt in ("sea_waybill", "bill_of_lading", "factory_pack_declaration"):
        c_cnt = len(doc.get("containers") or [])
        parts = [f"{c_cnt} 柜"] if c_cnt else []
        if totals.get("cartons") is not None:
            parts.append(f"{totals['cartons']} CTNS")
        if totals.get("qty") is not None:
            parts.append(f"{totals['qty']} PCS")
        if totals.get("gross_weight_kg"):
            parts.append(f"{totals['gross_weight_kg']} kg")
        if totals.get("measurement_cbm"):
            parts.append(f"{totals['measurement_cbm']} CBM")
        return " / ".join(parts) or "—"
    if dt == "metal_content_worksheet":
        wf = doc.get("worksheet_fields") or {}
        return f"Style `{wf.get('style_no') or doc.get('document_no') or '—'}` | Steel={wf.get('contains_steel')} | Al={wf.get('contains_aluminum')}"
    return "—"


def render_markdown(pkg: dict[str, Any], qa: dict[str, Any]) -> str:
    """将缝合后的整包 JSON 与 QA 报告确定性渲染为规范 Markdown。"""
    src = pkg.get("source") or {}
    docs = pkg.get("documents") or []
    skipped = pkg.get("skipped_pages") or []
    skipped_nums = [s["page"] for s in skipped]

    doc_qa_map: dict[str, list[str]] = {}
    for chk in qa.get("checks") or []:
        did = chk.get("doc_id")
        if did and did != "package":
            doc_qa_map.setdefault(did, []).append(chk["status"])

    def _doc_status(did: str) -> str:
        sts = doc_qa_map.get(did) or []
        if "fail" in sts:
            return "FAIL"
        if "warning" in sts:
            return "WARN"
        if "pass_with_tolerance" in sts:
            return "PASS (容差)"
        return "PASS"

    out: list[str] = [
        "---",
        f'source_file: "{src.get("file", "")}"',
        f'job_id: "{src.get("job_id", "")}"',
        f'sha256: "{src.get("sha256", "")}"',
        f'total_pages: {src.get("pages", 0)}',
        f"document_count: {len(docs)}",
        f"skipped_pages: {skipped_nums}",
        f'qa_status: "{qa.get("qa_status", "unknown")}"',
        f'parser_version: "{pkg.get("parser_version", "")}"',
        "---",
        "",
        f"# {src.get('stem') or src.get('file')} — 单据提取报告",
        "",
        "## 0. 单据包总览",
        "| Doc ID | 单据类型 | 单据号 | 页码 | 核心汇总 | QA 状态 |",
        "|---|---|---|---|---|---|",
    ]

    for d in docs:
        draft_tag = " *(DRAFT)*" if d.get("is_draft") else ""
        out.append(
            f"| `{d['doc_id']}` | `{d.get('doc_type')}`{draft_tag} | `{_esc(d.get('document_no'))}` "
            f"| {_pages_str(d.get('pages'))} | {_esc(_doc_summary_metric(d))} | {_doc_status(d['doc_id'])} |"
        )
    out.append("")

    if skipped:
        skip_desc = "；".join(
            f"`p{s['page']}`（`{s.get('reason')}` / `{s.get('detected_as') or 'unknown'}`）"
            for s in skipped
        )
        out.append(f"> **跳过空白/模板页**：{skip_desc}")
        out.append("")

    # === 逐份单据渲染 ===
    for d in docs:
        did = d["doc_id"]
        dt = d.get("doc_type")
        dno = d.get("document_no") or "—"
        draft_suffix = " [DRAFT]" if d.get("is_draft") else ""
        out.append("---")
        out.append("")
        out.append(f"## [{did}] {dt} — {dno}{draft_suffix} ({_pages_str(d.get('pages'))})")
        out.append("")

        # 元数据与交易方
        meta_bits = []
        if d.get("date") or d.get("date_raw"):
            meta_bits.append(f"**Date**: `{d.get('date') or '—'}`" + (f" (`{d['date_raw']}`)" if d.get("date_raw") else ""))
        if d.get("reference_no"):
            meta_bits.append(f"**Ref**: `{d['reference_no']}`")
        if d.get("currency"):
            meta_bits.append(f"**Currency**: `{d['currency']}`")
        terms = d.get("terms") or {}
        if terms.get("incoterm"):
            meta_bits.append(f"**Incoterm**: `{terms['incoterm']}`")
        if terms.get("payment"):
            meta_bits.append(f"**Payment**: `{terms['payment']}`")
        if terms.get("payment_option_selected"):
            meta_bits.append(f"**Payment Option (◉)**: `{terms['payment_option_selected']}`")
        if terms.get("freight_terms"):
            meta_bits.append(f"**Freight**: `{terms['freight_terms']}`")
        if terms.get("salesman"):
            meta_bits.append(f"**Salesman**: `{terms['salesman']}`")
        if meta_bits:
            out.append("- " + " | ".join(meta_bits))

        out.extend(_render_party_lines("Seller / Shipper", d.get("seller")))
        out.extend(_render_party_lines("Buyer / Consignee", d.get("buyer")))
        out.extend(_render_party_lines("Ship To", d.get("ship_to")))
        for idx_np, np in enumerate(d.get("notify_parties") or [], start=1):
            out.extend(_render_party_lines(f"Notify Party {idx_np}", np))
        out.extend(_render_party_lines("Manufacturer", d.get("manufacturer")))
        out.extend(_render_party_lines("Exporter", d.get("exporter")))

        # 运输信息
        ship = d.get("shipment") or {}
        ship_bits = []
        for lbl, key in (
            ("Carrier", "carrier"),
            ("Vessel", "vessel"),
            ("Voyage", "voyage"),
            ("B/L#", "bl_no"),
            ("Booking#", "booking_no"),
            ("GTN#", "gtn_order_no"),
            ("POL", "pol"),
            ("POD", "pod"),
            ("Delivery", "place_of_delivery"),
            ("ETD/Sailing", "sailing_or_etd_date"),
            ("On Board", "on_board_date"),
            ("Containers", "total_containers_raw"),
            ("COO", "country_of_origin"),
        ):
            if ship.get(key):
                ship_bits.append(f"{lbl}: `{ship[key]}`")
        if ship_bits:
            out.append("- **Shipment**: " + " | ".join(ship_bits))

        # 单选圆圈状态（FPD 等，统一语义输出，不输出 Python True/False/None）
        radios = d.get("radio_selections")
        if isinstance(radios, dict) and radios:
            def _fmt_radio(val: Any) -> str:
                if val is True:
                    return "◉ true"
                if val is False:
                    return "○ false"
                if val is None:
                    return "○ 未勾选 (null)"
                return str(val)

            rbits = [f"`{k}`: {_fmt_radio(v)}" for k, v in radios.items()]
            out.append("- **Radio Selections (◉/○)**: " + " | ".join(rbits))

        out.append("")

        # 明细呈现（按单据类型）
        if dt in ("supplier_invoice", "ht_invoice") and d.get("line_items"):
            items = d["line_items"]
            out.append(f"### 明细行（{len(items)} 行）")
            if dt == "ht_invoice":
                out.append("| Row | Page | P.O. No. | Qty | Ctn | Item No. | Description | Origin | Tariff Code | Unit Price | Amount |")
                out.append("|---:|---:|---|---:|---:|---|---|---|---|---:|---:|")
                for it in items:
                    out.append(
                        f"| {it['row_seq']} | {it.get('src_page') or '—'} | {_esc(it.get('po_no'))} "
                        f"| {_esc(it.get('qty'))} | {_esc(it.get('cartons'))} | `{_esc(it.get('item_no'))}` "
                        f"| {_esc(it.get('description'))} | {_esc(it.get('country_of_origin'))} "
                        f"| `{_esc(it.get('hs_code'))}` | {_esc(it.get('unit_price'))} | {_esc(it.get('amount'))} |"
                    )
            else:
                out.append("| Row | Page | PO# | Line | Item No. | Description | Qty | Unit | Unit Price | Dis% | Amount |")
                out.append("|---:|---:|---|---:|---|---|---:|---|---:|---|---:|")
                for it in items:
                    out.append(
                        f"| {it['row_seq']} | {it.get('src_page') or '—'} | {_esc(it.get('po_no'))} "
                        f"| {_esc(it.get('po_line'))} | `{_esc(it.get('item_no'))}` | {_esc(it.get('description'))} "
                        f"| {_esc(it.get('qty'))} | {_esc(it.get('qty_unit'))} | {_esc(it.get('unit_price'))} "
                        f"| {_esc(it.get('discount_pct'))} | {_esc(it.get('amount'))} |"
                    )
            out.append("")

        elif dt == "packing_list" and (d.get("line_items") or d.get("containers")):
            items = list(d.get("line_items") or [])
            if not items:
                for c in d.get("containers") or []:
                    for it in c.get("items") or []:
                        it_copy = dict(it)
                        it_copy.setdefault("container_no", c.get("container_no"))
                        it_copy.setdefault("seal_no", c.get("seal_no"))
                        items.append(it_copy)
            out.append(f"### 装箱明细（{len(items)} 项，已区分单箱值与总计值）")
            out.append("| Row | Page | Container / Seal | PO# / Line | Item No. | Ctn Range | Cartons | Qty/Ctn | Total Qty | N.W./Ctn | Total N.W. | G.W./Ctn | Total G.W. | CBM |")
            out.append("|---:|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
            for idx_it, it in enumerate(items, start=1):
                c_pair = f"{it.get('container_no') or '—'} / {it.get('seal_no') or '—'}"
                po_pair = f"{it.get('po_no') or '—'} / {it.get('po_line') if it.get('po_line') is not None else '—'}"
                out.append(
                    f"| {it.get('row_seq', idx_it)} | {it.get('src_page') or '—'} | {_esc(c_pair)} | {_esc(po_pair)} "
                    f"| `{_esc(it.get('item_no'))}` | {_esc(it.get('carton_range'))} | {_esc(it.get('cartons'))} "
                    f"| {_esc(it.get('per_carton_qty'))} | {_esc(it.get('qty'))} | {_esc(it.get('per_carton_net_weight_kg'))} "
                    f"| {_esc(it.get('net_weight_kg'))} | {_esc(it.get('per_carton_gross_weight_kg'))} "
                    f"| {_esc(it.get('gross_weight_kg'))} | {_esc(it.get('measurement_cbm'))} |"
                )
            out.append("")

        elif dt == "metal_content_worksheet" and d.get("worksheet_fields"):
            wf = d["worksheet_fields"]
            out.append("### 金属含量表字段")
            out.append("| 字段 | 值 |")
            out.append("|---|---|")
            for k, v in wf.items():
                if isinstance(v, dict):
                    v_str = ", ".join(f"{sk}={sv}" for sk, sv in v.items() if sv is not None) or "—"
                else:
                    v_str = _esc(v)
                out.append(f"| `{k}` | {v_str} |")
            out.append("")

        elif d.get("containers"):
            for idx_c, c in enumerate(d["containers"], start=1):
                out.append(
                    f"### Container {idx_c}: `{c.get('container_no') or '—'}` "
                    f"(Seal: `{c.get('seal_no') or '—'}` | Size: `{c.get('container_size') or '—'}`)"
                )
                cbits = []
                for lbl, key in (
                    ("Booking#", "booking_no"),
                    ("Return Date", "return_date"),
                    ("Cartons", "cartons"),
                    ("Qty", "qty"),
                    ("Gross Wt (kg)", "gross_weight_kg"),
                    ("CBM", "measurement_cbm"),
                ):
                    if c.get(key) is not None:
                        cbits.append(f"{lbl}: `{c[key]}`")
                if cbits:
                    out.append("- " + " | ".join(cbits))
                if c.get("items"):
                    out.append("| Seq | Page | PO# | Line | Item No. | Description | HTS | Cartons | Qty | G.W. (kg) | CBM |")
                    out.append("|---:|---:|---|---:|---|---|---|---:|---:|---:|---:|")
                    for it in c["items"]:
                        out.append(
                            f"| {it.get('row_seq') or '—'} | {it.get('src_page') or '—'} | {_esc(it.get('po_no'))} "
                            f"| {_esc(it.get('po_line'))} | `{_esc(it.get('item_no'))}` | {_esc(it.get('description'))} "
                            f"| `{_esc(it.get('hs_code'))}` | {_esc(it.get('cartons'))} | {_esc(it.get('qty'))} "
                            f"| {_esc(it.get('gross_weight_kg'))} | {_esc(it.get('measurement_cbm'))} |"
                        )
                out.append("")

        # 合计
        totals = d.get("totals") or {}
        tot_bits = []
        for lbl, key in (
            ("Amount", "amount"),
            ("Currency", "currency"),
            ("Cartons", "cartons"),
            ("Qty", "qty"),
            ("Net Wt (kg)", "net_weight_kg"),
            ("Gross Wt (kg)", "gross_weight_kg"),
            ("CBM", "measurement_cbm"),
            ("Basis", "basis"),
        ):
            if totals.get(key) is not None:
                tot_bits.append(f"**{lbl}**: `{totals[key]}`")
        if tot_bits:
            out.append("- **Totals**: " + " | ".join(tot_bits))
        if totals.get("amount_in_words"):
            out.append(f"- **Amount in Words**: `{totals['amount_in_words']}`")
        if tot_bits or totals.get("amount_in_words"):
            out.append("")

        # 备注
        if d.get("notes"):
            out.append("### 业务备注 (Notes)")
            for n in d["notes"]:
                if isinstance(n, dict):
                    out.append(f"- **{n.get('label') or 'Note'}** (p{n.get('src_page') or '?'}): {n.get('value')}")
                else:
                    out.append(f"- {n}")
            out.append("")

        # 银行信息（测试版全量保留）
        out.extend(_render_bank_info(d.get("bank_info")))

    # === QA 校验摘要 ===
    out.append("---")
    out.append("")
    out.append("## QA & Validation Summary")
    s = qa.get("summary") or {}
    out.append(
        f"- **Overall Status**: `{qa.get('qa_status')}` "
        f"(pass={s.get('pass', 0)}, pass_with_tolerance={s.get('pass_with_tolerance', 0)}, "
        f"warning={s.get('warning', 0)}, fail={s.get('fail', 0)}, notes/warnings={s.get('warnings_count', 0)})"
    )
    out.append("")
    out.append("| Check ID | Rule | Doc | Status | Expected | Actual | Delta | Note |")
    out.append("|---|---|---|---|---|---|---|---|")
    for c in qa.get("checks") or []:
        out.append(
            f"| `{c['id']}` | `{c.get('rule')}` | `{c.get('doc_id')}` | `{c['status']}` "
            f"| {_esc(c.get('expected'))} | {_esc(c.get('actual'))} | {_esc(c.get('delta'))} | {_esc(c.get('message'))} |"
        )
    out.append("")

    if qa.get("warnings"):
        out.append("### Warnings & Notes")
        for w in qa["warnings"]:
            out.append(f"- `[{w.get('code')}]` ({w.get('doc_id') or w.get('chunk_id') or 'pkg'}): {w.get('message')}")
        out.append("")

    return "\n".join(out).rstrip() + "\n"
