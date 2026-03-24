"""Tests for hash-based checkpoint manifest."""

import tempfile
from pathlib import Path

# Import from cli.py
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from cli import _file_hash, _load_manifest, _save_manifest


def test_file_hash_deterministic(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("hello world")
    h1 = _file_hash(f)
    h2 = _file_hash(f)
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 hex length


def test_file_hash_different_content(tmp_path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("content A")
    f2.write_text("content B")
    assert _file_hash(f1) != _file_hash(f2)


def test_file_hash_same_content_different_name(tmp_path):
    f1 = tmp_path / "original.pdf"
    f2 = tmp_path / "renamed_v2.pdf"
    f1.write_bytes(b"same content")
    f2.write_bytes(b"same content")
    assert _file_hash(f1) == _file_hash(f2)


def test_manifest_roundtrip(tmp_path):
    manifest = {"abc123": "output1.md", "def456": "output2.md"}
    _save_manifest(tmp_path, manifest)
    loaded = _load_manifest(tmp_path)
    assert loaded == manifest


def test_manifest_empty_when_missing(tmp_path):
    loaded = _load_manifest(tmp_path)
    assert loaded == {}
