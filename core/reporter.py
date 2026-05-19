import io
from typing import Optional
from datetime import datetime

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

SEV_LABEL = {"high": "高风险", "medium": "中风险", "low": "低风险"}
SEV_CLASS = {"high": "risk-high", "medium": "risk-medium", "low": "risk-low"}

FIELD_LABELS = {
    "project_name": "项目名称",
    "bid_number": "招标编号",
    "procurement_agency": "招标人/代理机构",
    "bidder_qualifications": "资质要求",
    "bid_deadline": "投标截止时间",
    "bid_opening": "开标时间",
    "budget_amount": "预算金额/控制价",
    "project_duration": "工期/服务期",
    "payment_terms": "付款方式",
    "evaluation_method": "评标办法",
    "bid_bond": "投标保证金",
    "performance_bond": "履约保证金",
}


def generate_report(doc: dict, info: dict, risks: list, report_id: str = "") -> str:
    return _HTML_TEMPLATE.format(
        title=doc.get("title", "未知"),
        file_type=doc.get("file_type", "").upper(),
        page_count=doc.get("page_count", "N/A"),
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        info_rows=_build_info_rows(info),
        risk_summary=_build_risk_summary(risks),
        risk_cards=_build_risk_cards(risks),
    )


def _count_severity(risks: list, level: str) -> int:
    return sum(1 for r in risks if r["severity"] == level)


def _build_info_rows(info: dict) -> str:
    rows = ""
    for key, label in FIELD_LABELS.items():
        val = _esc(info.get(key, "未识别"))
        rows += f"<tr><td class='info-label'>{label}</td><td class='info-value'>{val}</td></tr>"
    return rows


def _build_risk_summary(risks: list) -> str:
    if not risks:
        return ""
    return (
        f'<div class="risk-summary">'
        f'<span class="sum-high">高风险：{_count_severity(risks, "high")}</span>'
        f'<span class="sum-medium">中风险：{_count_severity(risks, "medium")}</span>'
        f'<span class="sum-low">低风险：{_count_severity(risks, "low")}</span>'
        f'</div>'
    )


def _build_risk_cards(risks: list) -> str:
    if not risks:
        return '<div class="empty-state"><p>未检测到明显风险项</p></div>'

    cards = ""
    for r in risks:
        matches_html = ""
        for m in r.get("matches", [])[:3]:
            matches_html += (
                f'<div class="match-item">'
                f'<span class="match-kw">「{_esc(m["keyword"])}」</span>'
                f'<span class="match-ctx">{_esc(m["context"])}</span>'
                f'</div>'
            )

        cards += (
            f'<div class="risk-card {SEV_CLASS.get(r["severity"], "")}">'
            f'<div class="risk-header">'
            f'<span class="risk-severity">{SEV_LABEL.get(r["severity"], r["severity"])}</span>'
            f'<span class="risk-category">[{r.get("category", "")}]</span>'
            f'<span class="risk-name">{_esc(r["name"])}</span>'
            f'<span class="risk-count">命中 {r["match_count"]} 处</span>'
            f'</div>'
            f'<div class="risk-body">'
            f'<div class="risk-desc">{_esc(r.get("description", ""))}</div>'
            f'<div class="risk-suggestion"><strong>建议：</strong>{_esc(r.get("suggestion", ""))}</div>'
            f'{matches_html}'
            f'</div>'
            f'</div>'
        )
    return cards


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


_HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, "Microsoft YaHei", sans-serif; color: #1a1a2e; background: #fff; padding: 32px 40px; max-width: 900px; margin: 0 auto; }}
h1 {{ font-size: 22px; border-bottom: 2px solid #1a56db; padding-bottom: 10px; margin-bottom: 6px; }}
h2 {{ font-size: 17px; margin: 28px 0 12px; color: #1a56db; }}
.subtitle {{ color: #666; font-size: 13px; margin-bottom: 24px; }}

.info-table {{ width: 100%; border-collapse: collapse; margin: 12px 0; }}
.info-table td {{ padding: 8px 12px; border: 1px solid #e5e7eb; font-size: 14px; }}
.info-label {{ background: #f3f4f6; width: 130px; font-weight: 600; color: #374151; white-space: nowrap; }}
.info-value {{ color: #1f2937; }}

.risk-card {{ border: 1px solid #e5e7eb; border-radius: 6px; padding: 12px 16px; margin: 10px 0; border-left: 4px solid #9ca3af; }}
.risk-card.risk-high {{ border-left-color: #dc2626; background: #fef2f2; }}
.risk-card.risk-medium {{ border-left-color: #f59e0b; background: #fffbeb; }}
.risk-card.risk-low {{ border-left-color: #22c55e; background: #f0fdf4; }}
.risk-header {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
.risk-severity {{ font-weight: 700; font-size: 13px; }}
.risk-category {{ color: #6b7280; font-size: 12px; }}
.risk-name {{ font-weight: 600; font-size: 14px; }}
.risk-count {{ font-size: 12px; color: #9ca3af; margin-left: auto; }}
.risk-body {{ margin-top: 8px; font-size: 13px; }}
.risk-desc {{ color: #374151; margin-bottom: 4px; }}
.risk-suggestion {{ color: #1a56db; font-size: 13px; }}
.match-item {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 3px; padding: 4px 8px; margin-top: 4px; font-size: 12px; display: flex; gap: 6px; }}
.match-kw {{ color: #dc2626; font-weight: 600; white-space: nowrap; }}
.match-ctx {{ color: #6b7280; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

.risk-summary {{ display: flex; gap: 20px; margin: 8px 0 16px; }}
.risk-summary span {{ padding: 4px 12px; border-radius: 12px; font-size: 14px; font-weight: 600; }}
.sum-high {{ background: #fecaca; color: #991b1b; }}
.sum-medium {{ background: #fde68a; color: #92400e; }}
.sum-low {{ background: #bbf7d0; color: #166534; }}

.empty-state {{ text-align: center; color: #9ca3af; padding: 32px; }}

@media print {{
  body {{ padding: 12px 20px; }}
  .risk-card {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<h1>招标文件风险分析报告</h1>
<p class="subtitle">
    文件：{title} ｜
    类型：{file_type} ｜
    页数：{page_count} ｜
    生成时间：{generated_at}
</p>

<h2>一、关键信息提取</h2>
<table class="info-table">{info_rows}</table>

<h2>二、风险评估</h2>
{risk_summary}
{risk_cards}

<p style="margin-top: 32px; color: #9ca3af; font-size: 11px; text-align: center;">
    本报告由「招标文件风险分析工具」自动生成，仅供参考，不构成法律建议。
</p>
</body>
</html>'''


# ── Word 文档导出 ──

def generate_docx(doc: dict, info: dict, risks: list) -> io.BytesIO:
    d = Document()

    # 页面设置
    section = d.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)

    # 标题
    h = d.add_heading("招标文件风险分析报告", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 文件信息
    meta = d.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta.add_run(
        f"文件：{doc.get('title', '未知')}  |  "
        f"类型：{doc.get('file_type', '').upper()}  |  "
        f"页数：{doc.get('page_count', 'N/A')}  |  "
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    # 关键信息
    d.add_heading("一、关键信息提取", level=1)
    table = d.add_table(rows=len(FIELD_LABELS) + 1, cols=2, style="Table Grid")
    table.autofit = True
    _set_cell(table.rows[0].cells[0], "字段", bold=True, shading="D9E2F3")
    _set_cell(table.rows[0].cells[1], "内容", bold=True, shading="D9E2F3")
    for i, (key, label) in enumerate(FIELD_LABELS.items(), 1):
        _set_cell(table.rows[i].cells[0], label, bold=True, shading="F2F2F2")
        _set_cell(table.rows[i].cells[1], info.get(key, "未识别"))

    # 风险评估
    d.add_heading("二、风险评估", level=1)

    high_c = _count_severity(risks, "high")
    med_c = _count_severity(risks, "medium")
    low_c = _count_severity(risks, "low")
    summary = d.add_paragraph()
    summary_run = summary.add_run(f"高风险：{high_c}    中风险：{med_c}    低风险：{low_c}")
    summary_run.font.size = Pt(11)
    summary_run.font.bold = True

    if not risks:
        d.add_paragraph("未检测到明显风险项").italic = True
    else:
        for r in risks:
            sev_text = SEV_LABEL.get(r["severity"], r["severity"])
            sev_color = {"high": RGBColor(0xDC, 0x26, 0x26), "medium": RGBColor(0xF5, 0x9E, 0x0B), "low": RGBColor(0x22, 0xC5, 0x5E)}.get(r["severity"], RGBColor(0, 0, 0))

            item = d.add_paragraph()
            item.style = "List Bullet"
            sev_run = item.add_run(f"[{sev_text}] ")
            sev_run.bold = True
            sev_run.font.color.rgb = sev_color
            name_run = item.add_run(f"{r['name']}  [{r.get('category', '')}]  (命中 {r['match_count']} 处)")
            name_run.bold = True

            if r.get("description"):
                desc = d.add_paragraph(r["description"])
                desc.paragraph_format.left_indent = Inches(0.5)
                desc.runs[0].font.size = Pt(10) if desc.runs else None

            if r.get("suggestion"):
                sug = d.add_paragraph(f"建议：{r['suggestion']}")
                sug.paragraph_format.left_indent = Inches(0.5)
                sug.runs[0].font.color.rgb = RGBColor(0x1A, 0x56, 0xDB) if sug.runs else None
                sug.runs[0].font.size = Pt(10) if sug.runs else None

    # 页脚声明
    d.add_paragraph("")
    disclaimer = d.add_paragraph("本报告由「招标文件风险分析工具」自动生成，仅供参考，不构成法律建议。")
    disclaimer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    disclaimer.runs[0].font.size = Pt(8)
    disclaimer.runs[0].font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    buf = io.BytesIO()
    d.save(buf)
    buf.seek(0)
    return buf


def _set_cell(cell, text: str, bold: bool = False, shading: Optional[str] = None):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(text)
    run.font.size = Pt(10)
    run.bold = bold
    if shading:
        shading_elm = cell._element.get_or_add_tcPr()
        shd = shading_elm.makeelement(qn("w:shd"), {
            qn("w:val"): "clear",
            qn("w:color"): "auto",
            qn("w:fill"): shading,
        })
        shading_elm.insert(0, shd)

