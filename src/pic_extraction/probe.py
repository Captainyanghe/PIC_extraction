"""PDF底层构造探测器：识别5类页面构造、过滤条码字体、检测空模板与轮廓矢量页。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber

BARCODE_FONT_RE = re.compile(r"(barcode|pdf417|code39|code128|idautomation)", re.IGNORECASE)
CID_ARTIFACT_RE = re.compile(r"\(cid:\d+\)")
CONTAINER_NO_RE = re.compile(r"\b[A-Z]{4}\d{7}\b")
PAGE_OF_RE = re.compile(r"page\s*(?:no\.?\s*:?\s*)?(\d+)\s*of\s*(\d+)", re.IGNORECASE)
WORKSHEET_LABEL_RE = re.compile(r"Aluminum\s+or\s+Steel\s+Content\s+Worksheet", re.IGNORECASE)
FPD_LABEL_RE = re.compile(r"Factory\s+Pack\s+Declaration|Importer\s+Security\s+Filing", re.IGNORECASE)


@dataclass
class PageProbe:
    page_no: int
    width_pt: float
    height_pt: float
    rotation: int
    construction: str  # native_vector | native_with_controls | vector_outlined_form | mrc_layered_scan | strip_scan_with_overlay | single_image_scan | blank_template
    requires_vision: bool
    doc_hint: str  # sea_waybill | bill_of_lading | supplier_invoice | ht_invoice | packing_list | factory_pack_declaration | metal_content_worksheet | unknown
    recommended_model: str  # standard | premium | skip
    clean_char_count: int
    barcode_char_count: int
    image_count: int
    mask_image_count: int
    curve_count: int
    rect_count: int
    line_count: int
    effective_dpi: float
    needs_downsample: bool
    page_of_total: tuple[int, int] | None = None
    is_blank_template: bool = False
    blank_reason: str | None = None
    native_hint_text: str | None = None
    sample_lines: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_clean_text(page: pdfplumber.page.Page) -> tuple[str, int]:
    """过滤条码字体字符并清理 (cid:xx) 控制符。"""
    barcode_count = 0
    for ch in page.chars:
        if BARCODE_FONT_RE.search(ch.get("fontname") or ""):
            barcode_count += 1

    filtered = page.filter(
        lambda obj: not (
            obj.get("object_type") == "char"
            and BARCODE_FONT_RE.search(obj.get("fontname") or "")
        )
    )
    raw = filtered.extract_text() or ""
    cleaned = CID_ARTIFACT_RE.sub(" ", raw)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    return cleaned.strip(), barcode_count


def _detect_page_of_total(text: str) -> tuple[int, int] | None:
    m = PAGE_OF_RE.search(text)
    if not m:
        return None
    cur, tot = int(m.group(1)), int(m.group(2))
    if 1 <= cur <= tot <= 99:
        return (cur, tot)
    return None


def _detect_doc_hint(text: str, rect_count: int, line_count: int) -> str:
    if not text:
        return "unknown"
    upper = text.upper()
    if WORKSHEET_LABEL_RE.search(text):
        return "metal_content_worksheet"
    if FPD_LABEL_RE.search(text):
        return "factory_pack_declaration"
    # Helen of Troy -> OXO ERP 内部发票固定特征
    if (
        "BILL TO:" in upper
        and "SHIP TO:" in upper
        and "OXO INTERNATIONAL" in upper
        and ("TARIFF" in upper or "TAR IFF" in upper or (rect_count == 37 and line_count == 10))
    ):
        return "ht_invoice"
    # 按内容识别海运单/提单（不被 PROFORMA 标题误导）
    if "SEA WAYBILL" in upper or "MEDITERRANEAN SHIPPING COMPANY" in upper or "OOLU" in upper:
        return "sea_waybill"
    if "BILL OF LADING" in upper or "B/L NO" in upper or "COSCO" in upper or "COSU" in upper:
        return "bill_of_lading"
    if "PACKING LIST" in upper:
        return "packing_list"
    if "INVOICE" in upper:
        return "supplier_invoice"
    return "unknown"


def _is_fpd_blank_template(text: str) -> bool:
    """判定 FPD 空白续页（如 Boford 1 p8，仅有 Container 5–10 空表格框，无真实箱号或非零数据）。"""
    if not FPD_LABEL_RE.search(text):
        return False
    if CONTAINER_NO_RE.search(text):
        return False
    # 存在 Buyer/Seller 业务名或 GTN 单号则不是空模板页
    if re.search(r"GTN\s+Shipping\s+Order#\s*:\s*\d{6,}", text, re.IGNORECASE):
        return False
    if re.search(r"Business\s+Name\s*:\s*[A-Z0-9]{3,}", text, re.IGNORECASE):
        return False
    # 存在任意 6 位以上 PO 号（非标题年份）也视为有数据
    if re.search(r"\b2\d{5}\b", text):
        return False
    return True


def _is_vector_outlined_worksheet(text: str, img_count: int, curve_count: int) -> bool:
    """识别 Easerich 金属含量表：文本层只有空白表头标签，所有填写值均为矢量曲线。"""
    if not WORKSHEET_LABEL_RE.search(text):
        return False
    if img_count > 0 or curve_count < 15:
        return False
    # 检查核心标签后是否没有任何实际文本值
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    label_prefixes = (
        "aluminum or steel",
        "note:",
        "compliance with tariffs",
        "replace regulations",
        "1) style number",
        "(style or sku",
        "2) description",
        "(description used",
        "3) harmonized",
        "4) country of origin",
        "country shipped from",
        "(if different",
        "5) does the product",
        "a) - steel",
        "b) - aluminum",
        "6) steel products",
        "country of melting",
        "country of pouring",
        "7) aluminum products",
        "country of smelting",
        "country of casting",
        "8) manufacturer",
        "address:",
        "9) exporter",
        "10) completed by",
        "name:",
        "title:",
        "company:",
        "date:",
        "page ",
        "last updated",
    )
    non_template_lines = [
        ln for ln in lines if not any(ln.lower().startswith(p) for p in label_prefixes)
    ]
    return len(non_template_lines) == 0


def _analyze_images(page: pdfplumber.page.Page) -> dict[str, Any]:
    pw = float(page.width) or 1.0
    ph = float(page.height) or 1.0
    imgs = page.images or []
    mask_count = 0
    full_bg = False
    max_dpi = 0.0
    strip_count = 0
    strip_height_sum = 0.0

    for im in imgs:
        if im.get("imagemask"):
            mask_count += 1
        w_pt = max(float(im["x1"]) - float(im["x0"]), 0.1)
        h_pt = max(float(im["bottom"]) - float(im["top"]), 0.1)
        w_ratio = w_pt / pw
        h_ratio = h_pt / ph

        if w_ratio >= 0.85 and h_ratio >= 0.85:
            full_bg = True
        elif w_ratio >= 0.85 and 0.05 <= h_ratio <= 0.30:
            strip_count += 1
            strip_height_sum += h_ratio

        src = im.get("srcsize")
        if src and len(src) == 2 and src[0] and src[1]:
            dpi_x = (src[0] / w_pt) * 72.0
            dpi_y = (src[1] / h_pt) * 72.0
            # 只统计较大主体图像的 DPI，避免微小装饰线条误报
            if w_ratio >= 0.50 and h_ratio >= 0.10:
                max_dpi = max(max_dpi, dpi_x, dpi_y)

    is_strip_page = strip_count >= 4 and strip_height_sum >= 0.75
    return {
        "count": len(imgs),
        "mask_count": mask_count,
        "full_bg": full_bg,
        "is_strip_page": is_strip_page,
        "max_dpi": round(max_dpi, 1),
    }


def probe_pdf(pdf_path: Path) -> list[PageProbe]:
    """对单个 PDF 全页执行底层对象与构造探测。"""
    results: list[PageProbe] = []
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            clean_text, barcode_chars = _extract_clean_text(page)
            clean_chars = len(clean_text)
            lines = [ln.strip() for ln in clean_text.splitlines() if ln.strip()]
            img_meta = _analyze_images(page)
            rect_count = len(page.rects or [])
            line_count = len(page.lines or [])
            curve_count = len(page.curves or [])
            page_of_total = _detect_page_of_total(clean_text)

            is_blank = False
            blank_reason = None
            native_hint = None

            # 1. 判定构造类型
            if img_meta["is_strip_page"]:
                construction = "strip_scan_with_overlay" if clean_chars >= 5 else "single_image_scan"
                requires_vision = True
                doc_hint = "supplier_invoice"
                recommended_model = "premium"
                if clean_chars >= 5:
                    native_hint = clean_text
            elif img_meta["full_bg"] and img_meta["mask_count"] >= 1:
                # MRC 分层扫描页（忽略 < 30 字符扫描仪伪 OCR 乱码）
                construction = "mrc_layered_scan"
                requires_vision = True
                doc_hint = "unknown"
                recommended_model = "premium"
            elif img_meta["full_bg"] and clean_chars < 40:
                construction = "single_image_scan"
                requires_vision = True
                doc_hint = "unknown"
                recommended_model = "premium"
            elif img_meta["full_bg"]:
                # 全页扫描底图 + 外部预 OCR 隐藏文本层：强制走 premium 视觉，原生文本仅作辅助 hint
                construction = "single_image_scan"
                requires_vision = True
                doc_hint = _detect_doc_hint(clean_text, rect_count, line_count)
                recommended_model = "premium"
                native_hint = clean_text[:3000]
            elif _is_fpd_blank_template(clean_text):
                construction = "blank_template"
                requires_vision = False
                doc_hint = "factory_pack_declaration"
                recommended_model = "skip"
                is_blank = True
                blank_reason = "blank_template"
            elif _is_vector_outlined_worksheet(clean_text, img_meta["count"], curve_count):
                construction = "vector_outlined_form"
                requires_vision = True
                doc_hint = "metal_content_worksheet"
                recommended_model = "premium"
            elif clean_chars >= 40:
                doc_hint = _detect_doc_hint(clean_text, rect_count, line_count)
                if doc_hint == "factory_pack_declaration":
                    construction = "native_with_controls"
                    requires_vision = True
                    recommended_model = "standard"
                    native_hint = clean_text[:3000]
                else:
                    construction = "native_vector"
                    requires_vision = False
                    recommended_model = "standard" if doc_hint in (
                        "sea_waybill",
                        "bill_of_lading",
                        "ht_invoice",
                        "metal_content_worksheet",
                    ) else "premium"
                    native_hint = clean_text[:3000]
            else:
                construction = "single_image_scan" if img_meta["count"] > 0 else "blank_template"
                requires_vision = img_meta["count"] > 0
                doc_hint = "unknown"
                recommended_model = "premium" if requires_vision else "skip"
                if not requires_vision:
                    is_blank = True
                    blank_reason = "empty_page"

            needs_downsample = img_meta["max_dpi"] > 360.0

            results.append(
                PageProbe(
                    page_no=idx,
                    width_pt=round(float(page.width), 1),
                    height_pt=round(float(page.height), 1),
                    rotation=int(page.rotation or 0),
                    construction=construction,
                    requires_vision=requires_vision,
                    doc_hint=doc_hint,
                    recommended_model=recommended_model,
                    clean_char_count=clean_chars,
                    barcode_char_count=barcode_chars,
                    image_count=img_meta["count"],
                    mask_image_count=img_meta["mask_count"],
                    curve_count=curve_count,
                    rect_count=rect_count,
                    line_count=line_count,
                    effective_dpi=img_meta["max_dpi"],
                    needs_downsample=needs_downsample,
                    page_of_total=page_of_total,
                    is_blank_template=is_blank,
                    blank_reason=blank_reason,
                    native_hint_text=native_hint,
                    sample_lines=lines[:3],
                )
            )
    return results
