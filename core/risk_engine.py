import json
import re
import uuid


class RiskEngine:
    def __init__(self, rules_path: str):
        self.rules_path = rules_path
        self._ensure_rules_file()

    # ── file I/O ──

    def _ensure_rules_file(self):
        try:
            with open(self.rules_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rules = data if isinstance(data, list) else data.get("rules", [])
            if not rules:
                raise FileNotFoundError("empty rules")
        except (FileNotFoundError, json.JSONDecodeError):
            with open(self.rules_path, "w", encoding="utf-8") as f:
                json.dump(_DEFAULT_RULES, f, ensure_ascii=False, indent=2)

    def _load(self) -> list:
        with open(self.rules_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        rules = data.get("rules", data)
        return rules if isinstance(rules, list) else []

    def _save(self, rules: list):
        with open(self.rules_path, "w", encoding="utf-8") as f:
            json.dump({"rules": rules}, f, ensure_ascii=False, indent=2)

    # ── CRUD ──

    def get_all_rules(self) -> dict:
        return {"rules": self._load()}

    def add_rule(self, rule: dict) -> dict:
        rules = self._load()
        rule["id"] = uuid.uuid4().hex[:8]
        rule.setdefault("enabled", True)
        rule.setdefault("severity", "medium")
        rule.setdefault("category", "其他")
        rule.setdefault("keywords", [])
        rule.setdefault("patterns", [])
        rule.setdefault("description", "")
        rule.setdefault("suggestion", "")
        rules.append(rule)
        self._save(rules)
        return rule

    def update_rule(self, rule_id: str, data: dict) -> dict:
        rules = self._load()
        for r in rules:
            if r["id"] == rule_id:
                for key in ("name", "category", "keywords", "patterns",
                            "severity", "description", "suggestion", "enabled"):
                    if key in data:
                        r[key] = data[key]
                self._save(rules)
                return r
        raise ValueError(f"规则 {rule_id} 不存在")

    def delete_rule(self, rule_id: str):
        rules = self._load()
        new_rules = [r for r in rules if r["id"] != rule_id]
        if len(new_rules) == len(rules):
            raise ValueError(f"规则 {rule_id} 不存在")
        self._save(new_rules)

    def import_rules(self, new_rules: list):
        rules = self._load()
        for r in new_rules:
            r["id"] = uuid.uuid4().hex[:8]
            r.setdefault("enabled", True)
        rules.extend(new_rules)
        self._save(rules)

    # ── analysis ──

    def analyze(self, text: str) -> list:
        rules = self._load()
        results = []
        for rule in rules:
            if not rule.get("enabled", True):
                continue

            matches = _find_matches(rule, text)
            if not matches:
                continue

            score = _calc_score(rule["severity"], len(matches))
            results.append({
                "rule_id": rule["id"],
                "name": rule["name"],
                "category": rule.get("category", "其他"),
                "severity": rule["severity"],
                "description": rule.get("description", ""),
                "suggestion": rule.get("suggestion", ""),
                "matches": matches[:5],
                "match_count": len(matches),
                "score": score,
            })

        results.sort(key=lambda r: r["score"], reverse=True)
        return results


# ── helpers ──

def _find_matches(rule: dict, text: str) -> list:
    """Find all matches for a rule's keywords and patterns, deduplicated by position."""
    seen = set()
    matches = []

    for kw in rule.get("keywords", []):
        for m in re.finditer(re.escape(kw), text):
            pos = m.start()
            if pos in seen:
                continue
            seen.add(pos)
            start = max(0, pos - 30)
            end = min(len(text), m.end() + 30)
            ctx = text[start:end].replace("\n", " ")
            matches.append({"keyword": kw, "context": f"...{ctx}..."})

    for pat in rule.get("patterns", []):
        try:
            for m in re.finditer(pat, text):
                pos = m.start()
                if pos in seen:
                    continue
                seen.add(pos)
                start = max(0, pos - 30)
                end = min(len(text), m.end() + 30)
                ctx = text[start:end].replace("\n", " ")
                matches.append({"keyword": m.group()[:40], "context": f"...{ctx}..."})
        except re.error:
            continue

    return matches


def _calc_score(severity: str, match_count: int) -> int:
    base = {"high": 100, "medium": 60, "low": 30}.get(severity, 30)
    return base + min(match_count * 5, 40)


_DEFAULT_RULES = {
    "rules": [
        {
            "id": "r001",
            "name": "投标人资质要求过高",
            "category": "资质要求",
            "keywords": ["一级资质", "特级资质", "甲级资质", "唯一授权", "特定业绩", "注册资金不低于", "注册资本不低于"],
            "patterns": [r"资质[要需求].{0,10}(特级|一级|甲级|唯一)", r"业绩.{0,10}(近[三两五]年.{0,5}项)", r"注册[资资]本.{0,5}不低于.{0,5}[亿万千]\d+"],
            "severity": "high",
            "description": "资质条件设置过高可能排斥潜在投标人，存在被质疑或投诉的风险",
            "suggestion": "核查资质要求是否与项目实际需求匹配，避免设置超出项目需求的资质门槛",
            "enabled": True,
        },
        {
            "id": "r002",
            "name": "工期异常紧张",
            "category": "工期",
            "keywords": ["工期", "日历天", "竣工日期", "交付时间"],
            "patterns": [r"工期.{0,10}(\d+)\s*(?:日历天|天|日)", r"(\d+)\s*日历天.{0,20}(?:完成|竣工|交付)"],
            "severity": "high",
            "description": "工期设定可能与项目规模不匹配，存在不能按期交付的违约风险",
            "suggestion": "评估项目实际工作量，确认工期是否可行，必要时建议调整工期要求",
            "enabled": True,
        },
        {
            "id": "r003",
            "name": "付款条件苛刻",
            "category": "付款条件",
            "keywords": ["预付款", "进度款", "结算款", "质保金", "付款比例", "付款方式"],
            "patterns": [r"预付款.{0,10}(\d{1,2})%", r"质保金.{0,5}(\d{1,2})%", r"结算.{0,5}(\d{1,3})\s*(?:天|日|个月)"],
            "severity": "medium",
            "description": "付款条件可能过于苛刻，影响项目现金流和利润",
            "suggestion": "评估预付款比例、进度款支付节点、结算周期，与采购方协商改善条件",
            "enabled": True,
        },
        {
            "id": "r004",
            "name": "违约金比例过高",
            "category": "违约责任",
            "keywords": ["违约金", "罚款", "赔偿", "逾期", "违约责任"],
            "patterns": [r"违约金.{0,10}(?:每日|每天|按日).{0,5}(\d+[‰%])", r"逾期.{0,20}违约金.{0,10}(\d+[‰%])"],
            "severity": "high",
            "description": "违约金比例可能过高，超出法律保护范围或行业惯例",
            "suggestion": "核查违约金比例是否合理，建议控制在合同金额的合理比例内",
            "enabled": True,
        },
        {
            "id": "r005",
            "name": "质保金比例过高或期限过长",
            "category": "付款条件",
            "keywords": ["质保金", "质量保证金", "保修金", "缺陷责任期"],
            "patterns": [r"质保金.{0,5}(\d{1,2})%", r"缺陷责任期.{0,5}(\d+)\s*(?:年|个月)", r"质量保证金.{0,5}(\d{1,2})%"],
            "severity": "medium",
            "description": "质保金比例超过行业惯例（通常3%-5%）或质保期过长",
            "suggestion": "建议将质保金比例控制在3%-5%，缺陷责任期一般不超过2年",
            "enabled": True,
        },
        {
            "id": "r006",
            "name": "技术要求指向特定品牌",
            "category": "技术要求",
            "keywords": ["指定品牌", "相当于", "同档次", "不得低于", "推荐品牌", "参考品牌"],
            "patterns": [r"(?:指定|推荐|参考)\s*品牌", r"(?:相当于|同等于)\s*[\w®™]+", r"仅限.{0,10}(?:品牌|产品|型号)"],
            "severity": "high",
            "description": "技术参数或品牌要求可能具有排他性，涉嫌指向特定供应商",
            "suggestion": "确认是否存在唯一供应商能满足技术要求，评估是否可提出质疑",
            "enabled": True,
        },
        {
            "id": "r007",
            "name": "知识产权归属不利",
            "category": "知识产权",
            "keywords": ["知识产权", "著作权", "专利权", "技术成果", "知识产权归属", "知识产权归"],
            "patterns": [r"(?:知识产权|著作权|专利权|技术成果).{0,10}(?:归|属于)\s*(?:招标人|采购人|甲方)"],
            "severity": "medium",
            "description": "知识产权归属约定可能不利于中标方，需关注后续使用限制",
            "suggestion": "协商知识产权归属条款，争取共享或保留核心技术权利",
            "enabled": True,
        },
        {
            "id": "r008",
            "name": "验收标准模糊",
            "category": "验收",
            "keywords": ["验收", "合格标准", "验收条件", "验收标准", "竣工验收"],
            "patterns": [r"验收标准.{0,10}(?:按照|参照|执行|符合).{0,20}(?:相关|有关|国家|行业)", r"验收.{0,10}(?:合格|通过).{0,10}(?:方可|才能)"],
            "severity": "medium",
            "description": "验收标准表述模糊，可能导致验收阶段产生争议",
            "suggestion": "建议在投标文件中明确具体的验收标准和验收流程",
            "enabled": True,
        },
        {
            "id": "r009",
            "name": "变更条款不利于中标方",
            "category": "变更",
            "keywords": ["变更", "签证", "洽商", "设计变更", "合同变更"],
            "patterns": [r"变更.{0,20}(?:不.{0,5}(?:调整|增加|补偿))", r"(?:甲方|招标人|采购人).{0,10}(?:有权|可以).{0,10}变更"],
            "severity": "medium",
            "description": "合同变更条款赋予采购方单方面变更权且不调整合同价格",
            "suggestion": "争取变更需双方协商确认，明确变更导致的费用和工期调整机制",
            "enabled": True,
        },
        {
            "id": "r010",
            "name": "投标有效期异常",
            "category": "其他",
            "keywords": ["投标有效期", "有效期"],
            "patterns": [r"投标有效期.{0,5}(\d+)\s*(?:天|日|日历天)"],
            "severity": "low",
            "description": "投标有效期设置过短可能来不及完成评标，过长则增加投标成本",
            "suggestion": "确认投标有效期是否合理，通常为60-90天，评估是否足够",
            "enabled": True,
        },
        {
            "id": "r011",
            "name": "联合体投标限制",
            "category": "资质要求",
            "keywords": ["联合体", "不接受联合体", "不允许联合体", "联合体投标"],
            "patterns": [r"(?:不\s*(?:接受|允许)|拒绝)\s*(?:联合体|联合)\s*(?:投标|参与)"],
            "severity": "medium",
            "description": "不接受联合体投标可能限制中小企业的参与机会",
            "suggestion": "评估独立承接能力，如无法独立完成可考虑在答疑期提出质疑",
            "enabled": True,
        },
        {
            "id": "r012",
            "name": "分包限制过严",
            "category": "技术要求",
            "keywords": ["分包", "转包", "不允许分包", "不得分包", "禁止分包"],
            "patterns": [r"(?:不\s*(?:允许|得)|禁止)\s*(?:分包|转包)"],
            "severity": "medium",
            "description": "严格禁止分包可能导致部分专业工作无法高效完成",
            "suggestion": "明确非主体、非关键性工作是否允许分包，争取合理分包权",
            "enabled": True,
        },
        {
            "id": "r013",
            "name": "保密条款过于宽泛",
            "category": "知识产权",
            "keywords": ["保密", "商业秘密", "保密义务", "保密期限"],
            "patterns": [r"保密.{0,10}(?:永久|无限|长期|5年以上|\d{2,}\s*年)"],
            "severity": "medium",
            "description": "保密条款范围过宽或期限过长，增加合规成本和风险",
            "suggestion": "建议明确保密信息范围和合理的保密期限",
            "enabled": True,
        },
        {
            "id": "r014",
            "name": "争议解决地点不利",
            "category": "违约责任",
            "keywords": ["争议解决", "管辖", "仲裁", "诉讼", "仲裁地", "管辖法院"],
            "patterns": [r"(?:争议|纠纷).{0,10}(?:由|提交).{0,20}(?:法院|仲裁).{0,10}(?:管辖|解决)"],
            "severity": "medium",
            "description": "争议解决地点设置在采购方所在地，增加中标方的维权成本",
            "suggestion": "争取约定在中标方所在地或第三方仲裁机构解决争议",
            "enabled": True,
        },
        {
            "id": "r015",
            "name": "价格调整机制缺失",
            "category": "付款条件",
            "keywords": ["价格调整", "调价", "物价波动", "不可抗力", "市场价格"],
            "patterns": [r"(?:合同价格|中标价格|报价).{0,10}(?:不.{0,5}(?:调整|变动|变更))", r"(?:固定总价|固定单价).{0,10}(?:不.{0,5}(?:调整))"],
            "severity": "high",
            "description": "长期合同中缺少价格调整机制，原材料或人工成本上涨时承担全部风险",
            "suggestion": "评估项目周期，建议在合同中增加物价波动调价条款",
            "enabled": True,
        },
        {
            "id": "r016",
            "name": "技术方案要求过细",
            "category": "技术要求",
            "keywords": ["技术方案", "实施方案", "详细设计", "施工组织设计", "技术路线", "方案深度"],
            "patterns": [r"要求.{0,10}(?:详细|具体|深入).{0,10}(?:技术方案|实施方案|设计方案)", r"(?:技术方案|实施方案).{0,10}(?:详细|具体|深入).{0,10}(?:描述|说明|阐述)", r"方案.{0,10}(?:深度|详细程度|细化)"],
            "severity": "medium",
            "description": "要求投标阶段提交过于详细的技术方案，可能涉嫌套取投标方技术方案或无偿获取技术咨询",
            "suggestion": "评估技术方案要求是否超出投标阶段合理深度，必要时在答疑期提出质疑或建议在合同签订后另行提供详细方案",
            "enabled": True,
        },
    ]
}
