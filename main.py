import os
import uuid
import time
import shutil
import webbrowser
import threading
from pathlib import Path
from datetime import datetime

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
import uvicorn

from core.parser import parse_document
from core.extractor import extract_key_info
from core.risk_engine import RiskEngine
from core.reporter import generate_report, generate_docx

from contextlib import asynccontextmanager

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
RULES_FILE = BASE_DIR / "rules.json"
REPORTS = {}
REPORT_TTL = 3600  # 1 小时后自动清理报告


def _count_by_severity(risks: list) -> dict:
    high = sum(1 for r in risks if r["severity"] == "high")
    medium = sum(1 for r in risks if r["severity"] == "medium")
    low = sum(1 for r in risks if r["severity"] == "low")
    return {"high": high, "medium": medium, "low": low}


def _cleanup_reports(ttl: float):
    now = time.time()
    expired = [rid for rid, v in REPORTS.items() if now - v["_ts"] > ttl]
    if expired:
        for rid in expired:
            REPORTS.pop(rid, None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    UPLOAD_DIR.mkdir(exist_ok=True)
    for f in UPLOAD_DIR.glob("*"):
        try:
            os.remove(f)
        except Exception:
            pass
    yield


app = FastAPI(title="招标文件风险分析工具", lifespan=lifespan)
risk_engine = RiskEngine(str(RULES_FILE))


@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


# ── 文件上传 & 分析 ──

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in (".pdf", ".docx", ".doc"):
        raise HTTPException(400, "仅支持 PDF / DOCX / DOC 格式")

    file_id = uuid.uuid4().hex[:10]
    save_path = UPLOAD_DIR / f"{file_id}{ext}"
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        doc = parse_document(str(save_path))
        info = extract_key_info(doc)
        risks = risk_engine.analyze(doc["raw_text"])
    except Exception as e:
        os.remove(save_path)
        raise HTTPException(500, f"文档解析失败: {str(e)}")

    report_id = file_id
    report_html = generate_report(doc, info, risks, report_id)
    counts = _count_by_severity(risks)

    _cleanup_reports(REPORT_TTL)
    REPORTS[report_id] = {
        "filename": file.filename,
        "report_html": report_html,
        "info": info,
        "risks": risks,
        "doc": doc,
        "created_at": datetime.now().isoformat(),
        "_ts": time.time(),
    }
    return {
        "report_id": report_id,
        "filename": file.filename,
        "risk_count": len(risks),
        **counts,
    }


@app.get("/api/report/{report_id}")
async def get_report(report_id: str):
    if report_id not in REPORTS:
        raise HTTPException(404, "报告不存在或已过期，请重新上传文件")
    return HTMLResponse(REPORTS[report_id]["report_html"])


@app.get("/api/report/{report_id}/docx")
async def export_docx(report_id: str):
    if report_id not in REPORTS:
        raise HTTPException(404, "报告不存在或已过期，请重新上传文件")
    data = REPORTS[report_id]
    buf = generate_docx(data["doc"], data["info"], data["risks"])
    from urllib.parse import quote
    safe_name = Path(data["filename"]).stem
    safe_name = "".join(c for c in safe_name if c.isalnum() or c in "._- ()（）")
    filename = f"{safe_name}_风险分析报告.docx"
    encoded = quote(filename)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )


# ── 规则 CRUD ──

@app.get("/api/rules")
async def get_rules():
    return risk_engine.get_all_rules()


@app.post("/api/rules")
async def add_rule(rule: dict):
    try:
        return risk_engine.add_rule(rule)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.put("/api/rules/{rule_id}")
async def update_rule(rule_id: str, rule: dict):
    try:
        return risk_engine.update_rule(rule_id, rule)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/rules/{rule_id}")
async def delete_rule(rule_id: str):
    try:
        return risk_engine.delete_rule(rule_id)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/rules/import")
async def import_rules(data: dict):
    rules = data.get("rules", [])
    risk_engine.import_rules(rules)
    return {"count": len(rules)}


@app.get("/api/rules/export")
async def export_rules():
    return risk_engine.get_all_rules()


# ── 静态文件 ──

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


# ── 启动 ──

def open_browser():
    webbrowser.open("http://127.0.0.1:8888")


if __name__ == "__main__":
    threading.Timer(0.8, open_browser).start()
    uvicorn.run("main:app", host="127.0.0.1", port=8888)
