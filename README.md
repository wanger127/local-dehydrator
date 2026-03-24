# Local-Dehydrator

**🇨🇳 [中文说明](README_CN.md)** | 🇺🇸 English

![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)
![Privacy](https://img.shields.io/badge/Privacy-100%25_Local-success)
![Python](https://img.shields.io/badge/Python-3.9+-blue)

> **Stop feeding big tech. Dehydrate your local knowledge for your OWN AI.**

Batch-extract structured knowledge from 1000+ PDFs into AI-ready Markdown. 100% local processing. Zero data leaks.

![demo](docs/demo.gif)

---

## What Problem Does It Solve?

In legal, tourism, and consulting industries, we sit on mountains of case PDFs. Uploading them directly to ChatGPT/Claude has three fatal flaws: **too expensive (token waste), too slow (no batch), too risky (data leaks)**.

Local-Dehydrator is a "local pre-processing" engine. Three steps to turn your documents into high-octane AI fuel:

```
1. Dehydrate  →  Distill 100-page PDFs into 2-page structured Markdown
2. Sanitize   →  Regex-based PII redaction (names, amounts, case numbers)
3. Feed       →  Serve minimal, high-density "kibble" to Claude Code, Cursor, or your private RAG
```

---

## Head-to-Head Comparison

| Dimension | Upload to ChatGPT / Claude | Local-Dehydrator |
|-----------|---------------------------|------------------|
| **Volume** | 1-5 files at a time, manual | **1000+ PDFs, fully automated overnight** |
| **Data Privacy** | Uploaded to US servers | **Data never leaves your machine** |
| **Token Cost** | 100% (including noise) | **95% reduction (core logic only)** |
| **Output Consistency** | Random formatting | **Schema-driven, perfectly aligned** |
| **Safe Export** | None | **Built-in PII redaction, tiered release** |

**Core value: Data sovereignty + Industrial throughput + Three-tier data isolation.**

---

## Three Core Capabilities

### 1. Industrial Batch Processing + Mission Report

```
Extracting: 100%|████████████████████████████| 247/247 [12:36, 00:03/file]

  ┌──────────────────────────────────────────────────────────────┐
  │DEHYDRATION COMPLETE                                          │
  ├──────────────────────────────────────────────────────────────┤
  │  Total files................. 300  (input queue)             │
  │  Extracted................... 247  (-> vault_local/)         │
  │  Skipped (cached)............ 50  (saved ~$0.40 in tokens)  │
  │  Failed...................... 3  (check dehydrator.log)      │
  │  Elapsed..................... 12m 36s  (avg 0.15s/file)      │
  │  Engine: 🔒 Local mode (Ollama: qwen2.5)                    │
  ├──────────────────────────────────────────────────────────────┤
  │  Field Coverage                                              │
  ├──────────────────────────────────────────────────────────────┤
  │  Core Goals  ██████████ 247/247 (100%)                       │
  │  Resources   █████████░ 221/247 (89%)                        │
  │  Constraints ████████░░ 198/247 (80%)                        │
  └──────────────────────────────────────────────────────────────┘
```

SHA-256 content-based checkpointing (detects duplicates even after rename), `--concurrency 4` parallel extraction, precise error logging for 10,000+ file runs.

### 2. Plain-Text Schema — Define Extraction Like Writing Notes

```markdown
# Extraction Schema — Legal Litigation Analysis

Extract information strictly along these dimensions as ## headings:

- Case Facts: Core facts and key timeline of the case...
- Dispute Focus: Central disagreements and legal issues...
- Evidence Chain: Key evidence and its probative hierarchy...
```

**5 built-in industry templates**: Legal Litigation · Tourism Planning · Business Consulting · Media Content · Due Diligence.

Copy any `.md` file, edit a few lines in plain language, and instantly adapt to your vertical.

### 3. Dual-Track Data: Vault + Clean Room

```
Docs → extract → vault_local/     (🔒 Vault: full-fidelity, real amounts/case numbers)
                       ↓
              sanitize-md          (safe export)
                       ↓
              vault_sanitized/     (☁️ Clean Room: PII-redacted, safe for cloud models)
```

**The vault is never contaminated.** Sanitization is a separate "safe export" operation.

---

## Quick Start

```bash
git clone https://github.com/wanger127/local-dehydrator.git
cd local-dehydrator
pip install -r requirements.txt
```

### 30-Second Demo (No LLM Required)

```bash
# Mock engine + 8 concurrent workers, progress bar fills up in seconds
python cli.py extract input/ --demo
```

### Production Use (Local LLM, Zero Data Leaks)

```bash
# 1. Install Ollama: https://ollama.ai
# 2. Pull a model
ollama pull qwen2.5

# 3. Extract (auto-detects Ollama, falls back to mock if unavailable)
python cli.py extract input/

# Use an industry schema
python cli.py extract input/ --schema schemas/legal_litigation.md

# Preview without executing (prints schema tree + file list)
python cli.py extract input/ --dry-run

# Extract + inline PII redaction (vault + clean room in one step)
python cli.py extract input/ --sanitize

# Force re-extract (ignore SHA-256 checkpoint)
python cli.py extract input/ --force

# Parallel extraction (great for cloud API mode)
python cli.py --engine api extract input/ --concurrency 4
```

### Cloud API (When You Need Top-Tier Reasoning)

```bash
# ⚠️ Document content WILL be sent to third-party servers
cp .env.example .env   # Edit .env with your API_KEY and API_BASE_URL
python cli.py --engine api extract input/
```

### Safe Export & RAG Indexing

```bash
# Vault → PII-redacted clean room (safe for cloud)
python cli.py sanitize-md

# [Optional] Markdown → JSON (for API/RAG pipelines)
python cli.py encode vault_local/

# [Optional] Build local FAISS vector index (requires: pip install numpy faiss-cpu)
python cli.py build-index
```

### Industry Schema Templates

| Schema | Domain | Extraction Dimensions |
|--------|--------|----------------------|
| `schemas/legal_litigation.md` | Legal | Case Facts / Dispute Focus / Evidence Chain / Judicial Logic / Winning Strategy |
| `schemas/tourism_planning.md` | Tourism | Core Goals / Existing Resources / Constraints / Spatial Strategy / Implementation Path |
| `schemas/consulting_report.md` | Consulting | Pain Points / Competition / Business Model / Strategic Advice / Risk Matrix |
| `schemas/media_content.md` | Media | Headline Hooks / Emotional Triggers / Core Arguments / Quotable Lines / Monetization |
| `schemas/due_diligence.md` | Investment | Target Overview / Financial Health / Growth Drivers / Compliance Risks / Conclusion |

> Copy any `.md` template, edit a few lines, and adapt to your vertical.

---

## PII Redaction (Regex Engine)

| Pattern | Target | Replacement |
|---------|--------|-------------|
| Phone | China mobile 1xx-xxxx-xxxx | `[PHONE_REDACTED]` |
| ID Card | 18-digit citizen ID | `[ID_REDACTED]` |
| Bank Card | 16-19 digit card numbers | `[BANK_CARD_REDACTED]` |
| Email | email@domain.com | `[EMAIL_REDACTED]` |
| Amounts | ￥/万/亿/元 patterns | `[AMOUNT_REDACTED]` |
| Case No. | Court case numbers | `[CASE_NO_REDACTED]` |

> **Note:** The OSS version uses pure regex matching. It cannot detect names, company names, or other entities requiring contextual understanding. Need enterprise-grade NER? → See Pro version below.

---

## Project Structure

```
local-dehydrator/
├── cli.py                  # CLI entry point (with mission report)
├── extractor_engine.py     # Core extraction engine (plain-text schema injection)
├── llm_router.py           # Dual-engine LLM router (privacy-aware)
├── doc_parser.py           # Multi-format document parser (PDF/Word/TXT)
├── md_sanitizer.py         # Markdown PII regex redaction engine
├── embedder.py             # Local vector engine (FAISS, for build-index)
├── extraction_schema.md    # Default extraction schema (plain text)
├── schemas/                # Industry schema templates (.md)
├── prompts/                # LLM prompt templates
├── tests/                  # Test suite (22 tests passing)
├── input/             # ← Drop your documents here
├── vault_local/            # 🔒 Vault (full-fidelity extraction results)
├── vault_sanitized/        # ☁️ Clean Room (PII-redacted, safe for cloud)
└── dehydrator.log          # Error log (failed files only)
```

---

## 🎁 Tired of Command Lines? Meet Local-Dehydrator Pro

Built for lawyers, consultants, and non-tech experts.

| Capability | OSS (this repo) | Pro |
|------------|----------------|-----|
| Batch extraction | ✅ CLI | ✅ **Zero-Code drag & drop GUI** |
| PII redaction | Regex | **Enterprise NER** (names, orgs, financials) |
| Industry schemas | 5 templates | **20+ deep templates** (Legal/Finance/Consulting) |
| Deployment | Local Python | **One-click install, ready out of the box** |

> **Zero-Code GUI** — Drag and drop interface. No Python, no terminal, just results.
>
> **Apply for Pro Beta / Industry Partnership:**
> 👉 [Fill out the Waitlist Form](https://jsj.top/f/EBtfLs)
> *We prioritize partners with clear project backgrounds and strong business fit.*

---

## 🏨 Looking for High-Stake Deliverables? Tourism Master AI

If you are handling large-scale tourism planning, "Dehydration" is only the first step. Our flagship solution offers:

- **Zero Financial Hallucination** — A dedicated dynamic actuarial engine for IRR/NPV calculations. Stop asking LLMs to do math. Our engine uses standard DCF models validated by professional actuaries.
- **Consulting-Grade Deliverables** — Automatically generate 4 distinct, McKinsey-style PDF reports tailored for investors and government stakeholders.
- **Industry Logic Vault** — Leverage our proprietary library of 5,000+ top-tier cases to guide your spatial and strategic storytelling.

> 👉 [Request a Private Demo / Strategic Consulting](https://jsj.top/f/EBtfLs)

---

## Contact

| Channel | Info |
|---------|------|
| Email | dmxm393@gmail.com |
| WhatsApp | +8613717953935 |
| WeChat | hooo_fox |
| Waitlist | [Pro Beta Application](https://jsj.top/f/EBtfLs) |
| GitHub | [Issue #1](https://github.com/wanger127/local-dehydrator/issues/1) |

## Contributing

Contributions welcome! We especially appreciate:
- New industry schema templates (PRs to the `schemas/` directory)
- New document format support
- Bug fixes and performance improvements

## License

**AGPL-3.0** — If you use this engine to provide SaaS services, you must open-source your entire backend. For commercial closed-source licensing, please contact us.

---

**If this project helped you, please give it a Star ⭐ — it keeps us going!**
