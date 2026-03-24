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

"""Core dehydration service: plain-text schema injection → Markdown-first output

The extraction schema is a plain .md or .txt file — human-readable, no parsing needed.
The file content is injected directly into the LLM system prompt as-is.
"""

import json
import re
from pathlib import Path

from llm_router import call_llm

PROMPTS_DIR = Path(__file__).parent / "prompts"
SCHEMA_PATH = Path(__file__).parent / "extraction_schema.md"
DEFAULT_VAULT_DIR = Path(__file__).parent / "vault_local"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "data" / "cases"

DEFAULT_SCHEMA_TEXT = """\
# 提取结构要求 — 通用商业分析

请严格按照以下维度提取信息，并必须将其作为输出结果的 Markdown 二级标题（##）：

- 核心目标：项目或案件试图达成的核心目的与愿景
- 关键资源：可调用的核心资产、人脉、技术、证据或独特优势
- 约束条件：预算、时间、法规、政策等限制因素
- 关键指标：衡量成功的量化标准与里程碑
- 执行策略：专家给出的破题思路、落地路径与核心方法论
"""


# ── Schema loading ──────────────────────────────────────

def load_schema(schema_path: Path = None) -> str:
    """Load extraction schema as raw text from .md or .txt file

    The file content is injected directly into the LLM prompt — no parsing.

    Returns:
        Raw text string of the schema file
    """
    path = schema_path or SCHEMA_PATH
    if not path.exists():
        return DEFAULT_SCHEMA_TEXT

    return path.read_text(encoding="utf-8")


def _extract_field_keys(schema_text: str) -> list[str]:
    """Extract field names from schema text for JSON encoding / fallback parsing

    Looks for lines matching "- FieldName：..." pattern (Chinese colon)
    or "- FieldName: ..." pattern (ASCII colon).
    """
    keys = []
    for line in schema_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            # Match "- Key：desc" or "- Key: desc"
            m = re.match(r"^-\s+(.+?)[：:]\s*", stripped)
            if m:
                keys.append(m.group(1).strip())
    return keys


# ── Core extraction (Markdown-first) ──────────────────────

async def dehydrate(text: str, source_name: str, schema: str = None) -> str:
    """Dehydrate raw text into structured Markdown via LLM

    The schema text is injected directly into the system prompt.

    Args:
        text: extracted raw text
        source_name: source filename
        schema: optional pre-loaded schema text string

    Returns:
        structured Markdown text
    """
    if schema is None:
        schema = load_schema()

    prompt_template = (PROMPTS_DIR / "dehydrate.md").read_text(encoding="utf-8")

    prompt = prompt_template.format(
        text=text,
        source_name=source_name,
        schema_instructions=schema,
    )
    return await call_llm(prompt)


# ── JSON encoding (optional advanced feature) ──────────────

async def encode_to_json(reviewed_text: str, case_name: str, schema: str = None) -> dict:
    """Encode reviewed Markdown into JSON (optional — for API/pipeline integration)

    Args:
        reviewed_text: human-reviewed Markdown text
        case_name: case name
        schema: optional pre-loaded schema text string

    Returns:
        JSON dict with dynamic fields from schema
    """
    if schema is None:
        schema = load_schema()

    field_keys = _extract_field_keys(schema)
    json_structure = {
        "name": "case name",
        "fields": {k: ["extracted items"] for k in field_keys},
    }

    prompt = f"""Please convert the following structured text to JSON format.
Output ONLY valid JSON, no other text or markdown code fences.

Text:
{reviewed_text}

Target JSON structure:
{json.dumps(json_structure, ensure_ascii=False, indent=2)}"""

    response = await call_llm(prompt)

    try:
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```\w*\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = _fallback_parse(reviewed_text, case_name, schema)

    if not data.get("name"):
        data["name"] = case_name

    return data


def save_case(case_data: dict, output_dir: str = None) -> str:
    """Save case JSON to file"""
    out = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)

    name = case_data.get("name", "unnamed")
    slug = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name).strip("_")
    file_path = out / f"{slug}.json"

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(case_data, f, ensure_ascii=False, indent=2)

    return str(file_path)


def _fallback_parse(text: str, case_name: str, schema: str = None) -> dict:
    """Fallback parser when LLM output cannot be parsed as JSON"""
    if schema is None:
        schema = load_schema()

    field_keys = _extract_field_keys(schema)
    data = {"name": case_name, "fields": {k: [] for k in field_keys}}

    current_section = None

    for line in text.split("\n"):
        line = line.strip()

        if line.startswith("#"):
            header = line.lstrip("#").strip()
            matched = False
            for k in field_keys:
                if k.lower() in header.lower() or header.lower() in k.lower():
                    current_section = k
                    matched = True
                    break
            if not matched:
                current_section = None
            continue

        if current_section and current_section in data["fields"]:
            if line.startswith("- ") or line.startswith("* "):
                item = line[2:].strip()
                if item:
                    data["fields"][current_section].append(item)
            elif line:
                data["fields"][current_section].append(line)

    return data
