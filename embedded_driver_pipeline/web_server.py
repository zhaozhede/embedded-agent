from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .json_tools import dumps_pretty
from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip, search_chips


STATIC_DIR = Path(__file__).resolve().parent / "web_static"


def run_web_server(host: str, port: int, catalog_path: Path, config_path: Path, output_dir: Path) -> None:
    repo_root = Path.cwd().resolve()
    catalog_path = _resolve_path(catalog_path, repo_root)
    config_path = _resolve_path(config_path, repo_root)
    output_dir = _resolve_path(output_dir, repo_root)

    class Handler(EmbeddedDashboardHandler):
        pass

    Handler.repo_root = repo_root
    Handler.catalog_path = catalog_path
    Handler.config_path = config_path
    Handler.output_dir = output_dir

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Web UI: http://{host}:{port}")
    print(f"Catalog: {catalog_path}")
    print(f"Output: {output_dir}")
    server.serve_forever()


class EmbeddedDashboardHandler(BaseHTTPRequestHandler):
    repo_root: Path
    catalog_path: Path
    config_path: Path
    output_dir: Path

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path == "/":
                self._serve_static("index.html")
            elif path.startswith("/static/"):
                self._serve_static(path.removeprefix("/static/"))
            elif path == "/api/state":
                self._json(self._state())
            elif path == "/api/st-catalog":
                self._json(_catalog_dict(self.catalog_path))
            elif path == "/api/chips":
                catalog = _catalog(self.catalog_path)
                chips = search_chips(
                    catalog,
                    query=query.get("query", [""])[0],
                    family=query.get("family", [""])[0],
                    limit=int(query.get("limit", ["200"])[0]),
                )
                self._json({"chips": [chip.__dict__ for chip in chips], "count": len(chips)})
            elif path == "/api/resolve-chip":
                chip_query = query.get("chip", [""])[0]
                if not chip_query:
                    self._json({"error": "missing chip query"}, status=400)
                    return
                self._json(resolve_st_chip(chip_query, _catalog(self.catalog_path)).to_dict())
            elif path == "/api/report":
                name = query.get("name", [""])[0]
                self._json(_read_report(self.output_dir, name))
            elif path == "/api/artifact":
                relative = query.get("path", [""])[0]
                self._artifact(relative)
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def log_message(self, format: str, *args: object) -> None:
        print(f"[web] {self.address_string()} {format % args}")

    def _state(self) -> dict[str, object]:
        reports = {name: _read_report(self.output_dir, name) for name in ("build", "flash", "verify")}
        summary_path = self.output_dir / "pipeline_summary.json"
        config = _read_json(self.config_path)
        catalog = _catalog_dict(self.catalog_path)
        generated_dir = None
        if summary_path.exists():
            generated_dir = _read_json(summary_path).get("generated_project_dir")
        return {
            "config": config,
            "summary": _read_json(summary_path) if summary_path.exists() else None,
            "reports": reports,
            "catalog_summary": catalog.get("summary", {}),
            "generated_project_dir": generated_dir,
            "output_dir": str(self.output_dir),
        }

    def _serve_static(self, relative: str) -> None:
        target = (STATIC_DIR / relative).resolve()
        if not _within(target, STATIC_DIR):
            self.send_error(403)
            return
        if not target.exists() or not target.is_file():
            self.send_error(404)
            return
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _artifact(self, relative: str) -> None:
        if not relative:
            self._json({"error": "missing path"}, status=400)
            return
        target = (self.repo_root / unquote(relative)).resolve()
        if not _within(target, self.repo_root) or not target.exists() or not target.is_file():
            self._json({"error": "artifact not found"}, status=404)
            return
        text = target.read_text(encoding="utf-8", errors="replace")
        self._json({"path": str(target.relative_to(self.repo_root)), "content": text[:200_000]})

    def _json(self, data: object, status: int = 200) -> None:
        body = dumps_pretty(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _catalog(path: Path):
    if path.exists():
        return load_st_catalog(path)
    catalog = build_st_catalog()
    catalog.write(path)
    return catalog


def _catalog_dict(path: Path) -> dict[str, object]:
    return _catalog(path).to_dict()


def _read_report(output_dir: Path, name: str) -> dict[str, object] | None:
    allowed = {"build": "build_report.json", "flash": "flash_report.json", "verify": "verify_report.json"}
    if name not in allowed:
        return None
    path = output_dir / allowed[name]
    return _read_json(path) if path.exists() else None


def _read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_path(path: Path, root: Path) -> Path:
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root.resolve())
        return True
    except ValueError:
        return False
