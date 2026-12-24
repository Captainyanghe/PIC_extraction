"""PIC_extraction 命令行入口：支持本地单文件/全批次测试与 GitHub Actions 两段式自动化运行。"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .md_renderer import render_markdown
from .probe import compute_sha256, probe_pdf
from .slicer import plan_chunks, prepare_pdf
from .stitcher import stitch_package
from .validator import validate_package


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_audit_batch(args: argparse.Namespace) -> int:
    pdf_dir = Path(args.pdf_dir)
    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs found in {pdf_dir}")
        return 1

    print(f"{'File':18s} | {'Pgs':>3s} | {'Skip':>4s} | {'Chunks':>6s} | {'MaxPg':>5s} | {'DS':>2s} | Chunk Plan")
    print("-" * 105)
    for p in pdfs:
        probes = probe_pdf(p)
        groups, skipped = plan_chunks(probes)
        max_pg = max((len(g) for g in groups), default=0)
        ds_cnt = sum(1 for g in groups if any(x.needs_downsample for x in g))
        plan_str = ", ".join(
            f"{[x.page_no for x in g]}:{g[0].doc_hint[:6]}/{'P' if any(x.recommended_model == 'premium' for x in g) else 'S'}"
            for g in groups
        )
        if len(plan_str) > 55:
            plan_str = plan_str[:52] + "..."
        print(f"{p.name:18s} | {len(probes):3d} | {len(skipped):4d} | {len(groups):6d} | {max_pg:5d} | {ds_cnt:2d} | {plan_str}")
    return 0


def cmd_prepare_one(args: argparse.Namespace) -> int:
    manifest = prepare_pdf(Path(args.pdf), Path(args.out_dir), job_id=args.job_id)
    print(
        f"[OK] Prepared {manifest['source_file']} -> {args.out_dir} "
        f"(pages={manifest['total_pages']}, skipped={len(manifest['skipped_pages'])}, chunks={len(manifest['chunks'])})"
    )
    for c in manifest["chunks"]:
        print(
            f"  - {c['chunk_id']}: pages={c['source_pages']} hint={c['page_hint']} "
            f"model={c['recommended_model']} ds={c['downsampled']} file={c['file']}"
        )
    return 0


def cmd_prepare_inbox(args: argparse.Namespace) -> int:
    inbox = Path(args.inbox)
    staging = Path(args.staging)
    outbox = Path(args.outbox)
    dead = Path(args.dead)

    pdfs = sorted(p for p in inbox.rglob("*.pdf") if p.is_file())
    if not pdfs:
        print("inbox/ is empty; nothing to prepare.")
        return 0

    for pdf_path in pdfs:
        try:
            sha8 = compute_sha256(pdf_path)[:8]
            safe_stem = "".join(c if c.isalnum() else "_" for c in pdf_path.stem).strip("_").lower() or "pdf"
            tmp_job = f"{safe_stem}_{sha8}"
            out_dir = staging / tmp_job
            manifest = prepare_pdf(pdf_path, out_dir, job_id=tmp_job)
            print(f"[OK] {pdf_path.name} -> staging/{manifest['job_id']} ({len(manifest['chunks'])} chunks)")
            pdf_path.unlink()
            if pdf_path.parent != inbox and not any(pdf_path.parent.iterdir()):
                pdf_path.parent.rmdir()
        except Exception as exc:
            dead.mkdir(parents=True, exist_ok=True)
            shutil.move(str(pdf_path), str(dead / pdf_path.name))
            safe_stem = "".join(c if c.isalnum() else "_" for c in pdf_path.stem).strip("_").lower() or "pdf"
            failed_job = f"{safe_stem}_failed"
            failed_meta = {
                "jobId": failed_job,
                "stem": pdf_path.stem,
                "sourceFileName": pdf_path.name,
                "status": "Failed",
                "qaStatus": "fail",
                "stage": "prepare",
                "files": [],
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-1500:],
                "parserVersion": f"pic-v{__version__}",
                "processedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            _write_json(outbox / failed_job / "_meta.json", failed_meta)
            _write_json(outbox / "_failed" / f"{pdf_path.stem}.json", failed_meta)
            print(f"[FAIL] {pdf_path.name}: {exc}", file=sys.stderr)
    return 0


def finalize_single(manifest_path: Path, extracted_dir: Path, out_dir: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunk_outputs: dict[str, dict[str, Any]] = {}
    for cm in manifest.get("chunks") or []:
        cid = cm["chunk_id"]
        c_json = extracted_dir / f"{cid}.json"
        if c_json.exists():
            chunk_outputs[cid] = json.loads(c_json.read_text(encoding="utf-8"))

    pkg = stitch_package(manifest, chunk_outputs)
    qa = validate_package(pkg)
    md_text = render_markdown(pkg, qa)

    stem = manifest["stem"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{stem}.md").write_text(md_text, encoding="utf-8")
    _write_json(out_dir / f"{stem}.json", pkg)
    _write_json(out_dir / f"{stem}.qa.json", qa)

    final_status = "QA_Failed" if qa["qa_status"] == "fail" else "Succeeded"
    meta = {
        "jobId": manifest["job_id"],
        "stem": stem,
        "sourceFileName": manifest["source_file"],
        "status": final_status,
        "qaStatus": qa["qa_status"],
        "documentCount": len(pkg["documents"]),
        "skippedPages": [s["page"] for s in pkg["skipped_pages"]],
        "files": [f"{stem}.md", f"{stem}.json", f"{stem}.qa.json"],
        "error": "QA validation failed; see qa.json for details." if final_status == "QA_Failed" else None,
        "parserVersion": f"pic-v{__version__}",
        "processedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _write_json(out_dir / "_meta.json", meta)
    return meta


def cmd_finalize_one(args: argparse.Namespace) -> int:
    meta = finalize_single(Path(args.manifest), Path(args.extracted_dir), Path(args.out_dir))
    print(
        f"[OK] Finalized {meta['sourceFileName']} -> {args.out_dir} "
        f"(docs={meta['documentCount']}, qa={meta['qaStatus']}, files={meta['files']})"
    )
    return 0


def cmd_finalize_extracted(args: argparse.Namespace) -> int:
    staging = Path(args.staging)
    extracted = Path(args.extracted)
    outbox = Path(args.outbox)

    ready_files = sorted(extracted.glob("*/_ready.json"))
    if not ready_files:
        print("No extracted/*/_ready.json found; nothing to finalize.")
        return 0

    for rf in ready_files:
        job_dir = rf.parent
        job_id = job_dir.name
        manifest_path = staging / job_id / "manifest.json"
        if not manifest_path.exists():
            failed_meta = {
                "jobId": job_id,
                "stem": job_id,
                "sourceFileName": None,
                "status": "Failed",
                "qaStatus": "fail",
                "stage": "finalize",
                "files": [],
                "error": f"Missing manifest for {job_id}: {manifest_path}",
                "parserVersion": f"pic-v{__version__}",
                "processedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            _write_json(outbox / job_id / "_meta.json", failed_meta)
            _write_json(outbox / "_failed" / f"{job_id}.json", failed_meta)
            if args.cleanup:
                rf.unlink(missing_ok=True)
            print(f"[FAIL] Missing manifest for {job_id}: {manifest_path}", file=sys.stderr)
            continue
        try:
            meta = finalize_single(manifest_path, job_dir, outbox / job_id)
            print(f"[OK] Finalized job {job_id} -> outbox/{job_id} (status={meta['status']}, qa={meta['qaStatus']})")
            if args.cleanup:
                shutil.rmtree(staging / job_id, ignore_errors=True)
                shutil.rmtree(job_dir, ignore_errors=True)
        except Exception as exc:
            src_name = None
            stem_name = job_id
            try:
                m_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
                src_name = m_raw.get("source_file")
                stem_name = m_raw.get("stem") or job_id
            except Exception:
                pass
            failed_meta = {
                "jobId": job_id,
                "stem": stem_name,
                "sourceFileName": src_name,
                "status": "Failed",
                "qaStatus": "fail",
                "stage": "finalize",
                "files": [],
                "error": f"{type(exc).__name__}: {exc}",
                "parserVersion": f"pic-v{__version__}",
                "processedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            _write_json(outbox / job_id / "_meta.json", failed_meta)
            _write_json(outbox / "_failed" / f"{job_id}.json", failed_meta)
            if args.cleanup:
                rf.unlink(missing_ok=True)
            print(f"[FAIL] Finalize {job_id}: {exc}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pic-extraction", description="PIC_extraction CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("audit-batch", help="Probe & plan chunks for all PDFs in a folder")
    pa.add_argument("pdf_dir")
    pa.set_defaults(func=cmd_audit_batch)

    p1 = sub.add_parser("prepare-one", help="Prepare chunks & manifest for one PDF")
    p1.add_argument("pdf")
    p1.add_argument("--out-dir", required=True)
    p1.add_argument("--job-id", default=None)
    p1.set_defaults(func=cmd_prepare_one)

    pi = sub.add_parser("prepare-inbox", help="Actions #1: process all PDFs in inbox/")
    pi.add_argument("--inbox", default="inbox")
    pi.add_argument("--staging", default="staging")
    pi.add_argument("--outbox", default="outbox")
    pi.add_argument("--dead", default="dead")
    pi.set_defaults(func=cmd_prepare_inbox)

    pf1 = sub.add_parser("finalize-one", help="Stitch, validate, and render MD for one job")
    pf1.add_argument("manifest")
    pf1.add_argument("extracted_dir")
    pf1.add_argument("--out-dir", required=True)
    pf1.set_defaults(func=cmd_finalize_one)

    pfe = sub.add_parser("finalize-extracted", help="Actions #2: finalize all ready jobs in extracted/")
    pfe.add_argument("--staging", default="staging")
    pfe.add_argument("--extracted", default="extracted")
    pfe.add_argument("--outbox", default="outbox")
    pfe.add_argument("--cleanup", action="store_true")
    pfe.set_defaults(func=cmd_finalize_extracted)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
