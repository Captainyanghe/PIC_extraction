"""智能逻辑切片器：跳过空模板页、按逻辑单据切分 1–4 页小 PDF、600dpi 自动降采样并输出 manifest.json。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
from PIL import Image

from . import __version__
from .probe import PageProbe, compute_sha256, probe_pdf


@dataclass
class ChunkSpec:
    chunk_id: str
    file: str
    source_pages: list[int]
    page_hint: str
    recommended_model: str
    downsampled: bool
    native_hint_text: str | None
    constructions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_chuco_worksheet_pair(p1: PageProbe, p2: PageProbe) -> bool:
    """识别 Chuco 扫描版 2 页金属含量表（奇数页 12+ 蒙版，偶数页 5–10 蒙版）。"""
    return (
        p1.construction == "mrc_layered_scan"
        and p2.construction == "mrc_layered_scan"
        and p1.image_count >= 12
        and 5 <= p2.image_count <= 10
    )


def plan_chunks(
    probes: list[PageProbe],
    max_pages_per_chunk: int = 4,
    max_scan_pages_per_chunk: int = 3,
) -> tuple[list[list[PageProbe]], list[dict[str, Any]]]:
    """将探测结果规划为 1–4 页逻辑切片及跳过页列表。"""
    skipped: list[dict[str, Any]] = []
    active: list[PageProbe] = []
    for p in probes:
        if p.is_blank_template:
            skipped.append(
                {
                    "page": p.page_no,
                    "reason": p.blank_reason or "blank_template",
                    "detected_as": p.doc_hint,
                }
            )
        else:
            active.append(p)

    groups: list[list[PageProbe]] = []
    i = 0
    n = len(active)
    seen_fpd = False

    while i < n:
        cur = active[i]
        if cur.doc_hint == "factory_pack_declaration":
            seen_fpd = True

        # 规则 1：2 页成对金属含量表（原生/矢量轮廓 Page 1 of 2 + Page 2 of 2）
        if (
            cur.doc_hint == "metal_content_worksheet"
            and i + 1 < n
            and active[i + 1].doc_hint == "metal_content_worksheet"
            and (
                (cur.page_of_total == (1, 2) and active[i + 1].page_of_total == (2, 2))
                or (cur.page_of_total is None and active[i + 1].page_of_total is None)
            )
        ):
            groups.append([cur, active[i + 1]])
            i += 2
            continue

        # 规则 2：FPD 之后出现的 Chuco 扫描版 2 页金属含量表（防止第 2 页成为无 Style Number 孤儿页）
        if seen_fpd and i + 1 < n and _is_chuco_worksheet_pair(cur, active[i + 1]):
            cur.doc_hint = "metal_content_worksheet"
            active[i + 1].doc_hint = "metal_content_worksheet"
            cur.recommended_model = "standard"
            active[i + 1].recommended_model = "standard"
            groups.append([cur, active[i + 1]])
            i += 2
            continue

        # 规则 3：明确识别出的原生/混合单据（如 Sea Waybill p1-3, H&T Invoice p50-52, FPD p10-11）
        if cur.doc_hint != "unknown":
            grp = [cur]
            j = i + 1
            while (
                j < n
                and len(grp) < max_pages_per_chunk
                and active[j].doc_hint == cur.doc_hint
                and active[j].page_no == grp[-1].page_no + 1
            ):
                # 防止把两个独立的 Page 1 of N 合并（但封面页 None -> Rider Page 1 of 2 属于同一份海运单）
                if (
                    active[j].page_of_total
                    and active[j].page_of_total[0] == 1
                    and grp[-1].page_of_total is not None
                ):
                    break
                grp.append(active[j])
                j += 1
            groups.append(grp)
            i = j
            continue

        # 规则 4：连续扫描页（发票/装箱单/600dpi 海运单），按相同构造与相似分辨率切成 <= 3 页小窗
        grp = [cur]
        j = i + 1
        while (
            j < n
            and len(grp) < max_scan_pages_per_chunk
            and active[j].doc_hint == "unknown"
            and active[j].page_no == grp[-1].page_no + 1
            and active[j].construction == cur.construction
            and active[j].needs_downsample == cur.needs_downsample
        ):
            # 若遇到扫描金属表对起点，提前断开
            if seen_fpd and j + 1 < n and _is_chuco_worksheet_pair(active[j], active[j + 1]):
                break
            grp.append(active[j])
            j += 1
        groups.append(grp)
        i = j

    return groups, skipped


def _write_lossless_chunk(src_pdf: pdfium.PdfDocument, page_nos_1based: list[int], out_path: Path) -> None:
    dst = pdfium.PdfDocument.new()
    try:
        dst.import_pages(src_pdf, pages=[p - 1 for p in page_nos_1based])
        dst.save(str(out_path))
    finally:
        dst.close()


def _write_downsampled_chunk(
    src_pdf: pdfium.PdfDocument,
    page_nos_1based: list[int],
    out_path: Path,
    target_dpi: int = 250,
) -> None:
    """将 600 DPI 等超大扫描页降采样渲染为 250 DPI JPEG 压缩 PDF。"""
    scale = target_dpi / 72.0
    pil_pages: list[Image.Image] = []
    for pno in page_nos_1based:
        bmp = src_pdf[pno - 1].render(scale=scale)
        img = bmp.to_pil().convert("RGB")
        pil_pages.append(img)
    pil_pages[0].save(
        str(out_path),
        format="PDF",
        resolution=float(target_dpi),
        save_all=True,
        append_images=pil_pages[1:],
        quality=88,
    )


def prepare_pdf(
    pdf_path: Path,
    out_dir: Path,
    job_id: str | None = None,
    max_pages_per_chunk: int = 4,
    max_scan_pages_per_chunk: int = 3,
    downsample_dpi: int = 250,
) -> dict[str, Any]:
    """对单个 PDF 执行探测、切片与 manifest.json 输出（Actions #1 核心逻辑）。"""
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    chunks_dir = out_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    sha256 = compute_sha256(pdf_path)
    stem = pdf_path.stem
    if not job_id:
        safe_stem = "".join(c if c.isalnum() else "_" for c in stem).strip("_").lower()
        job_id = f"{safe_stem}_{sha256[:8]}"

    probes = probe_pdf(pdf_path)
    groups, skipped = plan_chunks(
        probes,
        max_pages_per_chunk=max_pages_per_chunk,
        max_scan_pages_per_chunk=max_scan_pages_per_chunk,
    )

    chunk_specs: list[ChunkSpec] = []
    src_pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        for idx, grp in enumerate(groups, start=1):
            cid = f"c{idx:02d}"
            rel_file = f"chunks/{cid}.pdf"
            abs_file = out_dir / rel_file
            page_nos = [p.page_no for p in grp]
            need_ds = any(p.needs_downsample for p in grp)

            if need_ds:
                _write_downsampled_chunk(src_pdf, page_nos, abs_file, target_dpi=downsample_dpi)
            else:
                _write_lossless_chunk(src_pdf, page_nos, abs_file)

            # 汇总原生覆盖/辅助文本
            hints = [
                f"[Page {p.page_no}]\n{p.native_hint_text}"
                for p in grp
                if p.native_hint_text
            ]
            # 只要切片里任意页建议 premium，则整片走 premium
            rec_model = "premium" if any(p.recommended_model == "premium" for p in grp) else "standard"
            page_hint = grp[0].doc_hint

            chunk_specs.append(
                ChunkSpec(
                    chunk_id=cid,
                    file=rel_file,
                    source_pages=page_nos,
                    page_hint=page_hint,
                    recommended_model=rec_model,
                    downsampled=need_ds,
                    native_hint_text="\n\n".join(hints) if hints else None,
                    constructions=[p.construction for p in grp],
                )
            )
    finally:
        src_pdf.close()

    manifest: dict[str, Any] = {
        "schema_version": "2.0",
        "parser_version": f"pic-v{__version__}",
        "job_id": job_id,
        "source_file": pdf_path.name,
        "stem": stem,
        "sha256": sha256,
        "total_pages": len(probes),
        "prepared_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "skipped_pages": skipped,
        "chunks": [c.to_dict() for c in chunk_specs],
        "page_probes": [p.to_dict() for p in probes],
    }

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
