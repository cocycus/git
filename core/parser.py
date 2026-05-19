import re
from pathlib import Path

import fitz
from docx import Document


def parse_document(file_path: str) -> dict:
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return _parse_pdf(file_path)
    elif ext in (".docx", ".doc"):
        return _parse_docx(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {ext}")


def _parse_pdf(file_path: str) -> dict:
    doc = fitz.open(file_path)
    try:
        sections = []
        all_text = []
        tables = []

        for page_num, page in enumerate(doc, 1):
            text = page.get_text()
            all_text.append(text)

            blocks = page.get_text("blocks")
            for block in blocks:
                block_text = block[4].strip()
                if not block_text:
                    continue
                if _looks_like_heading(block_text):
                    sections.append({
                        "heading": block_text,
                        "content": "",
                        "page": page_num,
                    })
                elif sections:
                    sections[-1]["content"] += block_text + "\n"
                else:
                    sections.append({
                        "heading": "文档开头",
                        "content": block_text + "\n",
                        "page": page_num,
                    })

            tf = page.find_tables()
            for tab in tf.tables:
                rows = tab.extract()
                if rows and any(any(cell for cell in row) for row in rows):
                    tables.append(rows)

        raw_text = "\n".join(all_text)
        title = _guess_title(raw_text)

        return {
            "title": title,
            "file_type": "pdf",
            "page_count": len(doc),
            "sections": sections,
            "tables": tables,
            "raw_text": raw_text,
            "metadata": {"pages": len(doc)},
        }
    finally:
        doc.close()


def _parse_docx(file_path: str) -> dict:
    doc = Document(file_path)
    sections = []
    all_paragraphs = []
    tables = []
    current_section = None

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        all_paragraphs.append(text)

        is_heading = para.style.name.startswith("Heading") or _looks_like_heading(text)
        if is_heading:
            if current_section:
                sections.append(current_section)
            current_section = {"heading": text, "content": "", "page": 0}
        elif current_section:
            current_section["content"] += text + "\n"
        else:
            current_section = {"heading": "文档开头", "content": text + "\n", "page": 0}

    if current_section:
        sections.append(current_section)

    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append(rows)

    raw_text = "\n".join(all_paragraphs)
    title = _guess_title(raw_text)

    return {
        "title": title,
        "file_type": "docx",
        "page_count": 0,
        "sections": sections,
        "tables": tables,
        "raw_text": raw_text,
        "metadata": {},
    }


# ── helpers ──

_HEADING_PATTERNS = [
    r"^第[一二三四五六七八九十百\d]+[章节条]",
    r"^[一二三四五六七八九十]、",
    r"^（[一二三四五六七八九十]）",
    r"^\d+[\.、]",
    r"^(?:投标|招标|中标|项目|工程|合同|技术|商务|资格).{0,20}(?:要求|条件|须知|说明|标准|办法|方案|情况|内容|范围)",
]


def _looks_like_heading(text: str) -> bool:
    text = text.strip()
    if len(text) > 50:
        return False
    return any(re.match(pat, text) for pat in _HEADING_PATTERNS)


def _guess_title(raw_text: str) -> str:
    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
    for line in lines[:10]:
        if 5 <= len(line) <= 80:
            if any(kw in line for kw in ["招标", "采购", "项目"]):
                return line
    return lines[0][:80] if lines else "未知文档"
