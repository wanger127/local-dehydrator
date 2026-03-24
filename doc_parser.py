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

"""Text extractor: extract plain text from PDF/Word/TXT files"""

from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_text(file_path: str, max_chars: int = 15000) -> str:
    """Extract text content from a file

    Args:
        file_path: path to the file
        max_chars: max character limit

    Returns:
        extracted text content

    Raises:
        ValueError: unsupported file format
        FileNotFoundError: file does not exist
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported format: {ext}, supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if ext == ".pdf":
        return _extract_pdf(path, max_chars)
    elif ext == ".docx":
        return _extract_word(path, max_chars)
    else:
        return _extract_text_file(path, max_chars)


def _extract_pdf(path: Path, max_chars: int) -> str:
    """Extract text from PDF"""
    import pdfplumber

    text_parts = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)[:max_chars]


def _extract_word(path: Path, max_chars: int) -> str:
    """Extract text from Word document"""
    from docx import Document

    doc = Document(str(path))
    text_parts = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(text_parts)[:max_chars]


def _extract_text_file(path: Path, max_chars: int) -> str:
    """Extract content from plain text file"""
    return path.read_text(encoding="utf-8")[:max_chars]
