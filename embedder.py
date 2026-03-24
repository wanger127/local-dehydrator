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

"""Local offline vectorization engine — chunking + embedding + FAISS vector search

All operations run 100% locally. No cloud embedding APIs are ever called.
Supported embedding backends:
- ollama  : via local Ollama /api/embeddings endpoint (recommended, lightweight)
- sbert   : sentence-transformers offline model (requires torch, heavier but fully offline)

Vector storage uses FAISS (Facebook AI Similarity Search), persisted to local disk.
"""

import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

# ── Config ──────────────────────────────────────────────

VECTOR_STORE_DIR = Path(__file__).parent / "vector_store"

_embedding_config = {}


def get_embedding_config() -> dict:
    """Get embedding config (always local)"""
    if not _embedding_config:
        _embedding_config.update({
            "provider": os.environ.get("EMBEDDING_PROVIDER", "ollama"),
            "model": os.environ.get("EMBEDDING_MODEL", "nomic-embed-text"),
            "ollama_url": os.environ.get("OLLAMA_URL", "http://localhost:11434"),
        })
    return _embedding_config


# ── Text chunking ──────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split long text into vectorizable chunks

    Splits by paragraph first, then force-splits paragraphs exceeding chunk_size.
    All operations are purely local with no network calls.

    Args:
        text: raw text
        chunk_size: max characters per chunk
        overlap: overlap characters between adjacent chunks

    Returns:
        list of text segments
    """
    if not text or not text.strip():
        return []

    paragraphs = re.split(r"\n{2,}", text.strip())
    chunks = []
    current_chunk = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current_chunk) + len(para) + 1 <= chunk_size:
            current_chunk = (current_chunk + "\n" + para).strip()
        else:
            if current_chunk:
                chunks.append(current_chunk)

            if len(para) > chunk_size:
                for i in range(0, len(para), chunk_size - overlap):
                    segment = para[i:i + chunk_size]
                    if segment.strip():
                        chunks.append(segment.strip())
                current_chunk = ""
            else:
                current_chunk = para

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


# ── Local embedding ──────────────────────────────────────

def embed_texts(texts: list[str]):
    """Vectorize text list (100% local execution)

    Selects Ollama or sentence-transformers backend based on config.
    Never calls any cloud embedding API.

    Args:
        texts: list of text strings

    Returns:
        numpy array, shape=(len(texts), embedding_dim)
    """
    import numpy as np

    if not texts:
        return np.array([])

    cfg = get_embedding_config()
    provider = cfg["provider"]

    if provider == "ollama":
        return _embed_ollama(texts, cfg)
    elif provider == "sbert":
        return _embed_sbert(texts, cfg)
    else:
        raise ValueError(
            f"Unsupported EMBEDDING_PROVIDER: {provider}\n"
            f"Only local backends supported: ollama, sbert\n"
            f"Cloud embedding APIs (e.g. OpenAI text-embedding-3) are not allowed."
        )


def _embed_ollama(texts: list[str], cfg: dict):
    """Get embeddings via local Ollama (data stays on your machine)"""
    import numpy as np

    url = f"{cfg['ollama_url']}/api/embeddings"
    model = cfg["model"]
    embeddings = []

    for text in texts:
        payload = json.dumps({
            "model": model,
            "prompt": text,
        }).encode("utf-8")

        try:
            req = Request(url, data=payload, method="POST")
            req.add_header("Content-Type", "application/json")
            with urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                embeddings.append(data["embedding"])
        except Exception as e:
            if "Connection refused" in str(e):
                raise RuntimeError(
                    f"Cannot connect to Ollama ({cfg['ollama_url']}).\n"
                    f"Please verify:\n"
                    f"  1) Ollama installed and running: ollama serve\n"
                    f"  2) Embedding model pulled: ollama pull {model}\n"
                    f"Recommended model: nomic-embed-text (768-dim, ~274MB)"
                )
            raise

    return np.array(embeddings, dtype=np.float32)


def _embed_sbert(texts: list[str], cfg: dict):
    """Get embeddings via sentence-transformers (fully offline)"""
    import numpy as np

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise RuntimeError(
            "Using sbert backend requires sentence-transformers:\n"
            "  pip install sentence-transformers\n"
            "Note: requires PyTorch (~2GB download).\n"
            "Recommended: use EMBEDDING_PROVIDER=ollama for a lighter setup."
        )

    model_name = cfg["model"] or "paraphrase-multilingual-MiniLM-L12-v2"
    model = SentenceTransformer(model_name)
    embeddings = model.encode(texts, show_progress_bar=False)
    return np.array(embeddings, dtype=np.float32)


# ── FAISS vector store ──────────────────────────────────────

class LocalVectorStore:
    """Local FAISS vector store

    All data persisted on local disk. Never uploaded to any cloud service.
    """

    def __init__(self, store_name: str = "default"):
        self.store_dir = VECTOR_STORE_DIR / store_name
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.index = None
        self.texts = []
        self.metadata = []
        self._index_path = self.store_dir / "index.faiss"
        self._meta_path = self.store_dir / "metadata.json"

    def add(self, texts: list[str], metadatas: list[dict] = None):
        """Add texts to vector store (auto-vectorized locally)"""
        import faiss

        if not texts:
            return

        embeddings = embed_texts(texts)
        dim = embeddings.shape[1]

        if self.index is None:
            self.index = faiss.IndexFlatIP(dim)

        faiss.normalize_L2(embeddings)
        self.index.add(embeddings)

        self.texts.extend(texts)
        if metadatas:
            self.metadata.extend(metadatas)
        else:
            self.metadata.extend([{}] * len(texts))

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """Search for most similar text segments"""
        import faiss

        if self.index is None or self.index.ntotal == 0:
            return []

        query_emb = embed_texts([query])
        faiss.normalize_L2(query_emb)

        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query_emb, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < len(self.texts):
                results.append({
                    "text": self.texts[idx],
                    "score": float(score),
                    "metadata": self.metadata[idx] if idx < len(self.metadata) else {},
                })
        return results

    def save(self):
        """Persist vector store to local disk"""
        import faiss

        if self.index is not None:
            faiss.write_index(self.index, str(self._index_path))
        with open(self._meta_path, "w", encoding="utf-8") as f:
            json.dump({"texts": self.texts, "metadata": self.metadata},
                      f, ensure_ascii=False)

    def load(self) -> bool:
        """Load vector store from local disk"""
        import faiss

        if self._index_path.exists() and self._meta_path.exists():
            self.index = faiss.read_index(str(self._index_path))
            with open(self._meta_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.texts = data.get("texts", [])
                self.metadata = data.get("metadata", [])
            return True
        return False

    def clear(self):
        """Clear vector store"""
        self.index = None
        self.texts = []
        self.metadata = []
        if self._index_path.exists():
            self._index_path.unlink()
        if self._meta_path.exists():
            self._meta_path.unlink()

    @property
    def count(self) -> int:
        """Number of stored vectors"""
        return self.index.ntotal if self.index else 0
