from __future__ import annotations

import json
import mimetypes
import os
import re
import shlex
import shutil
import stat
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .board_preflight import read_board_live_status, read_board_preflight_report, run_board_preflight
from .json_tools import dumps_pretty
from .manual_library import (
    delete_manual,
    list_manuals,
    parse_manual,
    read_manual,
    save_manual_upload,
    selected_manuals_for_project,
    sync_project_manuals,
)
from .manual_parser_bridge import read_manual_outputs
from .project_chat import chat_with_project, requirements_summary_status
from .project_flow import (
    generate_project,
    generate_project_stream,
    initialize_project_template,
    parse_project_documents,
    parse_project_documents_stream,
    reset_generated_project_to_template,
    restore_project_base,
)
from .project_repair import capture_repair_serial, repair_project
from .project_workspace import (
    code_agent_session_state_path,
    confirm_hardware_verification,
    create_project,
    delete_project,
    generated_stm32_cleanup_status,
    hardware_verification_status,
    list_project_files,
    list_projects,
    read_chat,
    read_repair_chat,
    read_metadata,
    refresh_project_context,
    rollback_generated_stm32_project,
    save_cubemx_project_upload,
    save_upload,
    update_metadata,
    workspace_for,
)
from .project_workflow import project_workflow_state
from .output_layout import first_existing_path, latest_report_path
from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip, search_chips


STATIC_DIR = Path(__file__).resolve().parent / "web_static"
PROJECT_REPORT_NAMES = ("build", "static_quality", "flash", "serial_debug", "runtime_log_gate", "verify")


def run_web_server(
    host: str,
    port: int,
    catalog_path: Path,
    config_path: Path,
    output_dir: Path,
    user_file_root: Path,
    manual_root: Path,
) -> None:
    repo_root = Path.cwd().resolve()
    catalog_path = _resolve_path(catalog_path, repo_root)
    config_path = _resolve_path(config_path, repo_root)
    output_dir = _resolve_path(output_dir, repo_root)
    user_file_root = _resolve_path(user_file_root, repo_root)
    manual_root = _resolve_path(manual_root, repo_root)

    class Handler(EmbeddedDashboardHandler):
        pass

    Handler.repo_root = repo_root
    Handler.catalog_path = catalog_path
    Handler.config_path = config_path
    Handler.output_dir = output_dir
    Handler.user_file_root = user_file_root
    Handler.manual_root = manual_root

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Web UI: http://{host}:{port}")
    print(f"Catalog: {catalog_path}")
    print(f"Output: {output_dir}")
    print(f"User files: {user_file_root}")
    print(f"Manual library: {manual_root}")
    server.serve_forever()


class EmbeddedDashboardHandler(BaseHTTPRequestHandler):
    repo_root: Path
    catalog_path: Path
    config_path: Path
    output_dir: Path
    user_file_root: Path
    manual_root: Path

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
            elif path == "/api/board-live-status":
                self._json(read_board_live_status())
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
            elif path == "/api/projects":
                self._json({"root": str(self.user_file_root), "projects": list_projects(self.user_file_root)})
            elif path == "/api/manuals":
                self._json({"root": str(self.manual_root), "manuals": list_manuals(self.manual_root)})
            elif path.startswith("/api/manuals/"):
                self._manual_get(path)
            elif path.startswith("/api/projects/"):
                self._project_get(path)
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/projects":
                payload = self._read_json_body()
                project_name = str(payload.get("project_name", "")).strip()
                if not project_name:
                    self._json({"error": "project_name is required"}, status=400)
                    return
                workspace = create_project(self.user_file_root, project_name)
                self._json({"project": read_metadata(workspace), "state": self._project_state(workspace)}, status=201)
            elif path.startswith("/api/projects/"):
                self._project_post(path)
            elif path.startswith("/api/manuals"):
                self._manual_post(path)
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            parts = [part for part in path.split("/") if part]
            if len(parts) == 3 and parts[:2] == ["api", "manuals"]:
                manual_id = unquote(parts[2])
                result = delete_manual(self.manual_root, manual_id)
                self._json({"result": result, "manuals": list_manuals(self.manual_root)})
            elif len(parts) == 3 and parts[:2] == ["api", "projects"]:
                project_name = unquote(parts[2])
                result = delete_project(self.user_file_root, project_name)
                self._json({"result": result, "projects": list_projects(self.user_file_root)})
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def log_message(self, format: str, *args: object) -> None:
        if self.path.startswith("/api/board-live-status"):
            return
        if re.match(r"^/api/manuals/[^/]+/progress(?:\?|$)", self.path):
            return
        print(f"[web] {self.address_string()} {format % args}")

    def _state(self) -> dict[str, object]:
        reports = {name: _read_report(self.output_dir, name) for name in PROJECT_REPORT_NAMES}
        summary_path = self.output_dir / "pipeline_summary.json"
        config = _read_json(self.config_path) if self.config_path.exists() else {}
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

    def _project_get(self, path: str) -> None:
        workspace, action = self._project_route(path)
        if not workspace.root.exists():
            self._json({"error": "project not found"}, status=404)
            return
        if action in {"", "state"}:
            self._json(self._project_state(workspace))
        elif action == "files":
            self._json({"files": list_project_files(workspace)})
        elif action == "artifact":
            query = parse_qs(urlparse(self.path).query)
            self._project_artifact(workspace, query.get("path", [""])[0])
        elif action == "chat":
            self._json({"messages": read_chat(workspace, limit=100)})
        elif action == "repair-chat":
            self._json({"messages": read_repair_chat(workspace, limit=100)})
        elif action == "context":
            self._json(refresh_project_context(workspace))
        else:
            self._json({"error": "not found"}, status=404)

    def _project_post(self, path: str) -> None:
        workspace, action = self._project_route(path)
        if not workspace.root.exists():
            self._json({"error": "project not found"}, status=404)
            return
        if action == "files":
            body = self._read_body_bytes()
            files = _multipart_files(body, self.headers.get("Content-Type", ""))
            if not files:
                self._json({"error": "missing uploaded file"}, status=400)
                return
            saved = []
            for filename, data in files:
                saved_path = save_upload(workspace, filename, data)
                saved.append({"path": str(saved_path.relative_to(workspace.root)), "bytes": len(data)})
            self._json({"saved": saved, "state": self._project_state(workspace)})
        elif action == "cubemx-project":
            body = self._read_body_bytes()
            files = _multipart_files(body, self.headers.get("Content-Type", ""))
            if not files:
                self._json({"error": "missing uploaded CubeMX project files"}, status=400)
                return
            result = save_cubemx_project_upload(workspace, files)
            template_result = initialize_project_template(workspace, self.catalog_path) if result.get("project_base", {}).get("type") == "cubemx_project" else None
            self._json({"result": result, "template": template_result, "state": self._project_state(workspace)})
        elif action == "metadata":
            payload = self._read_json_body()
            allowed = {key: payload[key] for key in ("target_vendor", "target_chip", "target_package") if key in payload}
            metadata = update_metadata(workspace, allowed)
            template_result = None
            if any(key in allowed for key in ("target_vendor", "target_chip", "target_package")):
                try:
                    template_result = initialize_project_template(workspace, self.catalog_path)
                    metadata = read_metadata(workspace)
                except Exception as exc:
                    metadata = update_metadata(workspace, {"template_status": "failed", "template_error": str(exc)})
                    template_result = {"status": "failed", "reason": str(exc)}
            self._json({"metadata": metadata, "template": template_result, "state": self._project_state(workspace)})
        elif action == "manuals":
            payload = self._read_json_body()
            manual_ids = [str(value) for value in payload.get("manual_ids", []) if str(value).strip()]
            metadata = update_metadata(workspace, {"manual_ids": manual_ids})
            sync_project_manuals(workspace, self.manual_root, manual_ids)
            refresh_project_context(workspace)
            self._json({"metadata": metadata, "state": self._project_state(workspace)})
        elif action == "chat":
            blocked = self._hardware_verification_block(workspace)
            if blocked:
                self._json(blocked, status=409)
                return
            payload = self._read_json_body()
            message = str(payload.get("message", "")).strip()
            if not message:
                self._json({"error": "message is required"}, status=400)
                return
            self._sync_project_manual_selection(workspace)
            result = chat_with_project(workspace, message, manual_root=self.manual_root)
            self._json({**result, "state": self._project_state(workspace)})
        elif action == "chat-stream":
            blocked = self._hardware_verification_block(workspace)
            if blocked:
                self._json(blocked, status=409)
                return
            payload = self._read_json_body()
            message = str(payload.get("message", "")).strip()
            if not message:
                self._json({"error": "message is required"}, status=400)
                return
            self._sync_project_manual_selection(workspace)
            self._project_chat_stream(workspace, message)
        elif action == "parse":
            result = parse_project_documents(workspace, self.catalog_path)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "parse-stream":
            self._project_parse_stream(workspace)
        elif action == "generate":
            blocked = self._hardware_verification_block(workspace)
            if blocked:
                self._json(blocked, status=409)
                return
            self._sync_project_manual_selection(workspace)
            result = generate_project(workspace, self.catalog_path)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "generate-stream":
            blocked = self._hardware_verification_block(workspace)
            if blocked:
                self._json(blocked, status=409)
                return
            self._sync_project_manual_selection(workspace)
            self._project_generate_stream(workspace)
        elif action == "repair-chat":
            payload = self._read_json_body()
            message = str(payload.get("message", "")).strip()
            if not message:
                self._json({"error": "message is required"}, status=400)
                return
            self._sync_project_manual_selection(workspace)
            result = repair_project(workspace, self.catalog_path, message, manual_serial_log=str(payload.get("serial_log", "")))
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "repair-stream":
            payload = self._read_json_body()
            message = str(payload.get("message", "")).strip()
            if not message:
                self._json({"error": "message is required"}, status=400)
                return
            self._sync_project_manual_selection(workspace)
            self._project_repair_stream(workspace, message, str(payload.get("serial_log", "")))
        elif action == "repair-serial":
            payload = self._read_json_body()
            capture_seconds_raw = payload.get("capture_seconds")
            capture_seconds = float(capture_seconds_raw) if capture_seconds_raw not in (None, "") else None
            result = capture_repair_serial(workspace, self.catalog_path, capture_seconds=capture_seconds)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "board-preflight":
            blocked = self._hardware_verification_block(workspace)
            if blocked:
                self._json(blocked, status=409)
                return
            result = run_board_preflight(workspace, self.catalog_path)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "opencode-terminal":
            if not _is_local_client(self.client_address[0] if self.client_address else ""):
                self._json({"error": "只能从本机打开代码智能体终端"}, status=403)
                return
            try:
                result = open_opencode_terminal(self.repo_root, workspace, self.catalog_path)
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, status=409)
                return
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "hardware-verification":
            payload = self._read_json_body()
            result = confirm_hardware_verification(workspace, str(payload.get("confirm", "")))
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "generated-project":
            payload = self._read_json_body()
            if str(payload.get("confirm", "")).strip().lower() != "yes":
                self._json({"error": "confirm must be yes"}, status=400)
                return
            result = reset_generated_project_to_template(workspace, self.catalog_path)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "generated-stm32-project":
            payload = self._read_json_body()
            if str(payload.get("confirm", "")).strip().lower() != "yes":
                self._json({"error": "confirm must be yes"}, status=400)
                return
            result = rollback_generated_stm32_project(workspace)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "project-base-restore":
            payload = self._read_json_body()
            if str(payload.get("confirm", "")).strip().lower() != "yes":
                self._json({"error": "confirm must be yes"}, status=400)
                return
            result = restore_project_base(workspace, self.catalog_path)
            self._json({"result": result, "state": self._project_state(workspace)})
        elif action == "context":
            self._json(refresh_project_context(workspace))
        else:
            self._json({"error": "not found"}, status=404)

    def _manual_get(self, path: str) -> None:
        parts = [part for part in path.split("/") if part]
        if len(parts) >= 3 and parts[:2] == ["api", "manuals"]:
            manual_id = unquote(parts[2])
            action = parts[3] if len(parts) > 3 else ""
            if action == "view":
                manual = read_manual(self.manual_root, manual_id)
                output_dir = Path(str(manual.get("parsed_output_dir", "")))
                if not output_dir.exists():
                    self._json({"error": "manual not parsed yet"}, status=404)
                    return
                result = read_manual_outputs(output_dir)
                self._json({
                    "manual": manual,
                    "chunks": [chunk for chunk in result.chunks],
                    "chunk_count": len(result.chunks),
                    "summary": result.summary,
                })
                return
            if action == "html":
                manual = read_manual(self.manual_root, manual_id)
                output_dir = Path(str(manual.get("parsed_output_dir", "")))
                html_path = output_dir / "document.html"
                if not html_path.exists():
                    self._json({"error": "HTML not generated yet, please re-parse"}, status=404)
                    return
                html_content = html_path.read_text(encoding="utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_content.encode("utf-8"))))
                self.end_headers()
                self.wfile.write(html_content.encode("utf-8"))
                return
            if action == "progress":
                manual = read_manual(self.manual_root, manual_id)
                output_dir = Path(str(manual.get("parsed_output_dir", "")))
                progress_path = output_dir / ".parse_progress.json"
                if progress_path.exists():
                    self._json(json.loads(progress_path.read_text(encoding="utf-8")))
                else:
                    report = manual.get("parse_report") or {}
                    self._json({
                        "status": manual.get("status", "idle"),
                        "phase": "idle",
                        "total_pages": report.get("total_pages", 0),
                        "parsed_pages": report.get("parsed_pages", 0),
                        "low_quality_pages": report.get("low_quality_pages", []),
                        "image_pages": report.get("image_pages", report.get("low_quality_pages", [])),
                        "page_ocr_pages": report.get("page_ocr_pages", []),
                        "page_ocr_skipped_pages": report.get("page_ocr_skipped_pages", []),
                        "warnings": report.get("warnings", []),
                    })
                return
        self._json({"error": "not found"}, status=404)

    def _manual_post(self, path: str) -> None:
        parts = [part for part in path.split("/") if part]
        if parts == ["api", "manuals"]:
            body = self._read_body_bytes()
            files = _multipart_files(body, self.headers.get("Content-Type", ""))
            if not files:
                self._json({"error": "missing uploaded manual PDF"}, status=400)
                return
            saved = []
            for filename, data in files:
                saved.append(save_manual_upload(self.manual_root, filename, data))
            self._json({"saved": saved, "manuals": list_manuals(self.manual_root)}, status=201)
            return
        if parts[:2] == ["api", "manuals"] and len(parts) >= 4 and parts[3] == "parse":
            manual_id = unquote(parts[2])
            payload = self._read_json_body()
            manual = parse_manual(
                self.manual_root,
                manual_id,
                force=bool(payload.get("force", False)),
                use_vision=bool(payload.get("use_vision", True)),
            )
            self._json({"manual": manual, "manuals": list_manuals(self.manual_root)})
            return
        self._json({"error": "not found"}, status=404)

    def _project_chat_stream(self, workspace, message: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def send_event(event: str, payload: dict[str, object]) -> None:
            data = json.dumps(payload, ensure_ascii=False)
            self.wfile.write(f"event: {event}\n".encode("utf-8"))
            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
            self.wfile.flush()

        try:
            send_event("start", {"ok": True})
            result = chat_with_project(
                workspace,
                message,
                manual_root=self.manual_root,
                on_stream_delta=lambda delta: send_event("delta", delta),
            )
            send_event("done", {**result, "state": self._project_state(workspace)})
        except Exception as exc:
            send_event("error", {"error": str(exc)})

    def _project_parse_stream(self, workspace) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def send_event(event: str, payload: dict[str, object]) -> None:
            data = json.dumps(payload, ensure_ascii=False)
            self.wfile.write(f"event: {event}\n".encode("utf-8"))
            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
            self.wfile.flush()

        import threading
        stop_heartbeat = threading.Event()

        def _heartbeat() -> None:
            while not stop_heartbeat.is_set():
                stop_heartbeat.wait(10)
                if not stop_heartbeat.is_set():
                    try:
                        send_event("heartbeat", {"ts": time.time()})
                    except Exception:
                        break

        heartbeat_thread = threading.Thread(target=_heartbeat, daemon=True)
        heartbeat_thread.start()

        try:
            result = parse_project_documents_stream(
                workspace,
                self.catalog_path,
                on_event=send_event,
            )
            send_event("done", {"result": result, "state": self._project_state(workspace)})
        except Exception as exc:
            send_event("error", {"error": str(exc)})
        finally:
            stop_heartbeat.set()

    def _project_repair_stream(self, workspace, message: str, manual_serial_log: str = "") -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def send_event(event: str, payload: dict[str, object]) -> None:
            data = json.dumps(payload, ensure_ascii=False)
            self.wfile.write(f"event: {event}\n".encode("utf-8"))
            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
            self.wfile.flush()

        import threading
        stop_heartbeat = threading.Event()

        def _heartbeat() -> None:
            while not stop_heartbeat.is_set():
                stop_heartbeat.wait(10)
                if not stop_heartbeat.is_set():
                    try:
                        send_event("heartbeat", {"ts": time.time()})
                    except Exception:
                        break

        heartbeat_thread = threading.Thread(target=_heartbeat, daemon=True)
        heartbeat_thread.start()

        try:
            send_event("repair_stream_start", {"project": workspace.name, "ts": time.time()})
            result = repair_project(workspace, self.catalog_path, message, manual_serial_log=manual_serial_log, on_event=send_event)
            send_event("done", {"result": result, "state": self._project_state(workspace)})
        except Exception as exc:
            send_event("error", {"error": str(exc), "state": self._project_state(workspace)})
        finally:
            stop_heartbeat.set()

    def _project_generate_stream(self, workspace) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def send_event(event: str, payload: dict[str, object]) -> None:
            data = json.dumps(payload, ensure_ascii=False)
            self.wfile.write(f"event: {event}\n".encode("utf-8"))
            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
            self.wfile.flush()

        import threading
        stop_heartbeat = threading.Event()

        def _heartbeat() -> None:
            while not stop_heartbeat.is_set():
                stop_heartbeat.wait(10)
                if not stop_heartbeat.is_set():
                    try:
                        send_event("heartbeat", {"ts": time.time()})
                    except Exception:
                        break

        heartbeat_thread = threading.Thread(target=_heartbeat, daemon=True)
        heartbeat_thread.start()

        try:
            send_event("generate_stream_start", {"project": workspace.name, "ts": time.time()})
            result = generate_project_stream(
                workspace,
                self.catalog_path,
                on_event=send_event,
            )
            send_event("done", {"result": result, "state": self._project_state(workspace)})
        except Exception as exc:
            send_event("error", {"error": str(exc), "state": self._project_state(workspace)})
        finally:
            stop_heartbeat.set()

    def _project_route(self, path: str):
        parts = [part for part in path.split("/") if part]
        if len(parts) < 3 or parts[0] != "api" or parts[1] != "projects":
            raise ValueError("invalid project route")
        workspace = workspace_for(self.user_file_root, unquote(parts[2]))
        action = unquote(parts[3]) if len(parts) > 3 else "state"
        return workspace, action

    def _sync_project_manual_selection(self, workspace) -> None:
        metadata = read_metadata(workspace)
        manual_ids = [str(value) for value in metadata.get("manual_ids", []) if str(value).strip()]
        if not manual_ids:
            return
        sync_project_manuals(workspace, self.manual_root, manual_ids)
        refresh_project_context(workspace)

    def _project_state(self, workspace) -> dict[str, object]:
        summary_path = workspace.output_dir / "pipeline_summary.json"
        summary = _read_json(summary_path) if summary_path.exists() else None
        reports = {name: _read_report(workspace.output_dir, name) for name in PROJECT_REPORT_NAMES}
        context = refresh_project_context(workspace)
        metadata = read_metadata(workspace)
        generated_project_dir = metadata.get("generated_project_dir")
        if not generated_project_dir and summary:
            generated_project_dir = summary.get("generated_project_dir")
        if not generated_project_dir:
            stm32_project_dir = workspace.output_dir / "stm32_project"
            if stm32_project_dir.exists():
                generated_project_dir = str(stm32_project_dir)
        files = list_project_files(workspace)
        selected_manuals = selected_manuals_for_project(workspace, self.manual_root)
        hardware_verification = hardware_verification_status(workspace)
        requirements = requirements_summary_status(workspace)
        project_base = context.get("project_base", {})
        context_summary = {
            "digest": context.get("digest"),
            "generated_at": context.get("generated_at"),
            "file_count": len(context.get("files", [])),
            "document_index": context.get("document_index", {}),
            "parsed_artifacts": context.get("parsed_artifacts", []),
            "platform": context.get("platform", {}),
        }
        workflow = project_workflow_state(
            metadata=metadata,
            files=files,
            context=context_summary,
            hardware_verification=hardware_verification,
            requirements=requirements,
            project_base=project_base,
            generated_project_dir=generated_project_dir,
        )
        return {
            "metadata": metadata,
            "files": files,
            "selected_manuals": selected_manuals,
            "chat": read_chat(workspace, limit=100),
            "repair_chat": read_repair_chat(workspace, limit=100),
            "context": context_summary,
            "reports": reports,
            "board_preflight": read_board_preflight_report(workspace),
            "hardware_verification": hardware_verification,
            "generated_cleanup": generated_stm32_cleanup_status(workspace),
            "requirements": requirements,
            "project_base": project_base,
            "workflow": workflow,
            "summary": summary,
            "output_dir": str(workspace.output_dir),
            "generated_project_dir": generated_project_dir,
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

    def _project_artifact(self, workspace, relative: str) -> None:
        if not relative:
            self._json({"error": "missing path"}, status=400)
            return
        target = (workspace.root / unquote(relative)).resolve()
        if not _within(target, workspace.root) or not target.exists() or not target.is_file():
            self._json({"error": "artifact not found"}, status=404)
            return
        if target.stat().st_size > 2_000_000:
            self._json({"error": "artifact too large to preview"}, status=413)
            return
        text = target.read_text(encoding="utf-8", errors="replace")
        self._json({"path": target.relative_to(workspace.root).as_posix(), "content": text[:200_000]})

    def _hardware_verification_block(self, workspace) -> dict[str, object] | None:
        status = hardware_verification_status(workspace)
        if not status["ready"] or status["verified"]:
            return None
        return {
            "error": "进入下一步前需要人工核查硬件解析结果",
            "hardware_verification_required": True,
            "hardware_verification": status,
        }

    def _json(self, data: object, status: int = 200) -> None:
        body = dumps_pretty(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body_bytes(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0") or "0")
        return self.rfile.read(length)

    def _read_json_body(self) -> dict[str, object]:
        body = self._read_body_bytes()
        if not body.strip():
            return {}
        return json.loads(body.decode("utf-8"))


def _catalog(path: Path):
    if path.exists():
        return load_st_catalog(path)
    catalog = build_st_catalog()
    catalog.write(path)
    return catalog


def _catalog_dict(path: Path) -> dict[str, object]:
    return _catalog(path).to_dict()


def _read_report(output_dir: Path, name: str) -> dict[str, object] | None:
    allowed = {
        "build": "build_report.json",
        "static_quality": "static_quality_report.json",
        "flash": "flash_report.json",
        "serial_debug": "serial_debug_report.json",
        "runtime_log_gate": "runtime_log_gate_report.json",
        "verify": "verify_report.json",
    }
    if name not in allowed:
        return None
    path = first_existing_path(latest_report_path(output_dir, name), output_dir / allowed[name])
    return _read_json(path) if path else None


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


def prepare_opencode_terminal_launcher(repo_root: Path, workspace) -> dict[str, object]:
    repo_root = repo_root.resolve()
    project_dir = (workspace.output_dir / "stm32_project").resolve()
    if not project_dir.exists() or not project_dir.is_dir():
        raise FileNotFoundError("当前项目还没有 output/stm32_project，请先初始化模板或完成工程准备。")
    run_script = (repo_root / "scripts" / "run_opencode.sh").resolve()
    if not run_script.exists():
        raise FileNotFoundError(f"未找到代码智能体启动脚本：{run_script}")
    script_path = (workspace.root / "open_code_agent.sh").resolve()
    if not _within(script_path, workspace.root):
        raise ValueError("代码智能体启动脚本路径超出项目目录")
    session_state_path = code_agent_session_state_path(workspace).resolve()
    if not _within(session_state_path, workspace.root):
        raise ValueError("代码智能体会话状态路径超出项目目录")
    script = _opencode_launcher_script(repo_root, project_dir, session_state_path)
    script_path.write_text(script, encoding="utf-8")
    script_path.chmod(script_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return {
        "script": str(script_path),
        "project_dir": str(project_dir),
        "repo_root": str(repo_root),
        "session_state": str(session_state_path),
        "manual_command": f"bash {shlex.quote(str(script_path))}",
    }


def open_opencode_terminal(repo_root: Path, workspace, catalog_path: Path | None = None) -> dict[str, object]:
    project_dir = (workspace.output_dir / "stm32_project").resolve()
    initialized: dict[str, object] | None = None
    if not project_dir.exists() and catalog_path is not None:
        initialized = initialize_project_template(workspace, catalog_path)
        if initialized.get("status") != "ready":
            return {
                "status": "manual",
                "message": f"当前项目还没有 output/stm32_project，自动恢复工程基座失败：{initialized.get('reason') or initialized.get('template') or '未知原因'}。",
                "template": initialized,
            }
    launcher = prepare_opencode_terminal_launcher(repo_root, workspace)
    if initialized:
        launcher["initialized_project"] = initialized
    terminal = _find_default_terminal()
    if not terminal:
        return {
            **launcher,
            "status": "manual",
            "message": "未检测到系统默认图形终端 xdg-terminal-exec，请在系统终端中手动执行 manual_command。",
        }
    command = _default_terminal_command(
        terminal,
        Path(str(launcher["script"])),
        Path(str(launcher["project_dir"])),
    )
    env = os.environ.copy()
    env["EMBEDDED_AGENT_ROOT"] = str(launcher["repo_root"])
    try:
        subprocess.Popen(
            command,
            cwd=str(launcher["project_dir"]),
            env=env,
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        return {
            **launcher,
            "status": "manual",
            "terminal": terminal,
            "terminal_command": command,
            "message": f"启动图形终端失败：{exc}。请手动执行 manual_command。",
        }
    return {
        **launcher,
        "status": "opened",
        "terminal": terminal,
        "terminal_command": command,
        "message": "代码智能体终端已打开。",
    }


def _opencode_launcher_script(repo_root: Path, project_dir: Path, session_state_path: Path) -> str:
    return "\n".join(
        [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"PROJECT_DIR={shlex.quote(str(project_dir))}",
            f"EMBEDDED_AGENT_ROOT={shlex.quote(str(repo_root))}",
            f"SESSION_STATE_FILE={shlex.quote(str(session_state_path))}",
            'cd "$PROJECT_DIR"',
            "export EMBEDDED_AGENT_ROOT",
            'PYTHON="$EMBEDDED_AGENT_ROOT/.venv/bin/python"',
            'if [[ ! -x "$PYTHON" ]]; then PYTHON="$(command -v python3 || true)"; fi',
            'RUNNER="$EMBEDDED_AGENT_ROOT/scripts/run_opencode.sh"',
            "",
            "session_list_json() {",
            '  "$RUNNER" session list --format json --max-count 200 2>/dev/null || true',
            "}",
            "",
            "code_agent_pick_session() {",
            '  [[ -n "$PYTHON" ]] || return 0',
            '  local tmp; tmp="$(mktemp)"',
            '  session_list_json > "$tmp"',
            '  "$PYTHON" - "$PROJECT_DIR" "$SESSION_STATE_FILE" "$tmp" <<\'PY\'',
            "import json, os, sys",
            "project_dir = os.path.realpath(sys.argv[1])",
            "state_file = sys.argv[2]",
            "list_file = sys.argv[3]",
            "try:",
            "    sessions = json.loads(open(list_file, encoding='utf-8').read() or '[]')",
            "except Exception:",
            "    sessions = []",
            "valid = [s for s in sessions if os.path.realpath(str(s.get('directory') or '')) == project_dir and s.get('id')]",
            "state_exists = os.path.exists(state_file)",
            "state = {}",
            "if state_exists:",
            "    try:",
            "        state = json.loads(open(state_file, encoding='utf-8').read() or '{}')",
            "    except Exception:",
            "        state = {}",
            "    if state.get('cleared') is True and not state.get('session_id'):",
            "        print('')",
            "        raise SystemExit(0)",
            "    session_id = str(state.get('session_id') or '')",
            "    if session_id and any(str(s.get('id')) == session_id for s in valid):",
            "        print(session_id)",
            "        raise SystemExit(0)",
            "    if session_id:",
            "        print('')",
            "        raise SystemExit(0)",
            "valid.sort(key=lambda s: int(s.get('updated') or s.get('created') or 0), reverse=True)",
            "print(str(valid[0].get('id')) if valid else '')",
            "PY",
            '  rm -f "$tmp"',
            "}",
            "",
            "code_agent_record_session() {",
            '  [[ -n "$PYTHON" ]] || return 0',
            '  local previous_id="${1:-}"',
            '  local launch_ms="${2:-0}"',
            '  local tmp; tmp="$(mktemp)"',
            '  session_list_json > "$tmp"',
            '  "$PYTHON" - "$PROJECT_DIR" "$SESSION_STATE_FILE" "$tmp" "$previous_id" "$launch_ms" <<\'PY\'',
            "import json, os, sys, time",
            "project_dir = os.path.realpath(sys.argv[1])",
            "state_file = sys.argv[2]",
            "list_file = sys.argv[3]",
            "previous_id = sys.argv[4]",
            "try:",
            "    launch_ms = int(sys.argv[5])",
            "except Exception:",
            "    launch_ms = 0",
            "state_cleared = False",
            "try:",
            "    state = json.loads(open(state_file, encoding='utf-8').read() or '{}') if os.path.exists(state_file) else {}",
            "    state_cleared = state.get('cleared') is True and not state.get('session_id')",
            "except Exception:",
            "    state_cleared = False",
            "try:",
            "    sessions = json.loads(open(list_file, encoding='utf-8').read() or '[]')",
            "except Exception:",
            "    sessions = []",
            "valid = [s for s in sessions if os.path.realpath(str(s.get('directory') or '')) == project_dir and s.get('id')]",
            "valid.sort(key=lambda s: int(s.get('updated') or s.get('created') or 0), reverse=True)",
            "recent = [s for s in valid if int(s.get('updated') or s.get('created') or 0) >= max(0, launch_ms - 1000)]",
            "chosen = recent[0] if recent else None",
            "if chosen is None and previous_id:",
            "    chosen = next((s for s in valid if str(s.get('id')) == previous_id), None)",
            "if chosen is None and not previous_id and valid and not state_cleared:",
            "    chosen = valid[0]",
            "os.makedirs(os.path.dirname(state_file), exist_ok=True)",
            "if chosen:",
            "    payload = {",
            "        'session_id': str(chosen.get('id')),",
            "        'directory': project_dir,",
            "        'title': chosen.get('title') or '',",
            "        'updated': chosen.get('updated'),",
            "        'recorded_at': int(time.time() * 1000),",
            "    }",
            "else:",
            "    payload = {",
            "        'session_id': '',",
            "        'cleared': True,",
            "        'directory': project_dir,",
            "        'reason': 'no_project_session_after_tui_exit',",
            "        'recorded_at': int(time.time() * 1000),",
            "    }",
            "with open(state_file, 'w', encoding='utf-8') as f:",
            "    json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)",
            "    f.write('\\n')",
            "PY",
            '  rm -f "$tmp"',
            "}",
            "",
            'if [[ -n "$PYTHON" ]]; then',
            '  LAUNCH_STARTED_MS="$("$PYTHON" - <<\'PY\'',
            "import time",
            "print(int(time.time() * 1000))",
            "PY",
            ')"',
            "else",
            '  LAUNCH_STARTED_MS="0"',
            "fi",
            'AGENT_ARGS=("$@")',
            'RESTORED_SESSION=""',
            'if [[ "$#" -eq 0 ]]; then',
            '  RESTORED_SESSION="$(code_agent_pick_session || true)"',
            '  if [[ -n "$RESTORED_SESSION" ]]; then',
            '    AGENT_ARGS=(--session "$RESTORED_SESSION")',
            '    echo "[embedded-agent] 已恢复本工程上次代码智能体会话：$RESTORED_SESSION"',
            "  else",
            '    echo "[embedded-agent] 未找到可恢复会话，将打开新的工程会话。"',
            "  fi",
            "fi",
            "",
            'echo "[embedded-agent] 工程目录：$PROJECT_DIR"',
            'echo "[embedded-agent] 工具根目录：$EMBEDDED_AGENT_ROOT"',
            'echo "[embedded-agent] 会话状态：$SESSION_STATE_FILE"',
            'echo "[embedded-agent] 启动代码智能体，退出后将保留当前终端。"',
            "set +e",
            '"$RUNNER" "${AGENT_ARGS[@]}"',
            "status=$?",
            "set -e",
            'code_agent_record_session "$RESTORED_SESSION" "$LAUNCH_STARTED_MS" || true',
            'echo ""',
            'echo "[embedded-agent] 代码智能体已退出，状态码：$status"',
            'echo "[embedded-agent] 可在此终端继续查看输出，或再次执行项目启动脚本。"',
            'exec "${SHELL:-/bin/bash}"',
            "",
        ]
    )


def _find_default_terminal() -> str:
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return ""
    return shutil.which("xdg-terminal-exec") or ""


def _default_terminal_command(terminal: str, script_path: Path, project_dir: Path) -> list[str]:
    return [terminal, f"--dir={project_dir}", "--hold", "--", str(script_path)]


def _is_local_client(host: str) -> bool:
    value = str(host or "").strip().lower()
    return value in {"127.0.0.1", "::1", "localhost"} or value.startswith("127.") or value.startswith("::ffff:127.")


def _multipart_files(body: bytes, content_type: str) -> list[tuple[str, bytes]]:
    match = re.search(r'boundary="?([^";]+)"?', content_type)
    if not match:
        raise ValueError("missing multipart boundary")
    boundary = match.group(1).encode("utf-8")
    delimiter = b"--" + boundary
    files: list[tuple[str, bytes]] = []
    for part in body.split(delimiter):
        if not part or part in {b"--\r\n", b"--", b"\r\n"}:
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"--\r\n"):
            part = part[:-4]
        elif part.endswith(b"--"):
            part = part[:-2]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if b"\r\n\r\n" not in part:
            continue
        header_blob, data = part.split(b"\r\n\r\n", 1)
        headers = header_blob.decode("utf-8", errors="replace")
        disposition = next((line for line in headers.splitlines() if line.lower().startswith("content-disposition:")), "")
        filename_match = re.search(r'filename="([^"]*)"', disposition)
        if not filename_match or not filename_match.group(1):
            continue
        files.append((filename_match.group(1), data))
    return files
