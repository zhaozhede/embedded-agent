from fastapi import APIRouter, Request, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path
import shutil
import hashlib
from datetime import datetime

from app.database import get_db
from app.utils.hashing import sha256_file
from app.utils.paths import get_doc_dir, get_source_pdf, get_outputs_dir, get_logs_dir, get_pages_dir, get_figure_images_dir, get_figure_json_dir
from app.parser.pipeline import ParsePipeline

router = APIRouter()
templates = Jinja2Templates(directory="app/web/templates")


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    conn = get_db()
    rows = conn.execute(
        "SELECT doc_id, filename, status, page_count, created_at FROM documents ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    docs = [dict(r) for r in rows]
    return templates.TemplateResponse(request, "index.html", {"documents": docs})


@router.get("/upload", response_class=HTMLResponse)
async def upload_page(request: Request):
    return templates.TemplateResponse(request, "upload.html", {})


@router.post("/upload")
async def upload_handler(file: UploadFile = File(...)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")

    tmp_path = Path(f"/tmp/{file.filename}")
    with open(tmp_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    sha = sha256_file(tmp_path)
    doc_id = sha[:16]

    conn = get_db()
    existing = conn.execute("SELECT doc_id FROM documents WHERE sha256 = ?", (sha,)).fetchone()
    if existing:
        conn.close()
        return RedirectResponse(url=f"/documents/{existing['doc_id']}", status_code=302)

    doc_dir = get_doc_dir(doc_id)
    doc_dir.mkdir(parents=True, exist_ok=True)
    source_path = get_source_pdf(doc_id)
    source_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp_path), str(source_path))

    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO documents (doc_id, filename, sha256, size_bytes, page_count, status, created_at, updated_at, source_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (doc_id, file.filename, sha, source_path.stat().st_size, None, "uploaded", now, now, str(source_path)),
    )
    conn.commit()
    conn.close()

    return RedirectResponse(url=f"/documents/{doc_id}", status_code=302)


@router.get("/documents/{doc_id}", response_class=HTMLResponse)
async def document_detail(request: Request, doc_id: str):
    conn = get_db()
    doc = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    job = conn.execute("SELECT * FROM jobs WHERE doc_id = ? ORDER BY started_at DESC", (doc_id,)).fetchone()
    pages = conn.execute("SELECT * FROM pages WHERE doc_id = ? ORDER BY page_no", (doc_id,)).fetchall()
    figures = conn.execute("SELECT * FROM figures WHERE doc_id = ? ORDER BY page_no", (doc_id,)).fetchall()
    conn.close()

    if not doc:
        raise HTTPException(404, "Document not found")

    outputs = []
    out_dir = get_outputs_dir(doc_id)
    if out_dir.exists():
        for fname in ["document.md", "document.pdf_like.md", "document.json", "chunks.jsonl", "manifest.json", "parse_report.json"]:
            fpath = out_dir / fname
            outputs.append({"name": fname, "exists": fpath.exists()})

    return templates.TemplateResponse(request, "document_detail.html", {
        "doc": dict(doc),
        "job": dict(job) if job else None,
        "pages": [dict(p) for p in pages],
        "figures": [dict(f) for f in figures],
        "outputs": outputs,
    })


@router.get("/documents/{doc_id}/pages/{page_no}", response_class=HTMLResponse)
async def page_detail(request: Request, doc_id: str, page_no: int):
    page_path = get_pages_dir(doc_id) / f"page_{page_no:03d}.json"
    if not page_path.exists():
        raise HTTPException(404, "Page not found")
    import json
    page_data = json.loads(page_path.read_text(encoding="utf-8"))
    return templates.TemplateResponse(request, "page_detail.html", {"page": page_data, "doc_id": doc_id})


@router.get("/documents/{doc_id}/figures/{figure_id}", response_class=HTMLResponse)
async def figure_detail(request: Request, doc_id: str, figure_id: str):
    fig_path = get_figure_json_dir(doc_id) / f"{figure_id}.json"
    img_path = get_figure_images_dir(doc_id) / f"{figure_id}.png"
    if not fig_path.exists():
        raise HTTPException(404, "Figure not found")
    import json
    fig_data = json.loads(fig_path.read_text(encoding="utf-8"))
    return templates.TemplateResponse(request, "figure_detail.html", {
        "figure": fig_data,
        "doc_id": doc_id,
        "figure_id": figure_id,
        "image_exists": img_path.exists(),
    })


@router.get("/documents/{doc_id}/logs", response_class=HTMLResponse)
async def logs_page(request: Request, doc_id: str):
    parse_log = ""
    vision_log = ""
    ppath = get_logs_dir(doc_id) / "parse.log"
    vpath = get_logs_dir(doc_id) / "vision.log"
    if ppath.exists():
        parse_log = ppath.read_text(encoding="utf-8", errors="ignore")
    if vpath.exists():
        vision_log = vpath.read_text(encoding="utf-8", errors="ignore")
    return templates.TemplateResponse(request, "logs.html", {
        "doc_id": doc_id,
        "parse_log": parse_log,
        "vision_log": vision_log,
    })
