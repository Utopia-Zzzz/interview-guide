"""PDF export using WeasyPrint (HTML → PDF)."""

import io

from weasyprint import HTML


async def export_to_pdf(html_content: str) -> bytes:
    """将 HTML 内容导出为 PDF 字节流."""
    buffer = io.BytesIO()
    HTML(string=html_content).write_pdf(buffer)
    return buffer.getvalue()
