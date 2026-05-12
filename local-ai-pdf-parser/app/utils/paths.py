from pathlib import Path
from app.config import LIBRARY_DIR


def get_doc_dir(doc_id: str) -> Path:
    return LIBRARY_DIR / doc_id


def get_source_pdf(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "source" / "original.pdf"


def get_metadata_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "metadata"


def get_pages_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "pages"


def get_page_images_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "page_images"


def get_figures_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "figures"


def get_figure_images_dir(doc_id: str) -> Path:
    return get_figures_dir(doc_id) / "images"


def get_figure_json_dir(doc_id: str) -> Path:
    return get_figures_dir(doc_id) / "json"


def get_outputs_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "outputs"


def get_logs_dir(doc_id: str) -> Path:
    return get_doc_dir(doc_id) / "logs"


def ensure_doc_dirs(doc_id: str):
    for d in [
        get_source_pdf(doc_id).parent,
        get_metadata_dir(doc_id),
        get_pages_dir(doc_id),
        get_page_images_dir(doc_id),
        get_figure_images_dir(doc_id),
        get_figure_json_dir(doc_id),
        get_outputs_dir(doc_id),
        get_logs_dir(doc_id),
    ]:
        d.mkdir(parents=True, exist_ok=True)
