"""End-to-end test with mock LLM engine."""

import asyncio
import json
import tempfile
from pathlib import Path

from extractor_engine import dehydrate, load_schema, _extract_field_keys, _fallback_parse
from llm_router import configure, get_config


def setup_module():
    configure(engine="mock")


def test_mock_dehydrate_uses_schema_fields():
    schema = load_schema()
    keys = _extract_field_keys(schema)
    result = asyncio.run(dehydrate("Sample document content.", "test.pdf", schema=schema))

    for key in keys:
        assert f"## {key}" in result, f"Missing field heading: {key}"


def test_mock_dehydrate_with_industry_schema():
    schema_path = Path(__file__).parent.parent / "schemas" / "tourism_planning.md"
    schema = load_schema(schema_path)
    result = asyncio.run(dehydrate("旅游规划文档内容。", "report.pdf", schema=schema))

    assert "## 核心目标" in result
    assert "## 落地路径" in result


def test_fallback_parse_extracts_fields():
    schema = load_schema()
    keys = _extract_field_keys(schema)
    md = "## 核心目标\n- 目标A\n- 目标B\n## 关键资源\n- 资源1\n## 约束条件\n- 无\n"
    data = _fallback_parse(md, "test_case", schema)

    assert data["name"] == "test_case"
    assert "核心目标" in data["fields"]
    assert len(data["fields"]["核心目标"]) == 2


def test_engine_is_mock():
    cfg = get_config()
    assert cfg["engine"] == "mock"


def test_concurrent_mock_extraction():
    """Test that concurrent extraction with mock engine works"""
    schema = load_schema()

    async def run_batch():
        tasks = [
            dehydrate(f"Document {i} content.", f"doc{i}.pdf", schema=schema)
            for i in range(5)
        ]
        return await asyncio.gather(*tasks)

    results = asyncio.run(run_batch())
    assert len(results) == 5
    for r in results:
        assert "##" in r  # All should have field headings
