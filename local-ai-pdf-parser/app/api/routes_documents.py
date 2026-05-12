import shutil
import hashlib
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks

from app.database import get_db
from app.models import DocumentUploadResponse, ParseRequest, ParseResponse, DocumentListItem
from app.utils.hashing import sha256_file
from app.utils.paths import get_doc_dir, get_source_pdf, ensure_doc_dirs
from app.parser.pipeline import ParsePipeline
from app.parser.markdown_writer import MarkdownWriter
from app.config import settings

router = APIRouter()


def run_parse(doc_id: str, force: bool, use_vision: bool, markdown_mode: str = "hybrid"):
    conn = get_db()
    conn.execute("UPDATE documents SET status = ?, updated_at = ? WHERE doc_id = ?",
                 ("parsing", datetime.now().isoformat(), doc_id))
    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    conn.execute(
        "INSERT INTO jobs (job_id, doc_id, status, started_at) VALUES (?, ?, ?, ?)",
        (job_id, doc_id, "parsing", datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()

    try:
        pipeline = ParsePipeline(doc_id)
        pipeline.md_writer = MarkdownWriter(markdown_mode)
        result = pipeline.run(force=force, use_vision=use_vision)
        conn = get_db()
        conn.execute("UPDATE documents SET status = ?, page_count = ?, updated_at = ? WHERE doc_id = ?",
                     ("parsed", result["total_pages"], datetime.now().isoformat(), doc_id))
        conn.execute("UPDATE jobs SET status = ?, parsed_pages = ?, finished_at = ? WHERE job_id = ?",
                     ("completed", result["parsed_pages"], datetime.now().isoformat(), job_id))
        conn.commit()
        conn.close()
    except Exception as e:
        conn = get_db()
        conn.execute("UPDATE documents SET status = ?, updated_at = ? WHERE doc_id = ?",
                     ("failed", datetime.now().isoformat(), doc_id))
        conn.execute("UPDATE jobs SET status = ?, error_message = ?, finished_at = ? WHERE job_id = ?",
                     ("failed", str(e), datetime.now().isoformat(), job_id))
        conn.commit()
        conn.close()


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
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
        return DocumentUploadResponse(doc_id=existing["doc_id"], filename=file.filename, status="uploaded")

    ensure_doc_dirs(doc_id)
    source_path = get_source_pdf(doc_id)
    shutil.move(str(tmp_path), str(source_path))

    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO documents (doc_id, filename, sha256, size_bytes, page_count, status, created_at, updated_at, source_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (doc_id, file.filename, sha, source_path.stat().st_size, None, "uploaded", now, now, str(source_path)),
    )
    conn.commit()
    conn.close()

    return DocumentUploadResponse(doc_id=doc_id, filename=file.filename, status="uploaded")


@router.get("", response_model=list[DocumentListItem])
async def list_documents():
    conn = get_db()
    rows = conn.execute(
        "SELECT doc_id, filename, status, page_count, created_at FROM documents ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [DocumentListItem(**dict(r)) for r in rows]


@router.post("/{doc_id}/parse", response_model=ParseResponse)
async def parse_document(doc_id: str, req: ParseRequest, background_tasks: BackgroundTasks):
    conn = get_db()
    doc = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    conn.close()
    if not doc:
        raise HTTPException(404, "Document not found")

    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    background_tasks.add_task(run_parse, doc_id, req.force, req.use_vision, req.markdown_mode)
    return ParseResponse(job_id=job_id, doc_id=doc_id, status="parsing")


@router.get("/{doc_id}")
async def get_document(doc_id: str):
    conn = get_db()
    doc = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    conn.close()
    if not doc:
        raise HTTPException(404, "Document not found")
    return dict(doc)


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    conn = get_db()
    conn.execute("DELETE FROM figures WHERE doc_id = ?", (doc_id,))
    conn.execute("DELETE FROM pages WHERE doc_id = ?", (doc_id,))
    conn.execute("DELETE FROM jobs WHERE doc_id = ?", (doc_id,))
    conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
    conn.commit()
    conn.close()
    doc_dir = get_doc_dir(doc_id)
    if doc_dir.exists():
        shutil.rmtree(doc_dir)
    return {"deleted": True}
