"""切片 JSON 缝合器：跨切片单据合并、跨页断块缝合、无主续页配对、规范化 ID 与空值语义。"""

from __future__ import annotations

import copy
import json
import re
from typing import Any

from . import __version__

CID_RE = re.compile(r"\(cid:\d+\)")
CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$", re.DOTALL | re.IGNORECASE)
NULL_SENTINELS = {"", "n/a", "na", "none", "null", "-"}


def _clean_value(val: Any, preserve_dash: bool = False) -> Any:
    if isinstance(val, str):
        s = CID_RE.sub(" ", val)
        s = re.sub(r"[ \t]+", " ", s).strip()
        low = s.lower()
        if not preserve_dash and low in NULL_SENTINELS:
            return None
        if preserve_dash and low in (NULL_SENTINELS - {"-"}):
            return None
        return s
    if isinstance(val, list):
        return [_clean_value(x, preserve_dash=preserve_dash) for x in val]
    if isinstance(val, dict):
        out: dict[str, Any] = {}
        for k, v in val.items():
            out[k] = _clean_value(v, preserve_dash=(k == "discount_pct"))
        return out
    return val


def _map_page(page_val: Any, source_pages: list[int]) -> int | None:
    if page_val is None or isinstance(page_val, bool):
        return None
    if isinstance(page_val, str):
        s = page_val.strip()
        if s.isdigit():
            page_val = int(s)
        else:
            return None
    if not isinstance(page_val, int):
        return None
    if page_val in source_pages:
        return page_val
    # 仅当不会与绝对页码冲突时（如切片 [4,5,6] 收到 1,2,3），将 1-based 相对页码映射到源页码
    if 1 <= page_val <= len(source_pages) and 1 not in source_pages:
        return source_pages[page_val - 1]
    # 越界页码（如 99）不再原样返回，避免制造不存在页码
    return None


def _merge_non_null_dict(dst: dict[str, Any] | None, src: dict[str, Any] | None) -> dict[str, Any] | None:
    if dst is None:
        return copy.deepcopy(src)
    if src is None:
        return dst
    for k, v in src.items():
        if v is None:
            continue
        if isinstance(v, list):
            if not dst.get(k):
                dst[k] = copy.deepcopy(v)
            elif k == "contacts":
                existing = {tuple(sorted((ck, str(cv)) for ck, cv in c.items())) for c in dst[k] if isinstance(c, dict)}
                for c in v:
                    sig = tuple(sorted((ck, str(cv)) for ck, cv in c.items())) if isinstance(c, dict) else (str(c),)
                    if sig not in existing:
                        dst[k].append(copy.deepcopy(c))
                        existing.add(sig)
        elif isinstance(v, dict):
            dst[k] = _merge_non_null_dict(dst.get(k), v)
        elif dst.get(k) is None:
            dst[k] = copy.deepcopy(v)
    return dst


def _merge_containers(dst_list: list[dict[str, Any]], src_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for c in src_list:
        # 情况 1：跨页腰斩——新切片首条集装箱没有 container_no，但有封号/唛头，缝合进上一箱
        if (
            dst_list
            and not c.get("container_no")
            and (c.get("seal_no") or c.get("marks_raw") or c.get("items"))
            and not dst_list[-1].get("seal_no")
        ):
            prev = dst_list[-1]
            for fld in ("seal_no", "container_size", "booking_no", "return_date", "cartons", "qty", "net_weight_kg", "gross_weight_kg", "measurement_cbm"):
                if prev.get(fld) is None and c.get(fld) is not None:
                    prev[fld] = c[fld]
            if c.get("items"):
                prev.setdefault("items", []).extend(c["items"])
            if c.get("marks_raw"):
                prev.setdefault("marks_raw", []).extend(c["marks_raw"])
            continue

        # 情况 2：同箱号续页
        if dst_list and c.get("container_no") and dst_list[-1].get("container_no") == c.get("container_no"):
            prev = dst_list[-1]
            if c.get("items"):
                prev.setdefault("items", []).extend(c["items"])
            if c.get("marks_raw"):
                prev.setdefault("marks_raw", []).extend(c["marks_raw"])
            for fld in ("seal_no", "container_size", "booking_no", "return_date"):
                if prev.get(fld) is None and c.get(fld) is not None:
                    prev[fld] = c[fld]
            continue

        dst_list.append(copy.deepcopy(c))
    return dst_list


def _can_merge_docs(prev: dict[str, Any], cur: dict[str, Any]) -> bool:
    if prev.get("doc_type") != cur.get("doc_type"):
        return False
    dt = prev.get("doc_type")
    # 两层发票严禁合并
    prev_no = prev.get("document_no")
    cur_no = cur.get("document_no")
    if prev_no and cur_no and prev_no == cur_no:
        return True
    # 金属含量表第 2 页无 Style Number（document_no 为空）且紧邻第 1 页
    if dt == "metal_content_worksheet" and not cur_no and len(prev.get("pages") or []) == 1:
        wf = cur.get("worksheet_fields") or {}
        if not wf.get("style_no"):
            return True
    # 运输单续页未重印单号但页码连续
    if dt in ("sea_waybill", "bill_of_lading") and not cur_no:
        prev_pages = prev.get("pages") or []
        cur_pages = cur.get("pages") or []
        if prev_pages and cur_pages and cur_pages[0] == prev_pages[-1] + 1:
            return True
    # 发票/装箱单/FPD 跨切片无单号续页（页码紧邻且前页尚未闭合总额）
    if dt in ("supplier_invoice", "ht_invoice", "packing_list", "factory_pack_declaration") and not cur_no:
        prev_pages = prev.get("pages") or []
        cur_pages = cur.get("pages") or []
        if prev_pages and cur_pages and cur_pages[0] == prev_pages[-1] + 1:
            prev_tot = prev.get("totals") or {}
            if dt in ("packing_list", "factory_pack_declaration") or not prev_tot.get("amount"):
                return True
    return False


def _merge_two_docs(prev: dict[str, Any], cur: dict[str, Any]) -> dict[str, Any]:
    prev["pages"] = sorted(set((prev.get("pages") or []) + (cur.get("pages") or [])))
    for scalar in ("document_no", "reference_no", "date", "date_raw", "currency", "title_raw"):
        if prev.get(scalar) is None and cur.get(scalar) is not None:
            prev[scalar] = cur[scalar]
    prev["is_draft"] = bool(prev.get("is_draft") or cur.get("is_draft"))

    for obj_key in (
        "seller",
        "buyer",
        "ship_to",
        "manufacturer",
        "exporter",
        "shipment",
        "terms",
        "bank_info",
        "radio_selections",
        "worksheet_fields",
        "totals",
    ):
        prev[obj_key] = _merge_non_null_dict(prev.get(obj_key), cur.get(obj_key))

    for list_key in ("notify_parties", "line_items", "page_subtotals"):
        prev.setdefault(list_key, []).extend(cur.get(list_key) or [])

    # notes 与 extraction_warnings 合并时去重
    existing_notes = {
        (n.get("label"), n.get("value")) if isinstance(n, dict) else (None, str(n))
        for n in (prev.get("notes") or [])
    }
    for n in cur.get("notes") or []:
        sig = (n.get("label"), n.get("value")) if isinstance(n, dict) else (None, str(n))
        if sig not in existing_notes:
            prev.setdefault("notes", []).append(n)
            existing_notes.add(sig)

    existing_warns = {str(w) for w in (prev.get("extraction_warnings") or [])}
    for w in cur.get("extraction_warnings") or []:
        if str(w) not in existing_warns:
            prev.setdefault("extraction_warnings", []).append(w)
            existing_warns.add(str(w))

    if cur.get("containers"):
        prev["containers"] = _merge_containers(prev.get("containers") or [], cur["containers"])

    return prev


def _unwrap_ai_builder_items(val: Any) -> Any:
    """解包 Power Automate AI Builder 自动包裹的 {"item": x} 对象或 [{"item": x}] 数组结构。"""
    if isinstance(val, list):
        out = []
        for x in val:
            if isinstance(x, dict) and set(x.keys()) == {"item"}:
                out.append(_unwrap_ai_builder_items(x["item"]))
            else:
                out.append(_unwrap_ai_builder_items(x))
        return out
    if isinstance(val, dict):
        if set(val.keys()) == {"item"}:
            return _unwrap_ai_builder_items(val["item"])
        return {k: _unwrap_ai_builder_items(v) for k, v in val.items()}
    return val


def _normalize_party(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    p = dict(raw)
    if not p.get("name_en"):
        p["name_en"] = p.get("name") or p.get("business_name")
    if not p.get("name_zh"):
        p["name_zh"] = p.get("chinese_name") or p.get("name_chinese")
    if not p.get("address_en"):
        addr = p.get("address")
        if addr and p.get("postal_code") and str(p["postal_code"]) not in str(addr):
            addr = f"{addr} {p['postal_code']}"
        if addr and p.get("country") and str(p["country"]).lower() not in str(addr).lower():
            addr = f"{addr}, {p['country']}"
        p["address_en"] = addr
    if not p.get("address_zh"):
        p["address_zh"] = p.get("chinese_address")
    # 将平铺联系方式归并进 contacts 列表，确保渲染与校验不丢任何联系人
    contacts = list(p.get("contacts") or []) if isinstance(p.get("contacts"), list) else []
    flat_contact: dict[str, Any] = {}
    for src_k, dst_k in (
        ("attn", "name"),
        ("attention", "name"),
        ("contact_person", "name"),
        ("contact_name", "name"),
        ("tel", "tel"),
        ("telephone", "tel"),
        ("phone", "tel"),
        ("fax", "fax"),
        ("email", "email"),
        ("website", "website"),
    ):
        if p.get(src_k) and not flat_contact.get(dst_k):
            flat_contact[dst_k] = p[src_k]
    if flat_contact:
        existing_sigs = {tuple(sorted((k, str(v)) for k, v in c.items() if v is not None)) for c in contacts if isinstance(c, dict)}
        sig = tuple(sorted((k, str(v)) for k, v in flat_contact.items() if v is not None))
        if sig not in existing_sigs:
            contacts.append(flat_contact)
    if contacts:
        p["contacts"] = contacts
    return p


def _normalize_line_item(raw: dict[str, Any], source_pages: list[int]) -> dict[str, Any]:
    it = dict(raw)
    it["src_page"] = _map_page(it.get("src_page"), source_pages)
    aliases = (
        ("net_weight", "net_weight_kg"),
        ("gross_weight", "gross_weight_kg"),
        ("weight_kg", "gross_weight_kg"),
        ("kgs", "gross_weight_kg"),
        ("per_carton_net_weight", "per_carton_net_weight_kg"),
        ("per_carton_gross_weight", "per_carton_gross_weight_kg"),
        ("volume", "measurement_cbm"),
        ("volume_cbm", "measurement_cbm"),
        ("cbm", "measurement_cbm"),
        ("carton_no_range", "carton_range"),
        ("per_carton_dimensions", "dimensions_raw"),
        ("measurement", "dimensions_raw"),
        ("discount_percent", "discount_pct"),
    )
    for src_k, dst_k in aliases:
        if it.get(dst_k) is None and it.get(src_k) is not None:
            it[dst_k] = it[src_k]
    return it


def _normalize_container(raw: dict[str, Any], source_pages: list[int]) -> dict[str, Any]:
    c = dict(raw)
    if c.get("container_size") is None and c.get("container_type") is not None:
        c["container_size"] = c["container_type"]
    if c.get("return_date") is None and c.get("container_return_date") is not None:
        c["return_date"] = c["container_return_date"]
    if c.get("measurement_cbm") is None:
        c["measurement_cbm"] = c.get("volume") or c.get("volume_cbm") or c.get("cbm")
    # 兼容容器内嵌 totals 字典
    ct = c.get("totals") if isinstance(c.get("totals"), dict) else {}
    for src_k, dst_k in (
        ("cartons", "cartons"),
        ("qty", "qty"),
        ("net_weight", "net_weight_kg"),
        ("net_weight_kg", "net_weight_kg"),
        ("gross_weight", "gross_weight_kg"),
        ("gross_weight_kg", "gross_weight_kg"),
        ("weight_kg", "gross_weight_kg"),
        ("kgs", "gross_weight_kg"),
        ("cbm", "measurement_cbm"),
        ("volume_cbm", "measurement_cbm"),
        ("measurement_cbm", "measurement_cbm"),
    ):
        if c.get(dst_k) is None and ct.get(src_k) is not None:
            c[dst_k] = ct[src_k]
    # 兼容容器内嵌 line_items -> items
    raw_items = c.get("items") or c.get("line_items") or []
    c["items"] = [_normalize_line_item(x, source_pages) for x in raw_items if isinstance(x, dict)]
    return c


def _normalize_chunk_doc(doc: dict[str, Any], source_pages: list[int], chunk_meta: dict[str, Any]) -> dict[str, Any]:
    d = _clean_value(_unwrap_ai_builder_items(copy.deepcopy(doc)))
    explicit_pages = d.get("pages") or d.get("src_pages") or d.get("source_pages")
    if isinstance(explicit_pages, int):
        explicit_pages = [explicit_pages]
    mapped_pages = (
        sorted({p for p in (_map_page(x, source_pages) for x in explicit_pages) if p is not None})
        if isinstance(explicit_pages, list)
        else []
    )
    d["_pages_explicit"] = bool(mapped_pages)
    d["pages"] = mapped_pages

    # 顶层基础字段别名归一化
    if d.get("title_raw") is None and d.get("title") is not None:
        d["title_raw"] = d["title"]
    if d.get("date") is None:
        d["date"] = d.get("invoice_date") or d.get("document_date")
    if d.get("document_no") is None:
        d["document_no"] = d.get("invoice_no") or d.get("gtn_order_no")

    # 交易方对象别名归一化
    if d.get("seller") is None and isinstance(d.get("issuer"), dict):
        d["seller"] = d["issuer"]
    if d.get("buyer") is None and isinstance(d.get("consignee"), dict):
        d["buyer"] = d["consignee"]
    for pkey in ("seller", "buyer", "ship_to", "manufacturer", "exporter"):
        if isinstance(d.get(pkey), dict):
            d[pkey] = _normalize_party(d[pkey])
    if isinstance(d.get("notify_parties"), list):
        d["notify_parties"] = [_normalize_party(x) or x for x in d["notify_parties"]]

    # 船务与条款对象归一化（兼容 shipment_details 及平铺字段）
    ship = dict(d.get("shipment") or d.get("shipment_details") or {})
    ship_aliases = (
        ("vessel_name_flight_no", "vessel"),
        ("vessel_name", "vessel"),
        ("vessel", "vessel"),
        ("voyage", "voyage"),
        ("sailing_date", "sailing_or_etd_date"),
        ("etd", "sailing_or_etd_date"),
        ("on_board_date", "on_board_date"),
        ("port_of_loading", "pol"),
        ("port_of_discharge", "pod"),
        ("place_of_delivery", "place_of_delivery"),
        ("port_of_delivery", "place_of_delivery"),
        ("gtn_order_no", "gtn_order_no"),
        ("booking_no", "booking_no"),
        ("carrier_booking_no", "booking_no"),
        ("carrier", "carrier"),
        ("country_of_origin", "country_of_origin"),
        ("total_containers_printed", "total_containers_raw"),
        ("total_container_count_printed", "total_containers_raw"),
        ("container_summary", "total_containers_raw"),
        ("container_total_text", "total_containers_raw"),
    )
    for src_k, dst_k in ship_aliases:
        if ship.get(dst_k) is None:
            if ship.get(src_k) is not None:
                ship[dst_k] = ship[src_k]
            elif d.get(src_k) is not None:
                ship[dst_k] = d[src_k]
    if ship:
        d["shipment"] = ship
        if d.get("document_no") is None and ship.get("gtn_order_no") is not None:
            d["document_no"] = ship["gtn_order_no"]

    terms = dict(d.get("terms") or {})
    pt = d.get("payment_terms") or ship.get("payment_terms")
    if terms.get("payment") is None and pt is not None:
        terms["payment"] = pt.get("description") if isinstance(pt, dict) else pt
    for src_k, dst_k in (("incoterm", "incoterm"), ("freight_terms", "freight_terms"), ("salesman", "salesman")):
        if terms.get(dst_k) is None:
            val = d.get(src_k) or ship.get(src_k)
            if val is not None:
                terms[dst_k] = val
    if terms:
        d["terms"] = terms

    # 单选圆圈字段归一化（FPD 等）
    rs = dict(d.get("radio_selections") or {})
    for src_k, dst_k in (
        ("master_bill_of_lading", "master_bl_selected"),
        ("is_master_bill_of_lading", "master_bl_selected"),
        ("master_bill_of_lading_selected", "master_bl_selected"),
        ("house_bill_of_lading", "house_bl_selected"),
        ("is_house_bill_of_lading", "house_bl_selected"),
        ("house_bill_of_lading_selected", "house_bl_selected"),
        ("shipper_is_seller", "shipper_is_seller"),
        ("shipper_is_manufacturer", "shipper_is_manufacturer"),
        ("stuffing_at_manufacturer", "stuffing_same_as_manufacturer"),
        ("stuffing_location_same_as_manufacturer", "stuffing_same_as_manufacturer"),
    ):
        if dst_k not in rs:
            if src_k in ship:
                rs[dst_k] = ship[src_k]
            elif src_k in d:
                rs[dst_k] = d[src_k]
    if rs:
        d["radio_selections"] = rs

    # 明细行与集装箱归一化
    d["line_items"] = [_normalize_line_item(x, source_pages) for x in (d.get("line_items") or []) if isinstance(x, dict)]
    d["containers"] = [_normalize_container(c, source_pages) for c in (d.get("containers") or []) if isinstance(c, dict)]

    # 防止模型同时把相同明细输出在 line_items 和 containers[].items 两处导致 validator/md_renderer 双倍计数
    c_item_total = sum(len(c.get("items") or []) for c in d["containers"])
    if d["line_items"] and c_item_total > 0:
        if d.get("doc_type") == "packing_list":
            # 装箱单保留顶层 line_items（补齐箱号/封号），清空容器内重复副本
            c_seal_map = {c.get("container_no"): c.get("seal_no") for c in d["containers"] if c.get("container_no")}
            for it in d["line_items"]:
                if it.get("container_no") and not it.get("seal_no") and c_seal_map.get(it["container_no"]):
                    it["seal_no"] = c_seal_map[it["container_no"]]
            for c in d["containers"]:
                c["items"] = []
        else:
            # FPD / 海运单等保留 containers[].items，清除顶层重复的 line_items
            d["line_items"] = []

    # 页小计别名归一化（page_totals -> page_subtotals）
    raw_subtotals = d.get("page_subtotals") or d.get("page_totals") or []
    norm_subtotals = []
    for st in raw_subtotals:
        if not isinstance(st, dict):
            continue
        nst = dict(st)
        nst["page"] = _map_page(nst.get("page") or nst.get("src_page"), source_pages)
        if nst.get("net_weight_kg") is None and nst.get("net_weight") is not None:
            nst["net_weight_kg"] = nst["net_weight"]
        if nst.get("gross_weight_kg") is None and nst.get("gross_weight") is not None:
            nst["gross_weight_kg"] = nst["gross_weight"]
        norm_subtotals.append(nst)
    if norm_subtotals:
        d["page_subtotals"] = norm_subtotals

    # totals 别名归一化
    if isinstance(d.get("totals"), dict):
        tot = dict(d["totals"])
        for src_k, dst_k in (
            ("net_amount", "amount"),
            ("total_amount", "amount"),
            ("net_weight", "net_weight_kg"),
            ("gross_weight", "gross_weight_kg"),
            ("gross_weight_calculated", "gross_weight_kg"),
            ("weight_kg", "gross_weight_kg"),
            ("cbm", "measurement_cbm"),
            ("cbm_calculated", "measurement_cbm"),
            ("volume", "measurement_cbm"),
            ("volume_cbm", "measurement_cbm"),
            ("cartons_calculated", "cartons"),
            ("qty_calculated", "qty"),
        ):
            if tot.get(dst_k) is None and tot.get(src_k) is not None:
                tot[dst_k] = tot[src_k]
        d["totals"] = tot

    for n in d.get("notes") or []:
        if isinstance(n, dict):
            n["src_page"] = _map_page(n.get("src_page"), source_pages)

    # 若文档未显式提供 pages，尝试从明细/容器/页小计的真实页码推断；单页切片安全回退；多页切片不盲目回填整片以免 R13 假通过
    if not d["pages"]:
        inferred: set[int] = set()
        for it in d["line_items"]:
            if isinstance(it.get("src_page"), int):
                inferred.add(it["src_page"])
        for c in d["containers"]:
            cp = _map_page(c.get("src_page"), source_pages)
            if isinstance(cp, int):
                inferred.add(cp)
            for it in c.get("items") or []:
                if isinstance(it.get("src_page"), int):
                    inferred.add(it["src_page"])
        for st in d.get("page_subtotals") or []:
            if isinstance(st.get("page"), int):
                inferred.add(st["page"])
        if inferred:
            d["pages"] = sorted(inferred)
        elif len(source_pages) == 1:
            d["pages"] = list(source_pages)
        else:
            d.setdefault("extraction_warnings", []).append(
                f"MISSING_PAGES: model omitted pages/src_pages on multi-page chunk {chunk_meta.get('chunk_id')} ({source_pages}); not auto-filled to preserve R13 integrity."
            )
    d.pop("_pages_explicit", None)

    d.setdefault("extraction", {
        "method": "ai_builder_prompt",
        "model_tier": chunk_meta.get("recommended_model", "standard"),
        "chunk_ids": [chunk_meta.get("chunk_id")],
    })
    return d


def _normalize_chunk_payload(raw_out: Any, cid: str, src_pages: list[int]) -> tuple[dict[str, Any] | None, str | None]:
    """校验并归一化单切片原始返回，兼容 JSON 字符串、markdown code fence、数组根及 {"item": ...} 包裹。"""
    val = raw_out
    if isinstance(val, str):
        s = val.strip()
        m = CODE_FENCE_RE.match(s)
        if m:
            s = m.group(1).strip()
        try:
            val = json.loads(s)
        except json.JSONDecodeError as exc:
            return None, f"Chunk {cid} payload is invalid JSON string: {exc}"

    val = _unwrap_ai_builder_items(val)

    if isinstance(val, list):
        if all(isinstance(x, dict) for x in val):
            val = {"documents": val, "skipped_pages": [], "chunk_warnings": []}
        else:
            return None, f"Chunk {cid} payload is a non-document list."

    if not isinstance(val, dict):
        return None, f"Chunk {cid} payload must be a JSON object, got {type(val).__name__}."

    docs = val.get("documents")
    if docs is None:
        docs_list: list[dict[str, Any]] = []
    elif isinstance(docs, dict):
        docs_list = [docs]
    elif isinstance(docs, list):
        docs_list = [x for x in docs if isinstance(x, dict)]
    else:
        return None, f"Chunk {cid} 'documents' has invalid type {type(docs).__name__}."

    skips = val.get("skipped_pages")
    skips_list = [x for x in skips if isinstance(x, dict)] if isinstance(skips, list) else []

    warns = val.get("chunk_warnings") or val.get("extraction_warnings")
    warns_list = list(warns) if isinstance(warns, list) else ([warns] if warns else [])

    return {
        "documents": docs_list,
        "skipped_pages": skips_list,
        "chunk_warnings": warns_list,
    }, None


def stitch_package(manifest: dict[str, Any], chunk_outputs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """将 manifest 与全部切片 AI Builder JSON 缝合为整包唯一事实源 JSON。"""
    merged_docs: list[dict[str, Any]] = []
    skipped_map: dict[int, dict[str, Any]] = {}
    package_warnings: list[dict[str, Any]] = []

    for sp in manifest.get("skipped_pages") or []:
        skipped_map[int(sp["page"])] = dict(sp)

    for chunk_meta in manifest.get("chunks") or []:
        cid = chunk_meta["chunk_id"]
        src_pages = list(chunk_meta["source_pages"])
        raw_out = chunk_outputs.get(cid)
        if raw_out is None:
            package_warnings.append(
                {
                    "code": "MISSING_CHUNK_OUTPUT",
                    "chunk_id": cid,
                    "pages": src_pages,
                    "message": f"Chunk {cid} output JSON is missing.",
                }
            )
            continue

        out, payload_err = _normalize_chunk_payload(raw_out, cid, src_pages)
        if payload_err or out is None:
            package_warnings.append(
                {
                    "code": "INVALID_CHUNK_OUTPUT",
                    "chunk_id": cid,
                    "pages": src_pages,
                    "message": payload_err or f"Chunk {cid} payload is invalid.",
                }
            )
            continue

        for sp in out.get("skipped_pages") or []:
            pno = _map_page(sp.get("page"), src_pages)
            if pno is not None and pno not in skipped_map:
                skipped_map[pno] = {
                    "page": pno,
                    "reason": sp.get("reason") or "blank_template",
                    "detected_as": sp.get("detected_as") or chunk_meta.get("page_hint"),
                }

        for w in out.get("chunk_warnings") or []:
            package_warnings.append(
                {
                    "code": "CHUNK_WARNING",
                    "chunk_id": cid,
                    "pages": src_pages,
                    "message": str(w),
                }
            )

        for raw_doc in out.get("documents") or []:
            doc = _normalize_chunk_doc(raw_doc, src_pages, chunk_meta)
            if merged_docs and _can_merge_docs(merged_docs[-1], doc):
                prev = merged_docs[-1]
                _merge_two_docs(prev, doc)
                cids = prev.setdefault("extraction", {}).setdefault("chunk_ids", [])
                if cid not in cids:
                    cids.append(cid)
            else:
                merged_docs.append(doc)

    # 按起始页排序，分配稳定 doc_id 与连续 row_seq / row_id（绝不按业务键去重）
    merged_docs.sort(key=lambda d: (min(d.get("pages") or [9999]), d.get("doc_type") or ""))
    for idx, doc in enumerate(merged_docs, start=1):
        doc_id = f"d{idx:02d}"
        doc["doc_id"] = doc_id

        seq = 0
        for item in doc.get("line_items") or []:
            seq += 1
            item["row_seq"] = seq
            item["row_id"] = f"{doc_id}-r{seq:03d}"

        c_seq = 0
        for c in doc.get("containers") or []:
            for item in c.get("items") or []:
                c_seq += 1
                item["row_seq"] = c_seq
                item["row_id"] = f"{doc_id}-c{c_seq:03d}"

    return {
        "schema_version": "2.0",
        "parser_version": f"pic-v{__version__}",
        "source": {
            "job_id": manifest.get("job_id"),
            "file": manifest.get("source_file"),
            "stem": manifest.get("stem"),
            "sha256": manifest.get("sha256"),
            "pages": manifest.get("total_pages"),
        },
        "documents": merged_docs,
        "skipped_pages": [skipped_map[k] for k in sorted(skipped_map)],
        "warnings": package_warnings,
    }
