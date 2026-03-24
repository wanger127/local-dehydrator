"""Tests for schema loading and field extraction."""

from pathlib import Path
from extractor_engine import load_schema, _extract_field_keys

SCHEMAS_DIR = Path(__file__).parent.parent / "schemas"


def test_load_default_schema():
    schema = load_schema()
    assert isinstance(schema, str)
    assert "核心目标" in schema


def test_load_nonexistent_returns_fallback():
    schema = load_schema(Path("/nonexistent/path.md"))
    assert "核心目标" in schema
    assert "关键资源" in schema


def test_extract_field_keys_from_default():
    schema = load_schema()
    keys = _extract_field_keys(schema)
    assert len(keys) == 5
    assert "核心目标" in keys
    assert "执行策略" in keys


def test_all_industry_schemas_load():
    for md_file in sorted(SCHEMAS_DIR.glob("*.md")):
        schema = load_schema(md_file)
        keys = _extract_field_keys(schema)
        assert len(keys) == 5, f"{md_file.name} should have 5 fields, got {len(keys)}"


def test_tourism_schema_fields():
    schema = load_schema(SCHEMAS_DIR / "tourism_planning.md")
    keys = _extract_field_keys(schema)
    assert keys == ["核心目标", "本底资源", "客观约束", "空间策略", "落地路径"]


def test_legal_schema_fields():
    schema = load_schema(SCHEMAS_DIR / "legal_litigation.md")
    keys = _extract_field_keys(schema)
    assert keys == ["案件事实", "争议焦点", "证据链条", "裁判逻辑", "胜诉策略"]
