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

"""Hybrid LLM Routing — local-first, privacy-aware

Three engine modes:
  local : Ollama on your machine. Data NEVER leaves your hard drive.
  api   : OpenAI-compatible cloud API. ⚠️ Documents sent to third-party servers.
  mock  : Fake responses for development/testing.

Configuration (priority high → low):
  1. CLI flag:  --engine local
  2. Env var:   LLM_ENGINE=local
  3. .env file
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

# ── Config loading ──────────────────────────────────────────

_config = {}


def _load_env():
    """Load config from .env file"""
    for env_path in [Path(__file__).parent / ".env"]:
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    val = val.strip().strip('"').strip("'")
                    if key.strip() not in os.environ:
                        os.environ[key.strip()] = val


_load_env()


def get_config() -> dict:
    """Get current LLM config"""
    if not _config:
        _config.update({
            "engine": os.environ.get("LLM_ENGINE", "local"),

            # Local (Ollama)
            "ollama_url": os.environ.get("OLLAMA_URL", "http://localhost:11434"),
            "ollama_model": os.environ.get("OLLAMA_MODEL",
                                           os.environ.get("LLM_MODEL", "qwen2.5")),

            # Cloud API (OpenAI-compatible)
            "api_key": os.environ.get("API_KEY",
                                      os.environ.get("OPENAI_API_KEY", "")),
            "api_base_url": os.environ.get("API_BASE_URL",
                                           os.environ.get("OPENAI_API_BASE", "")),
            "api_model_name": os.environ.get("API_MODEL_NAME",
                                             os.environ.get("LLM_MODEL", "")),
        })

    return _config


def configure(engine: str = None, model: str = None):
    """Set engine and model (called from CLI args)"""
    cfg = get_config()

    if engine:
        cfg["engine"] = engine
    if model:
        if cfg["engine"] == "local":
            cfg["ollama_model"] = model
        elif cfg["engine"] == "api":
            cfg["api_model_name"] = model


def is_cloud_mode() -> bool:
    """Whether currently using cloud API mode (data leaves your machine)"""
    return get_config()["engine"] == "api"


def _check_ollama_available(cfg: dict) -> bool:
    """Quick health check: can we reach local Ollama?"""
    try:
        from urllib.request import urlopen
        with urlopen(f"{cfg['ollama_url']}/api/tags", timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def get_engine_display() -> str:
    """Get display string for current engine, with privacy context"""
    cfg = get_config()
    engine = cfg["engine"]

    if engine == "local":
        model = cfg["ollama_model"]
        return f"🔒 本地模式 (Ollama: {model}) — 数据永远不出网"
    elif engine == "api":
        model = cfg["api_model_name"] or "default"
        base = cfg["api_base_url"] or "未配置"
        return f"☁️  云端 API ({model} @ {base})"
    elif engine == "mock":
        return "🧪 演示模式 (模拟响应，仅供测试)"
    else:
        return f"未知引擎: {engine}"


def print_cloud_warning():
    """Print privacy warning when using cloud API mode"""
    print(
        "\n"
        "  ╔══════════════════════════════════════════════════════════════╗\n"
        "  ║  ⚠️  CLOUD MODE — 文档内容将发送至第三方服务器               ║\n"
        "  ║                                                            ║\n"
        "  ║  当前模式下，您的文档原文会以 prompt 形式发送到云端 API。     ║\n"
        "  ║  如需数据不出网，请改用本地模式：                            ║\n"
        "  ║    python cli.py --engine local extract input/        ║\n"
        "  ╚══════════════════════════════════════════════════════════════╝\n"
    )


def auto_detect_engine():
    """Smart engine detection: try local Ollama → fallback to mock with warning"""
    cfg = get_config()

    if cfg["engine"] != "local":
        return  # User explicitly chose api or mock, respect that

    if _check_ollama_available(cfg):
        return  # Ollama is running, all good

    # Ollama not available — fallback to mock
    cfg["engine"] = "mock"
    print(
        "  ┌─────────────────────────────────────────────────────────┐\n"
        "  │  未检测到 Ollama — 自动切换为演示模式                    │\n"
        "  │                                                         │\n"
        "  │  如需真实 AI 提取，请安装 Ollama：                       │\n"
        "  │    1. 安装:     https://ollama.ai                       │\n"
        f"  │    2. 拉取模型: ollama pull {cfg['ollama_model']:<24}│\n"
        "  │    3. 启动:     ollama serve                            │\n"
        "  │                                                         │\n"
        "  │  或使用云端 API：                                        │\n"
        "  │    python cli.py --engine api extract input/             │\n"
        "  │    (⚠️  数据将发送到第三方服务器)                        │\n"
        "  └─────────────────────────────────────────────────────────┘\n"
    )


# ── Unified call entry ──────────────────────────────────────────

async def call_llm(prompt: str, max_retries: int = 2) -> str:
    """Call LLM, auto-routes based on engine mode

    Returns:
        model output text
    """
    cfg = get_config()
    engine = cfg["engine"]

    if engine == "mock":
        import random
        await asyncio.sleep(random.uniform(0.5, 0.9))
        return _mock_response(prompt)
    elif engine == "local":
        return await _call_ollama(prompt, cfg, max_retries)
    elif engine == "api":
        return await _call_api(prompt, cfg, max_retries)
    else:
        raise ValueError(
            f"Unsupported LLM_ENGINE: {engine}\n"
            f"Supported: local, api, mock"
        )


# ── Mode A: Local Ollama ────────────────────────────────────

async def _call_ollama(prompt: str, cfg: dict, max_retries: int) -> str:
    """Direct local Ollama call — data never leaves your machine"""
    model_name = cfg["ollama_model"]
    url = f"{cfg['ollama_url']}/api/generate"
    payload = json.dumps({
        "model": model_name,
        "prompt": prompt,
        "stream": False,
    }).encode("utf-8")

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            response = await asyncio.to_thread(_http_post, url, payload)
            data = json.loads(response)
            return data.get("response", "")
        except Exception as e:
            last_error = e
            if "Connection refused" in str(e) or "URLError" in str(e):
                raise RuntimeError(
                    f"Cannot connect to Ollama ({cfg['ollama_url']}).\n"
                    f"Please verify:\n"
                    f"  1) Ollama installed: https://ollama.ai\n"
                    f"  2) Service running: ollama serve\n"
                    f"  3) Model pulled: ollama pull {model_name}"
                )
            if attempt < max_retries:
                await asyncio.sleep(2 ** attempt)

    raise RuntimeError(f"Ollama call failed (retried {max_retries} times): {last_error}")


# ── Mode B: Cloud API (OpenAI-compatible) ──────────────────────────

async def _call_api(prompt: str, cfg: dict, max_retries: int) -> str:
    """Call OpenAI-compatible cloud API (DeepSeek/Kimi/Claude etc.)"""
    api_key = cfg["api_key"]
    base_url = cfg["api_base_url"]
    model_name = cfg["api_model_name"] or "default"

    if not base_url:
        raise RuntimeError(
            "Cloud API mode requires API_BASE_URL.\n"
            "Add to .env:\n"
            "  LLM_ENGINE=api\n"
            "  API_KEY=your-key\n"
            "  API_BASE_URL=https://api.deepseek.com/v1\n"
            "  API_MODEL_NAME=deepseek-chat"
        )

    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            response = await asyncio.to_thread(_http_post, url, payload, headers)
            data = json.loads(response)
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            last_error = e
            if "Connection refused" in str(e):
                raise RuntimeError(
                    f"Cannot connect to cloud API ({base_url}).\n"
                    f"Please check API_BASE_URL."
                )
            if attempt < max_retries:
                await asyncio.sleep(2 ** attempt)

    raise RuntimeError(f"Cloud API call failed (retried {max_retries} times): {last_error}")


# ── HTTP utility ──────────────────────────────────────────

def _http_post(url: str, data: bytes, headers: dict = None) -> str:
    """Simple HTTP POST without extra dependencies"""
    req = Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    with urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8")


# ── Mock ──────────────────────────────────────────────────

def _mock_response(prompt: str) -> str:
    """Mock response — parses schema field names from the prompt for realistic output"""
    if "JSON" in prompt or "json" in prompt or "convert" in prompt.lower():
        return '{"name": "Sample Project", "fields": {"Field A": ["Item 1", "Item 2"], "Field B": ["Item 3"]}, "summary": "Mock summary."}'
    if "patterns" in prompt or "tags" in prompt:
        return '{"patterns": ["resource:X + goal:Y -> approach:Z"], "tags": ["tag1", "tag2"]}'

    # Extract field names from the schema instructions embedded in the prompt
    import re
    fields = re.findall(r"^-\s+(.+?)[：:]\s*", prompt, re.MULTILINE)
    if not fields:
        fields = ["Field 1", "Field 2", "Field 3"]

    # Extract source name from prompt
    source_match = re.search(r"Source:\s*(.+)", prompt)
    source = source_match.group(1).strip() if source_match else "Sample Document"

    lines = [f"# {source}\n"]
    for i, field in enumerate(fields):
        lines.append(f"## {field}")
        lines.append(f"- [Mock] 该维度的提取内容示例 {i+1}a")
        lines.append(f"- [Mock] 该维度的提取内容示例 {i+1}b")
        lines.append("")

    return "\n".join(lines)
