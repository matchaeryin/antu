import random
import shutil
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, extract, store, structure

app = FastAPI(title="按图索骥 · 论文实验复现助手")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store.init()


class PlanPatch(BaseModel):
    title: str | None = None
    plan: dict | None = None


class ProgressPatch(BaseModel):
    current: int
    items: list[dict]


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/repro")
def create_repro(
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    title: str | None = Form(default=None),
) -> dict:
    source = (text or "").strip()

    if file is not None and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix != ".pdf":
            raise HTTPException(400, "目前只支持 PDF，或直接粘贴 Methods 文本")
        tmp = config.UPLOAD_DIR / f"incoming_{random.randint(100000, 999999)}.pdf"
        with tmp.open("wb") as fh:
            shutil.copyfileobj(file.file, fh)
        if tmp.stat().st_size > config.MAX_PDF_BYTES:
            tmp.unlink(missing_ok=True)
            raise HTTPException(400, "PDF 超过 20MB")
        try:
            full_text = extract.extract_pdf(tmp)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            raise HTTPException(400, f"PDF 解析失败：{exc}") from exc
        source = extract.guess_methods_section(full_text)
        tmp.unlink(missing_ok=True)

    if len(source) < 50:
        raise HTTPException(400, "实验方法文本太短，至少需要 50 个字符")

    plan = structure.structure(source)
    final_title = (title or "").strip() or plan.get("title") or "未命名复现实验"
    return store.create(final_title, source, plan)


@app.get("/api/repro")
def list_repro() -> list[dict]:
    return store.list_tasks()


@app.get("/api/repro/{task_id}")
def get_repro(task_id: str) -> dict:
    task = store.get(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    return task


@app.patch("/api/repro/{task_id}")
def patch_repro(task_id: str, body: PlanPatch) -> dict:
    if not store.get(task_id):
        raise HTTPException(404, "任务不存在")
    if body.title is not None:
        store.update_title(task_id, body.title.strip() or "未命名复现实验")
    if body.plan is not None:
        store.update_plan(task_id, body.plan)
    task = store.get(task_id)
    assert task is not None
    return task


@app.post("/api/repro/{task_id}/pair")
def pair_repro(task_id: str) -> dict:
    if not store.get(task_id):
        raise HTTPException(404, "任务不存在")
    for _ in range(20):
        code = f"{random.randint(0, 999999):06d}"
        if not store.find_by_pair(code):
            store.issue_pair_code(task_id, code)
            return {"code": code}
    raise HTTPException(500, "配对码生成失败，请重试")


@app.get("/api/device/active")
def device_active() -> dict:
    """眼镜端启动后轮询：自动拿到网页端刚发送的复现任务，免手输配对码。"""
    task = store.latest_paired()
    if not task:
        raise HTTPException(404, "暂无配对任务")
    return {
        "id": task["id"],
        "title": task["title"],
        "plan": task["plan"],
        "progress": task["progress"],
    }


@app.get("/api/device/{code}")
def device_fetch(code: str) -> dict:
    task = store.find_by_pair(code)
    if not task:
        raise HTTPException(404, "配对码无效")
    return {
        "id": task["id"],
        "title": task["title"],
        "plan": task["plan"],
        "progress": task["progress"],
    }


@app.post("/api/repro/{task_id}/progress")
def push_progress(task_id: str, body: ProgressPatch) -> dict:
    if not store.get(task_id):
        raise HTTPException(404, "任务不存在")
    task = store.update_progress(task_id, body.model_dump())
    assert task is not None
    return {"ok": True, "progress": task["progress"]}


@app.delete("/api/repro/{task_id}")
def delete_repro(task_id: str) -> dict:
    store.delete(task_id)
    return {"ok": True}


if config.WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(config.WEB_DIR), html=True), name="web")
