import argparse
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.database import init_db
from app.utils.browser import open_browser
from app.web.routes import router as web_router
from app.api.routes_documents import router as documents_router
from app.api.routes_jobs import router as jobs_router
from app.api.routes_files import router as files_router

app = FastAPI(title="Local AI PDF Parser")

app.mount("/static", StaticFiles(directory="app/web/static"), name="static")
templates = Jinja2Templates(directory="app/web/templates")

app.include_router(web_router)
app.include_router(documents_router, prefix="/api/documents")
app.include_router(jobs_router, prefix="/api/jobs")
app.include_router(files_router, prefix="/api/files")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", action="store_true", help="Start web server")
    parser.add_argument("--open-browser", action="store_true", help="Open browser")
    args = parser.parse_args()

    init_db()

    if args.web:
        url = f"http://{settings.APP_HOST}:{settings.APP_PORT}"
        print(f"Web UI: {url}")
        if args.open_browser and settings.OPEN_BROWSER:
            open_browser(url)
        uvicorn.run("app.main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=False)


if __name__ == "__main__":
    main()
