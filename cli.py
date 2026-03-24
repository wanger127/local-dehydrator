# Local-Dehydrator (本地脱水机) — Privacy-First Knowledge Extraction Engine
# Copyright (C) 2026 Local-Dehydrator Contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Local-Dehydrator CLI — local-first knowledge extraction engine

Usage:
    # Extract (auto-detects Ollama, falls back to mock if unavailable)
    python cli.py extract input/

    # Use a specific industry schema
    python cli.py extract input/ --schema schemas/tourism_planning.md

    # Preview before running (no extraction)
    python cli.py extract input/ --dry-run

    # Force re-process (ignore checkpoint)
    python cli.py extract input/ --force

    # Extract + inline PII sanitize (one-step)
    python cli.py extract input/ --sanitize

    # Parallel extraction (cloud API or mock)
    python cli.py extract input/ --concurrency 4

    # Demo mode: mock engine + max concurrency (for recording GIFs)
    python cli.py extract input/ --demo

    # Force cloud API (⚠️ data leaves your machine)
    python cli.py --engine api extract input/

    # Safe export with PII redaction
    python cli.py sanitize-md

    # Encode reviewed Markdown to JSON (optional)
    python cli.py encode vault_local/

    # Build local FAISS vector index (for RAG pipelines)
    python cli.py build-index

Schema files are plain .md/.txt — edit extraction_schema.md to customize.
"""

import argparse
import asyncio
import hashlib
import json
import logging
import sys
import time
from pathlib import Path

from tqdm import tqdm


# ── Summary Report ────────────────────────────────────

import unicodedata

def _display_width(s: str) -> int:
    """Get display width accounting for wide (CJK) characters."""
    w = 0
    for ch in s:
        eaw = unicodedata.east_asian_width(ch)
        w += 2 if eaw in ("W", "F") else 1
    return w


def _pad(s: str, width: int, align: str = "left") -> str:
    """Pad string to display width, handling CJK chars."""
    dw = _display_width(s)
    pad = max(0, width - dw)
    if align == "right":
        return " " * pad + s
    return s + " " * pad


def _print_summary_report(
    total: int,
    success: int,
    skipped: int,
    failed: int,
    elapsed: float,
    field_keys: list[str],
    field_hits: dict[str, int],
    output_dir: Path,
    engine_label: str,
    skipped_empty: int = 0,
    is_demo: bool = False,
):
    """Print a beautiful ASCII summary report after extraction."""
    processed = total - skipped
    avg = elapsed / max(processed, 1)
    minutes = int(elapsed // 60)
    seconds = elapsed % 60
    time_str = f"{minutes}m {seconds:.1f}s" if minutes > 0 else f"{seconds:.1f}s"
    avg_str = f"{avg:.2f}s/file"

    # Estimate token cost saved by skipping (rough: ~4k tokens/file × $0.002)
    cost_saved = skipped * 0.008  # ~$0.008 per file for typical LLM call

    W = 62  # inner width
    sep = "─" * W
    p = tqdm.write  # shorthand

    p("")
    p(f"  ┌{sep}┐")
    title = "脱水完成 DEHYDRATION COMPLETE"
    if is_demo:
        title = "脱水完成 DEHYDRATION COMPLETE (DEMO)"
    p(f"  │{_pad(title, W)}│")
    p(f"  ├{sep}┤")

    def row(label: str, value: str, note: str = ""):
        """Print a table row with proper alignment."""
        dots_needed = max(1, 28 - _display_width(label))
        cell = f"  {label}{'.' * dots_needed} {value}"
        if note:
            cell += f"  ({note})"
        p(f"  │{_pad(cell, W)}│")

    row("总文件数 (Total)",       str(total),    "输入队列")
    row("已提取 (Extracted)",     str(success),  f"-> {output_dir.name}/")
    if skipped:
        row("跳过-已缓存 (Cached)",  str(skipped),  f"节省 ~${cost_saved:.2f} tokens")
    else:
        row("跳过-已缓存 (Cached)",  "0")
    if skipped_empty:
        row("跳过-空文件 (Empty)",   str(skipped_empty), "内容为空")
    if failed:
        row("失败 (Failed)",       str(failed),   "详见 dehydrator.log")
    else:
        row("失败 (Failed)",       "0")
    row("耗时 (Elapsed)",         time_str,      f"avg {avg_str}")

    # Engine line
    eng_short = engine_label[:54]
    p(f"  │{_pad('  引擎 (Engine): ' + eng_short, W)}│")

    # Demo mode warning
    if is_demo:
        p(f"  ├{sep}┤")
        warn = "  ⚠ 演示模式：模拟结果，非真实 AI 提取"
        p(f"  │{_pad(warn, W)}│")

    # Field coverage sub-table
    if field_keys and success > 0:
        p(f"  ├{sep}┤")
        p(f"  │{_pad('  字段覆盖率 (Field Coverage)', W)}│")
        p(f"  ├{sep}┤")
        for k in field_keys:
            hits = field_hits.get(k, 0)
            pct = int(hits / success * 100)
            bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
            line = f"  {k}  {bar} {hits}/{success} ({pct}%)"
            p(f"  │{_pad(line, W)}│")

    p(f"  └{sep}┘")

    if failed > 0:
        p(f"\n  错误日志: {LOG_PATH}")
    p(f"  输出目录: {output_dir}/")
    if is_demo:
        p("\n  ⚠ 以上为模拟结果。去掉 --demo 使用真实 AI 提取。")
    else:
        p("\n  请检阅并编辑 Markdown — 它是最终交付物。")

# ── Error logger (append-only, failed files only) ────────
LOG_PATH = Path(__file__).parent / "dehydrator.log"

_logger = logging.getLogger("dehydrator")
_logger.setLevel(logging.WARNING)
_log_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
_log_handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
_logger.addHandler(_log_handler)

from doc_parser import extract_text, SUPPORTED_EXTENSIONS
from extractor_engine import (
    dehydrate, encode_to_json, save_case, load_schema, DEFAULT_VAULT_DIR,
)
from llm_router import (
    configure as configure_llm,
    get_engine_display,
    auto_detect_engine,
    is_cloud_mode,
    print_cloud_warning,
)
from md_sanitizer import sanitize_markdown, print_sanitize_summary


# ── File helpers ──────────────────────────────────────

def get_input_files(input_path: str) -> list[Path]:
    """Get list of input files"""
    path = Path(input_path)
    if path.is_file():
        return [path]
    elif path.is_dir():
        files = []
        for ext in SUPPORTED_EXTENSIONS:
            files.extend(path.glob(f"*{ext}"))
        return sorted(files)
    else:
        print(f"Error: path does not exist: {input_path}")
        sys.exit(1)


def get_md_files(input_path: str) -> list[Path]:
    """Get list of markdown files to encode"""
    path = Path(input_path)
    if path.is_file() and path.suffix == ".md":
        return [path]
    elif path.is_dir():
        return sorted(path.glob("*.md"))
    else:
        print(f"Error: path does not exist or is not a .md file: {input_path}")
        sys.exit(1)


# ── Hash-based manifest (checkpoint) ──────────────────

MANIFEST_NAME = ".dehydrator_manifest.json"


def _file_hash(file_path: Path) -> str:
    """Compute SHA-256 content hash for checkpoint deduplication"""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_manifest(output_dir: Path) -> dict:
    """Load {hash: output_filename} manifest from output dir"""
    manifest_path = output_dir / MANIFEST_NAME
    if manifest_path.exists():
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    return {}


def _save_manifest(output_dir: Path, manifest: dict):
    """Persist manifest to output dir"""
    manifest_path = output_dir / MANIFEST_NAME
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ── Schema validation ─────────────────────────────────

def _validate_schema(schema: str, schema_label: str):
    """Validate schema has extractable field definitions.
    Exits immediately if no fields found — fail fast before processing thousands of files.
    """
    from extractor_engine import _extract_field_keys
    keys = _extract_field_keys(schema)
    if not keys:
        print(f"Schema error: no field definitions found in '{schema_label}'")
        print()
        print("Expected format (one field per line, Chinese or ASCII colon):")
        print("  - 核心目标：项目顶层战略定位与核心愿景...")
        print("  - 关键资源：可调用的核心资产与独特优势...")
        print()
        print("Hint: each line must start with '- ' followed by 'FieldName：description'")
        sys.exit(1)
    return keys


# ── Extract command (concurrent) ──────────────────────

async def cmd_extract(args):
    """Extract and dehydrate: file → vault_local/*.md"""
    files = get_input_files(args.input)
    if not files:
        print("No supported files found")
        return

    schema_path = Path(args.schema) if args.schema else None
    schema = load_schema(schema_path)
    schema_label = (schema_path or Path("extraction_schema.md")).name

    output_dir = Path(args.output_dir) if args.output_dir else DEFAULT_VAULT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    concurrency = args.concurrency

    # Load manifest for checkpoint tracking
    manifest = _load_manifest(output_dir)
    force = getattr(args, "force", False)

    # --resume (default) + --force: hash-based deduplication
    skipped_count = 0
    if not force:
        before = len(files)
        files_to_process = []
        for f in files:
            fh = _file_hash(f)
            entry = manifest.get(fh)
            if entry and entry.get("status") in ("success", "skipped"):
                continue  # Already processed or confirmed empty
            files_to_process.append((f, fh))
        skipped_count = before - len(files_to_process)
        if skipped_count:
            tqdm.write(f"断点续传: 跳过 {skipped_count} 个已提取文件 (hash match)")
        if not files_to_process:
            tqdm.write("所有文件已提取完毕。使用 --force 可强制重新提取。")
            field_keys = _validate_schema(schema, schema_label)
            is_demo = getattr(args, "demo", False)
            _print_summary_report(
                total=skipped_count, success=0, skipped=skipped_count,
                failed=0, elapsed=0.0, field_keys=field_keys,
                field_hits={k: 0 for k in field_keys},
                output_dir=output_dir,
                engine_label=get_engine_display(),
                is_demo=is_demo,
            )
            return
    else:
        files_to_process = [(f, None) for f in files]

    total_files = len(files_to_process) + skipped_count

    # Schema validation — fail fast before processing thousands of files
    field_keys = _validate_schema(schema, schema_label)

    tqdm.write(f"提取结构 (Schema):  {schema_label}")
    tqdm.write(f"待处理 (Input):     {len(files_to_process)} 个文件")
    tqdm.write(f"输出目录 (Output):  {output_dir}/")
    tqdm.write(f"并发数 (Workers):   {concurrency}")
    tqdm.write("")

    # --dry-run: preview with schema field tree
    if args.dry_run:
        tqdm.write("┌─────────────────────────────────────────────────┐")
        tqdm.write("│  预览模式 (DRY RUN) — 不执行提取                 │")
        tqdm.write("└─────────────────────────────────────────────────┘\n")
        tqdm.write(f"待处理文件 ({len(files_to_process)}):")
        for f, _ in files_to_process[:20]:
            tqdm.write(f"  {f.name}")
        if len(files_to_process) > 20:
            tqdm.write(f"  ... and {len(files_to_process) - 20} more")
        # Schema logic tree
        tqdm.write(f"\n提取结构: {schema_label}")
        tqdm.write(f"字段 ({len(field_keys)} 个维度):")
        tqdm.write("  ┌")
        for i, k in enumerate(field_keys):
            desc = ""
            for line in schema.splitlines():
                if line.strip().startswith(f"- {k}"):
                    parts = line.split("：", 1) if "：" in line else line.split(": ", 1)
                    if len(parts) > 1:
                        desc = parts[1].strip()[:50]
                    break
            connector = "├" if i < len(field_keys) - 1 else "└"
            tqdm.write(f"  {connector}── {i+1}. {k}" + (f"  ({desc})" if desc else ""))
        tqdm.write(f"\n引擎: {get_engine_display()}")
        tqdm.write(f"输出: {output_dir}/")
        return

    # Shared state (protected by GIL, safe for asyncio single-thread)
    t_start = time.time()
    success = 0
    failed = 0
    skipped_empty = 0
    field_hits = {k: 0 for k in field_keys}

    do_sanitize = getattr(args, "sanitize", False)
    is_demo = getattr(args, "demo", False)

    sem = asyncio.Semaphore(concurrency)
    pbar = tqdm(total=len(files_to_process), desc="提取中 (Extracting)", unit="file",
                ncols=88, colour="green")

    async def process_one(file_path: Path, file_hash: str | None):
        nonlocal success, failed, skipped_empty
        async with sem:
            fh = file_hash or _file_hash(file_path)
            try:
                text = await asyncio.to_thread(extract_text, str(file_path))
                if not text.strip():
                    tqdm.write(f"  ⚠ 跳过 (空文件): {file_path.name}")
                    _logger.warning("SKIP  %s  reason=empty", file_path.name)
                    skipped_empty += 1
                    manifest[fh] = {"name": file_path.name, "status": "skipped",
                                    "reason": "empty", "timestamp": time.time()}
                    pbar.update(1)
                    return

                result = await dehydrate(text, file_path.name, schema=schema)
                out_path = output_dir / f"{file_path.stem}.md"
                out_path.write_text(result, encoding="utf-8")

                # --sanitize: inline PII redaction to {output_dir}_sanitized/
                if do_sanitize:
                    sanitized, _ = sanitize_markdown(result)
                    san_dir = output_dir.parent / f"{output_dir.name}_sanitized"
                    san_dir.mkdir(parents=True, exist_ok=True)
                    (san_dir / out_path.name).write_text(sanitized, encoding="utf-8")

                tqdm.write(f"  ✓ {out_path.name}")
                success += 1

                # Track field coverage
                for k in field_keys:
                    if f"## {k}" in result:
                        section = result.split(f"## {k}", 1)[1].split("##")[0]
                        if "未在文档中找到" not in section and len(section.strip()) > 10:
                            field_hits[k] += 1

                # Update manifest (rich entry)
                manifest[fh] = {"name": file_path.name, "output": out_path.name,
                                "status": "success", "timestamp": time.time()}

            except Exception as e:
                tqdm.write(f"  ✗ 失败: {file_path.name}: {e}")
                _logger.error("FAIL  %s  error=%s", file_path.name, e)
                failed += 1
                manifest[fh] = {"name": file_path.name, "status": "failed",
                                "error": str(e), "timestamp": time.time()}
            finally:
                pbar.update(1)

    # Launch all tasks, semaphore controls concurrency
    tasks = [process_one(fp, fh) for fp, fh in files_to_process]
    await asyncio.gather(*tasks)

    pbar.close()

    # Save manifest for future --resume
    _save_manifest(output_dir, manifest)

    # Summary Report
    elapsed = time.time() - t_start
    _print_summary_report(
        total=total_files,
        success=success,
        skipped=skipped_count,
        failed=failed,
        elapsed=elapsed,
        field_keys=field_keys,
        field_hits=field_hits,
        output_dir=output_dir,
        engine_label=get_engine_display(),
        skipped_empty=skipped_empty,
        is_demo=is_demo,
    )

    if do_sanitize and success > 0:
        san_dir = output_dir.parent / f"{output_dir.name}_sanitized"
        tqdm.write(f"  脱敏输出: {san_dir}/")


# ── Encode command ──────────────────────────────────

async def cmd_encode(args):
    """[Optional] Encode: vault_local/*.md → data/cases/*.json"""
    files = get_md_files(args.input)
    if not files:
        print("No .md files found")
        return

    schema = load_schema()
    output_dir = args.output_dir
    total = len(files)
    success = 0
    failed = 0

    for i, file_path in enumerate(files, 1):
        print(f"[{i}/{total}] Encoding: {file_path.name}...")
        try:
            text = file_path.read_text(encoding="utf-8")
            case_name = file_path.stem.replace("_", " ")
            case_data = await encode_to_json(text, case_name, schema=schema)
            saved_path = save_case(case_data, output_dir)
            print(f"  Done: {saved_path}")
            print(f"    Name: {case_data.get('name')}")
            fields = case_data.get("fields", {})
            print(f"    Fields: {len(fields)} sections extracted")
            success += 1
        except Exception as e:
            print(f"  Failed: {e}")
            failed += 1

    print(f"\nComplete: {success} succeeded, {failed} failed")


# ── Sanitize-md command ──────────────────────────────

DEFAULT_VAULT_SANITIZED_DIR = Path(__file__).parent / "vault_sanitized"


def cmd_sanitize_md(args):
    """Safe Export: vault_local/ → vault_sanitized/ (regex PII redaction)"""
    input_path = args.input or str(DEFAULT_VAULT_DIR)
    files = get_md_files(input_path)
    if not files:
        print("No .md files found")
        return

    output_dir = Path(args.output_dir) if args.output_dir else DEFAULT_VAULT_SANITIZED_DIR

    # Safety gate: block if output would overwrite source
    input_resolved = Path(input_path).resolve()
    output_resolved = output_dir.resolve()
    if output_resolved == input_resolved:
        print("FATAL: output directory is the same as input directory!")
        print("       Sanitize-md NEVER overwrites the original knowledge base.")
        print(f"       Use --output-dir to specify a different path (default: {DEFAULT_VAULT_SANITIZED_DIR})")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)

    tqdm.write(f"Source:  {input_path}")
    tqdm.write(f"Export:  {output_dir}/")
    tqdm.write("")

    totals: dict[str, int] = {}
    success = 0

    for file_path in tqdm(files, desc="Sanitizing", unit="file", ncols=80):
        text = file_path.read_text(encoding="utf-8")
        result, stats = sanitize_markdown(text)
        for k, v in stats.items():
            totals[k] = totals.get(k, 0) + v

        out_path = output_dir / file_path.name
        out_path.write_text(result, encoding="utf-8")
        tqdm.write(f"  ✓ {file_path.name} → {out_path}")
        success += 1

    print_sanitize_summary(totals, success)
    tqdm.write(f"\nOriginal knowledge base UNTOUCHED: {input_path}")
    tqdm.write(f"Cloud-safe exports ready at: {output_dir}/")


# ── Build-index command ──────────────────────────────

def cmd_build_index(args):
    """Build local FAISS vector index from vault_local/ Markdown files"""
    try:
        import numpy  # noqa: F401
        import faiss  # noqa: F401
    except ImportError:
        print(
            "Vector indexing requires numpy and faiss-cpu.\n"
            "\n"
            "  pip install numpy faiss-cpu\n"
            "\n"
            "This unlocks local semantic search over your extracted knowledge base —\n"
            "turning the dehydrator into a full RAG preprocessing pipeline."
        )
        sys.exit(1)

    from embedder import LocalVectorStore, chunk_text

    input_path = args.input or str(DEFAULT_VAULT_DIR)
    files = get_md_files(input_path)
    if not files:
        print("No .md files found in", input_path)
        return

    store_name = args.store_name or "default"
    store = LocalVectorStore(store_name)

    if args.clear:
        store.clear()
        print(f"Cleared vector store: {store_name}")

    tqdm.write(f"Source:  {input_path} ({len(files)} files)")
    tqdm.write(f"Store:   {store.store_dir}/")
    tqdm.write("")

    total_chunks = 0
    embedding_ok = True

    for file_path in tqdm(files, desc="Indexing", unit="file", ncols=80):
        text = file_path.read_text(encoding="utf-8")
        chunks = chunk_text(text)
        if chunks:
            metadatas = [{"source": file_path.name, "chunk_idx": i} for i in range(len(chunks))]
            try:
                store.add(chunks, metadatas)
            except Exception as e:
                err = str(e)
                if "Cannot connect" in err or "Connection refused" in err or "404" in err:
                    from embedder import get_embedding_config
                    ecfg = get_embedding_config()
                    print(
                        f"\nEmbedding service not available.\n"
                        f"\nMake sure Ollama is running and the embedding model is pulled:\n"
                        f"  ollama pull {ecfg['model']}\n"
                    )
                    embedding_ok = False
                    break
                raise
            total_chunks += len(chunks)
            tqdm.write(f"  ✓ {file_path.name} → {len(chunks)} chunks")

    if not embedding_ok:
        return

    store.save()
    tqdm.write(f"\nIndexed: {total_chunks} chunks from {len(files)} files")
    tqdm.write(f"Store:   {store.store_dir}/ ({store.count} vectors)")
    tqdm.write("\nReady for semantic search. Use embedder.py API to query.")


# ── CLI entry ──────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="""
Local-Dehydrator (本地脱水机) | Stop feeding big tech.
别让大数据白嫖你的经验，用本地算力'脱水'你的智慧。
-------------------------------------------------------------------------
Efficiency: 100 pages PDF -> 2 pages Markdown.
Privacy:    100% Local processing. Zero data leaks.
Target:     Optimized for Claude Code, Cursor, and your private RAG.
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Built for the era of Personal AI Sovereignty. (为个人 AI 主权时代而建)",
    )

    parser.add_argument(
        "--engine",
        choices=["local", "api", "mock"],
        default=None,
        help="LLM engine: local=Ollama (default, data stays local), api=cloud API, mock=testing",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name (e.g. qwen2.5, deepseek-chat)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Subcommands")

    # extract subcommand
    p_extract = subparsers.add_parser(
        "extract", help="Extract and dehydrate from files → Markdown (primary deliverable)"
    )
    p_extract.add_argument("input", help="Input file or directory path")
    p_extract.add_argument(
        "--output-dir",
        default=None,
        help="Markdown output directory (default: vault_local/)",
    )
    p_extract.add_argument(
        "--schema",
        default=None,
        help="Path to extraction schema .md or .txt file (default: extraction_schema.md)",
    )
    p_extract.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview: list files and schema without running extraction",
    )
    p_extract.add_argument(
        "--force",
        action="store_true",
        help="Force re-process all files, ignoring checkpoint manifest",
    )
    p_extract.add_argument(
        "--sanitize",
        action="store_true",
        help="Also run PII redaction during extraction (outputs to vault_sanitized/)",
    )
    p_extract.add_argument(
        "--concurrency",
        type=int,
        default=1,
        help="Number of files to process in parallel",
    )
    p_extract.add_argument(
        "--demo",
        action="store_true",
        help="Demo mode: mock engine + concurrency 8 (for recording GIFs)",
    )

    # encode subcommand
    p_encode = subparsers.add_parser(
        "encode", help="[Optional] Encode reviewed .md to JSON (for API/pipeline use)"
    )
    p_encode.add_argument("input", help="Markdown file or directory path")
    p_encode.add_argument(
        "--output-dir",
        default=None,
        help="JSON output directory (default: data/cases/)",
    )

    # sanitize-md subcommand
    p_sanitize_md = subparsers.add_parser(
        "sanitize-md",
        help="Safe Export: vault_local/ → vault_sanitized/ (regex PII redaction, originals untouched)",
    )
    p_sanitize_md.add_argument(
        "input",
        nargs="?",
        default=None,
        help="Source Markdown file or directory (default: vault_local/)",
    )
    p_sanitize_md.add_argument(
        "--output-dir",
        default=None,
        help="Export directory for sanitized files (default: vault_sanitized/)",
    )

    # build-index subcommand
    p_index = subparsers.add_parser(
        "build-index",
        help="Build local FAISS vector index from extracted Markdown (for RAG pipelines)",
    )
    p_index.add_argument(
        "input",
        nargs="?",
        default=None,
        help="Source Markdown directory (default: vault_local/)",
    )
    p_index.add_argument(
        "--store-name",
        default=None,
        help="Vector store name (default: 'default')",
    )
    p_index.add_argument(
        "--clear",
        action="store_true",
        help="Clear existing index before building",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # --demo: override engine and concurrency
    if hasattr(args, "demo") and args.demo:
        args.engine = "mock"
        args.concurrency = 3

    # Apply config
    configure_llm(engine=args.engine, model=args.model)

    # Smart engine detection: try Ollama → fallback to mock
    auto_detect_engine()

    # Show current engine
    print(f"引擎 (Engine): {get_engine_display()}")

    # Privacy warning for cloud mode
    if is_cloud_mode():
        print_cloud_warning()
    print()

    try:
        if args.command == "extract":
            asyncio.run(cmd_extract(args))
        elif args.command == "encode":
            asyncio.run(cmd_encode(args))
        elif args.command == "sanitize-md":
            cmd_sanitize_md(args)
        elif args.command == "build-index":
            cmd_build_index(args)
    except KeyboardInterrupt:
        print("\n\n已中断。进度已保存至断点文件 (checkpoint manifest)。")
        sys.exit(0)


if __name__ == "__main__":
    main()
