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

# 文本类 content-type 集合，用于判断是否需要编码检测转换
_TEXT_CONTENT_TYPES = {"text/plain", "text/markdown"}


def _normalize_text_bytes(file_content: bytes) -> bytes:
    """检测文本文件编码，非 UTF-8 时转换为 UTF-8，确保 Tika 能正确识别."""
    from charset_normalizer import detect

    result = detect(file_content)
    encoding = result.get("encoding") if result else None
    confidence = result.get("confidence") if result else 0
    if encoding and encoding.upper() not in ("UTF-8", "ASCII") and confidence >= 0.9:
        try:
            return file_content.decode(encoding).encode("utf-8")
        except (UnicodeDecodeError, LookupError):
            pass
    return file_content


def _parse_file_sync(file_content: bytes, content_type: str) -> str:
    """同步解析文档内容（供同步和异步调用方复用）."""
    from tika import parser as tika_parser

    if content_type not in SUPPORTED_TYPES:
        raise ValueError(f"Unsupported content type: {content_type}")

    # 文本文件检测编码并转为 UTF-8，避免 Tika 识别为 octet-stream 返回空
    if content_type in _TEXT_CONTENT_TYPES:
        file_content = _normalize_text_bytes(file_content)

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


async def parse_document(file_content: bytes, content_type: str) -> str:
    """使用 Apache Tika 解析文档内容."""
    import asyncio
    return await asyncio.to_thread(_parse_file_sync, file_content, content_type)


async def calculate_file_hash(file_content: bytes) -> str:
    """计算文件 SHA-256 哈希 (用于去重)."""
    return hashlib.sha256(file_content).hexdigest()
