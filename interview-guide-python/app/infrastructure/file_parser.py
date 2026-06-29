"""Document parsing via Apache Tika.

Supports PDF, DOCX, TXT, MD file types.
"""

import hashlib
import tempfile
from pathlib import Path

SUPPORTED_TYPES = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "text/plain": ".txt",
    "text/markdown": ".md",
}


async def parse_document(file_content: bytes, content_type: str) -> str:
    """使用 Apache Tika 解析文档内容."""
    from tika import parser as tika_parser

    if content_type not in SUPPORTED_TYPES:
        raise ValueError(f"Unsupported content type: {content_type}")

    suffix = SUPPORTED_TYPES[content_type]
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_content)
        tmp_path = tmp.name

    try:
        parsed = tika_parser.from_file(tmp_path)
        text = parsed.get("content", "")
        if text is None:
            text = ""
        return text.strip()
    finally:
        Path(tmp_path).unlink(missing_ok=True)


async def calculate_file_hash(file_content: bytes) -> str:
    """计算文件 SHA-256 哈希 (用于去重)."""
    return hashlib.sha256(file_content).hexdigest()
