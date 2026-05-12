from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from app.utils.paths import get_outputs_dir, get_pages_dir, get_logs_dir, get_figure_images_dir, get_figure_json_dir, get_page_images_dir

ALLOWED_OUTPUTS = {"document.md", "document.pdf_like.md", "document.json", "chunks.jsonl", "manifest.json", "parse_report.json"}

MEDIA_TYPES = {
    ".md": "text/markdown; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".jsonl": "text/plain; charset=utf-8",
}

router = APIRouter()


@router.get("/documents/{doc_id}/outputs/{filename}")
async def download_output(doc_id: str, filename: str, preview: bool = False):
    if filename not in ALLOWED_OUTPUTS:
        raise HTTPException(403, "File not allowed")
    path = get_outputs_dir(doc_id) / filename
    if not path.exists():
        raise HTTPException(404, "File not found")
    if preview:
        ext = path.suffix.lower()
        media_type = MEDIA_TYPES.get(ext, "text/plain; charset=utf-8")
        content = path.read_text(encoding="utf-8")
        return PlainTextResponse(content, media_type=media_type)
    return FileResponse(str(path), filename=filename)


@router.get("/documents/{doc_id}/pages/{page_no}.json")
async def get_page_json(doc_id: str, page_no: int):
    path = get_pages_dir(doc_id) / f"page_{page_no:03d}.json"
    if not path.exists():
        raise HTTPException(404, "Page not found")
    return FileResponse(str(path))


@router.get("/documents/{doc_id}/logs/{log_name}")
async def get_log(doc_id: str, log_name: str):
    if log_name not in {"parse.log", "vision.log"}:
        raise HTTPException(403, "Log not allowed")
    path = get_logs_dir(doc_id) / log_name
    if not path.exists():
        raise HTTPException(404, "Log not found")
    return FileResponse(str(path), filename=log_name)


@router.get("/documents/{doc_id}/figures/images/{filename}")
async def get_figure_image(doc_id: str, filename: str):
    path = get_figure_images_dir(doc_id) / filename
    if not path.exists():
        raise HTTPException(404, "Image not found")
    return FileResponse(str(path))


@router.get("/documents/{doc_id}/figures/json/{filename}")
async def get_figure_json(doc_id: str, filename: str):
    path = get_figure_json_dir(doc_id) / filename
    if not path.exists():
        raise HTTPException(404, "JSON not found")
    return FileResponse(str(path), filename=filename)


@router.get("/documents/{doc_id}/page_images/{filename}")
async def get_page_image(doc_id: str, filename: str):
    path = get_page_images_dir(doc_id) / filename
    if not path.exists():
        raise HTTPException(404, "Image not found")
    return FileResponse(str(path))
