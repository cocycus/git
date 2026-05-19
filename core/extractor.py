import re
from typing import Optional


def extract_key_info(doc: dict) -> dict:
    text = doc["raw_text"]
    tables = doc.get("tables", [])

    info = {
        "project_name": _extract_project_name(text),
        "bid_number": _extract_bid_number(text),
        "procurement_agency": _extract_agency(text),
        "bidder_qualifications": _extract_qualifications(text),
        "bid_deadline": _extract_deadline(text),
        "bid_opening": _extract_opening_time(text),
        "budget_amount": _extract_budget(text),
        "project_duration": _extract_duration(text),
        "payment_terms": _extract_payment(text),
        "evaluation_method": _extract_evaluation(text),
        "bid_bond": _extract_bid_bond(text),
        "performance_bond": _extract_performance_bond(text),
    }
    return info


def _search(text: str, patterns: list[str], group: int = 0) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            try:
                return m.group(group).strip()
            except IndexError:
                return m.group(0).strip()
    return None


def _extract_project_name(text: str) -> str:
    pats = [
        r"项目名称[：:]\s*(.+)",
        r"采购项目名称[：:]\s*(.+)",
        r"工程名称[：:]\s*(.+)",
        r"招标项目[：:]\s*(.+)",
        r"关于[「「]?(.{4,60}(?:项目|采购|工程|服务))",
    ]
    result = _search(text, pats, 1)
    return result or "未识别"


def _extract_bid_number(text: str) -> str:
    pats = [
        r"(?:招标|项目|采购).?编号[：:]\s*([\w\-]+)",
        r"(?:招标|项目|采购).?编号[：:]\s*([A-Za-z0-9\-]+)",
        r"标段?编号[：:]\s*([\w\-]+)",
        r"编号[：:]\s*([A-Z]{2,}[\d\-]+)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_agency(text: str) -> str:
    pats = [
        r"(?:招标人|采购人|招标单位|采购单位)[：:]\s*(.{2,40})",
        r"(?:招标代理|采购代理|代理机构)[：:]\s*(.{2,40})",
        r"受\s*(.{2,30})\s*(?:委托|的委托)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_qualifications(text: str) -> str:
    pats = [
        r"资质要求[：:]([\s\S]{1,300}?)(?:\n\s*\n|\n[一二三四五六七八九十\d]+[、\.])",
        r"投标人资格[要求条件][：:]?([\s\S]{1,300}?)(?:\n\s*\n|\n[一二三四五六七八九十\d]+[、\.])",
    ]
    result = _search(text, pats, 1)
    if result:
        return result.strip()[:500]
    lines = [l.strip() for l in text.split("\n") if "资质" in l or "资格" in l]
    return "; ".join(lines[:5])[:500] if lines else "未识别"


def _extract_deadline(text: str) -> str:
    pats = [
        r"投标截止(?:时间|日期)[：:]\s*(.+)",
        r"(?:投标|递交)截止(?:时间|日期)[：:]\s*(.+)",
        r"投标文件(?:递交|提交)截止(?:时间|日期)[：:]\s*(.+)",
        r"(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日\s*\d{1,2}[：:]\d{2}).*?(?:截止|前)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_opening_time(text: str) -> str:
    pats = [
        r"开标时间[：:]\s*(.+)",
        r"开标日期[：:]\s*(.+)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_budget(text: str) -> str:
    pats = [
        r"(?:预算金额|采购预算|最高限价|控制价|项目总投资)[：:]\s*(.+)",
        r"(?:预算|限价|控制价)[：:]\s*(\d[\d,.]*\s*万?\s*元?)",
        r"(\d[\d,.]*\s*万?\s*元)\s*(?:人民币)?.*(?:预算|限价|控制)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_duration(text: str) -> str:
    pats = [
        r"(?:工期|服务期|合同履行期限|供货期|建设工期)[：:]\s*(.+)",
        r"(?:工期|服务期)[：:]\s*(\d+\s*(?:日历天|个月|日|天|年))",
        r"(\d+\s*(?:日历天|个?月)).*?(?:完成|竣工|交付|验收)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_payment(text: str) -> str:
    pats = [
        r"付款方式[：:]([\s\S]{1,300}?)(?:\n\s*\n|\n[一二三四五六七八九十\d]+[、\.])",
        r"(?:支付|付款|结算).*?方式[：:]?\s*(.{10,200})",
    ]
    result = _search(text, pats, 1)
    if result:
        return result.strip()[:400]
    lines = [l.strip() for l in text.split("\n") if any(kw in l for kw in ["付款", "支付", "结算", "预付款"])]
    return "; ".join(lines[:3])[:400] if lines else "未识别"


def _extract_evaluation(text: str) -> str:
    pats = [
        r"评标(?:办法|方法|方式)[：:]\s*(.+)",
        r"(?:采用|按照).{0,10}(综合评分|最低评标价|经评审的最低投标价|性价比).{0,10}(?:法|方法|方式)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_bid_bond(text: str) -> str:
    pats = [
        r"投标(?:保证金|担保)(?:金额)?[：:]\s*(.+)",
        r"投标保证金[：:]\s*(\d[\d,.]*\s*万?\s*元?)",
    ]
    return _search(text, pats, 1) or "未识别"


def _extract_performance_bond(text: str) -> str:
    pats = [
        r"履约(?:保证金|担保)(?:金额)?[：:]\s*(.+)",
        r"(?:履约保证金|履约担保).{0,5}(\d+%|\d[\d,.]*\s*万?\s*元?)",
    ]
    return _search(text, pats, 1) or "未识别"
