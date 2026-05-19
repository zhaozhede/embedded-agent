/* ── State ─────────────────────────────── */

const state = {
  catalog: null,
  family: "",
  query: "",
  projects: [],
  manuals: [],
  activeProject: "",
  projectState: null,
  projectDetailMode: localStorage.getItem("projectDetailMode") || "human",
  projectWorkStatusHistory: [],
  boardLiveStatus: null,
  pendingProjectFiles: [],
};

const parseConsoleState = {
  status: "idle",
  prompt: "",
  hardware: "",
  reasoning: "",
  content: "",
  log: "",
  timeline: [],
  timelineActive: {},
  selectedTimelineIndex: -1,
  selectedTimelineId: "",
  nextTimelineId: 1,
  detailPinned: false,
};

const generateConsoleState = {
  status: "idle",
  prompt: "",
  terminal: "",
  reasoning: "",
  content: "",
  log: "",
  timeline: [],
  timelineActive: {},
  selectedTimelineIndex: -1,
  selectedTimelineId: "",
  nextTimelineId: 1,
  detailPinned: false,
};

const repairDialogState = {
  status: "idle",
  log: "",
  pendingUser: "",
  serialLog: "",
  serialStatus: "未读取",
};

const PARSE_CONSOLE_AUTO_RESUME_MS = 10000;
const PARSE_CONSOLE_PANE_IDS = [
  "parseConsoleTimeline",
];
const parseConsoleScrollState = Object.fromEntries(
  PARSE_CONSOLE_PANE_IDS.map((id) => [id, {
    programmatic: false,
    userLocked: false,
    lastUserScrollAt: 0,
    resumeTimer: null,
  }])
);

const GENERATE_CONSOLE_AUTO_RESUME_MS = 10000;
const GENERATE_CONSOLE_PANE_IDS = [
  "generateConsoleTimeline",
];
const generateConsoleScrollState = Object.fromEntries(
  GENERATE_CONSOLE_PANE_IDS.map((id) => [id, {
    programmatic: false,
    userLocked: false,
    lastUserScrollAt: 0,
    resumeTimer: null,
  }])
);
const generateEventLogScrollState = {
  programmatic: false,
  userLocked: false,
  lastUserScrollAt: 0,
  lastManualInputAt: 0,
  resumeTimer: null,
  scrollToken: 0,
};

const CHAT_AUTO_RESUME_MS = 10000;
const CHAT_LOG_IDS = ["chatDialogLog"];
const chatScrollStates = Object.fromEntries(
  CHAT_LOG_IDS.map((id) => [id, {
    streaming: false,
    programmatic: false,
    userLocked: false,
    lastUserScrollAt: 0,
    resumeTimer: null,
  }])
);

const BOARD_LIVE_STATUS_VISIBLE_INTERVAL_MS = 1000;
const BOARD_LIVE_STATUS_HIDDEN_INTERVAL_MS = 5000;
const CHAT_STREAM_RENDER_DELAY_MS = 120;
const CONSOLE_STORAGE_VERSION = 2;
const CONSOLE_TEXT_STORAGE_LIMIT = 700000;
const CONSOLE_TIMELINE_STORAGE_LIMIT = 260;
const CONSOLE_TIMELINE_ITEM_TEXT_LIMIT = 70000;
let boardLiveStatusTimer = null;
let boardLiveStatusSignature = "";
let boardLiveStatusRequestId = 0;
let boardLiveStatusPollingStarted = false;
let boardLiveStatusInFlight = false;
let boardLiveStatusRefreshQueued = false;
let generateStreamActive = false;
let repairStreamActive = false;

const $ = (id) => document.getElementById(id);

/* ── HTTP helpers ──────────────────────── */

async function getJson(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  return data;
}

async function postJson(url, payload = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderMarkdown(value) {
  const source = String(value ?? "").replace(/\r\n/g, "\n");
  if (!source.trim()) return "";
  const parts = [];
  let cursor = 0;
  while (cursor < source.length) {
    const fenceStart = source.indexOf("```", cursor);
    if (fenceStart < 0) {
      parts.push(renderMarkdownText(source.slice(cursor)));
      break;
    }
    if (fenceStart > cursor) {
      parts.push(renderMarkdownText(source.slice(cursor, fenceStart)));
    }
    const afterFence = fenceStart + 3;
    const firstNewline = source.indexOf("\n", afterFence);
    if (firstNewline < 0) {
      parts.push(`<pre><code>${escapeHtml(source.slice(afterFence))}</code></pre>`);
      break;
    }
    const language = source.slice(afterFence, firstNewline).trim();
    const codeStart = firstNewline + 1;
    const fenceEnd = source.indexOf("```", codeStart);
    const code = fenceEnd < 0 ? source.slice(codeStart) : source.slice(codeStart, fenceEnd);
    const className = language ? ` class="language-${escapeHtml(language)}"` : "";
    parts.push(`<pre><code${className}>${escapeHtml(code)}</code></pre>`);
    if (fenceEnd < 0) break;
    cursor = fenceEnd + 3;
  }
  return parts.join("");
}

function renderMarkdownText(value) {
  const lines = String(value ?? "").split("\n");
  const blocks = [];
  let paragraph = [];
  let listType = "";
  let listItems = [];

  const flushParagraph = () => {
    if (!paragraph.length) return;
    blocks.push(`<p>${paragraph.map(renderInlineMarkdown).join("<br>")}</p>`);
    paragraph = [];
  };
  const flushList = () => {
    if (!listItems.length) return;
    const tag = listType === "ol" ? "ol" : "ul";
    blocks.push(`<${tag}>${listItems.map((item) => `<li>${renderInlineMarkdown(item)}</li>`).join("")}</${tag}>`);
    listType = "";
    listItems = [];
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const trimmed = line.trim();
    if (!trimmed) {
      flushParagraph();
      flushList();
      continue;
    }
    if (isMarkdownTableRow(trimmed) && isMarkdownTableSeparator(lines[index + 1] || "")) {
      flushParagraph();
      flushList();
      const tableLines = [trimmed, lines[index + 1].trim()];
      index += 2;
      while (index < lines.length && isMarkdownTableRow(lines[index].trim())) {
        tableLines.push(lines[index].trim());
        index += 1;
      }
      index -= 1;
      blocks.push(renderMarkdownTable(tableLines));
      continue;
    }
    const heading = trimmed.match(/^(#{1,6})\s+(.+)$/);
    if (heading) {
      flushParagraph();
      flushList();
      const level = Math.min(6, heading[1].length);
      blocks.push(`<h${level}>${renderInlineMarkdown(heading[2])}</h${level}>`);
      continue;
    }
    const unordered = trimmed.match(/^[-*+]\s+(.+)$/);
    if (unordered) {
      flushParagraph();
      if (listType && listType !== "ul") flushList();
      listType = "ul";
      listItems.push(unordered[1]);
      continue;
    }
    const ordered = trimmed.match(/^\d+[.)]\s+(.+)$/);
    if (ordered) {
      flushParagraph();
      if (listType && listType !== "ol") flushList();
      listType = "ol";
      listItems.push(ordered[1]);
      continue;
    }
    const quote = trimmed.match(/^>\s?(.*)$/);
    if (quote) {
      flushParagraph();
      flushList();
      blocks.push(`<blockquote>${renderInlineMarkdown(quote[1])}</blockquote>`);
      continue;
    }
    flushList();
    paragraph.push(line);
  }
  flushParagraph();
  flushList();
  return blocks.join("");
}

function isMarkdownTableRow(line) {
  const trimmed = String(line || "").trim();
  return trimmed.includes("|") && /^\|?.+\|.+\|?$/.test(trimmed);
}

function isMarkdownTableSeparator(line) {
  const cells = splitMarkdownTableRow(line);
  return cells.length >= 2 && cells.every((cell) => /^:?-{3,}:?$/.test(cell.trim()));
}

function splitMarkdownTableRow(line) {
  let trimmed = String(line || "").trim();
  if (!trimmed.includes("|")) return [];
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
  return trimmed.split("|").map((cell) => cell.trim());
}

function tableAlignment(cell) {
  const trimmed = cell.trim();
  if (trimmed.startsWith(":") && trimmed.endsWith(":")) return "center";
  if (trimmed.endsWith(":")) return "right";
  if (trimmed.startsWith(":")) return "left";
  return "";
}

function renderMarkdownTable(lines) {
  const header = splitMarkdownTableRow(lines[0]);
  const alignment = splitMarkdownTableRow(lines[1]).map(tableAlignment);
  const rows = lines.slice(2).map(splitMarkdownTableRow);
  const colCount = Math.max(header.length, ...rows.map((row) => row.length), 0);
  const renderCell = (tag, value, index) => {
    const align = alignment[index] ? ` style="text-align:${alignment[index]}"` : "";
    return `<${tag}${align}>${renderInlineMarkdown(value || "")}</${tag}>`;
  };
  const head = `<thead><tr>${Array.from({ length: colCount }, (_, index) => renderCell("th", header[index], index)).join("")}</tr></thead>`;
  const bodyRows = rows.map((row) => `<tr>${Array.from({ length: colCount }, (_, index) => renderCell("td", row[index], index)).join("")}</tr>`).join("");
  return `<div class="markdown-table-wrap"><table>${head}<tbody>${bodyRows}</tbody></table></div>`;
}

function renderInlineMarkdown(value) {
  const escaped = escapeHtml(value);
  let cursor = 0;
  let html = "";
  const codePattern = /`([^`]+)`/g;
  let match;
  while ((match = codePattern.exec(escaped)) !== null) {
    html += renderInlineText(escaped.slice(cursor, match.index));
    html += `<code>${match[1]}</code>`;
    cursor = match.index + match[0].length;
  }
  html += renderInlineText(escaped.slice(cursor));
  return html;
}

function renderInlineText(value) {
  return value
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/__([^_]+)__/g, "<strong>$1</strong>")
    .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
}

function setMarkdownContent(node, value) {
  if (!node) return;
  node.dataset.raw = String(value ?? "");
  node.innerHTML = renderMarkdown(node.dataset.raw);
}

let confirmResolve = null;
let hardwareVerifyResolve = null;

function showError(error) {
  const message = error?.message || String(error);
  const output = $("projectOutput");
  if (output) output.textContent = message;
  setProjectWorkStatus("操作失败", message, "failed");
}

function showConfirm(message) {
  return new Promise((resolve) => {
    confirmResolve = resolve;
    $("confirmMessage").textContent = message;
    $("confirmDialog").removeAttribute("hidden");
  });
}

function hideConfirm(confirmed) {
  $("confirmDialog").setAttribute("hidden", "");
  if (confirmResolve) {
    confirmResolve(confirmed);
    confirmResolve = null;
  }
}

function formatBytes(value) {
  const bytes = Number(value || 0);
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function hardwareVerification(projectState = state.projectState) {
  return projectState?.hardware_verification || {};
}

async function ensureHardwareVerifiedForNextStep(nextLabel) {
  if (!state.projectState || !projectHasHardwareArtifacts(state.projectState)) return true;
  const verification = hardwareVerification(state.projectState);
  if (verification.verified) return true;
  if (!verification.ready) {
    setProjectWorkStatus("硬件核查不可用", requirementsMissingText({ missing: verification.missing || [] }), "warning");
    openParseConsole();
    return false;
  }
  return showHardwareVerificationDialog(nextLabel);
}

function showHardwareVerificationDialog(nextLabel = "下一步") {
  return new Promise((resolve) => {
    hardwareVerifyResolve = resolve;
    const verification = hardwareVerification();
    $("hardwareVerifyTitle").textContent = `确认硬件解析结果：${state.activeProject || "-"}`;
    $("hardwareVerifyMessage").textContent =
      `即将进入「${nextLabel}」。请先核查 board_profile.json、pin_map.json、hardware_knowledge.md 以及 Excel 协议解析产物与真实资料一致。`;
    $("hardwareVerifyInput").value = "";
    $("hardwareVerifyOk").disabled = true;
    props("hardwareVerifyPreview", "textContent", "点击左侧“预览”查看内容。");
    renderHardwareVerifyArtifactList(verification);
    $("hardwareVerifyDialog")?.removeAttribute("hidden");
    $("hardwareVerifyInput")?.focus();
  });
}

function renderHardwareVerifyArtifactList(verification) {
  const root = $("hardwareVerifyArtifactList");
  if (!root) return;
  const artifacts = verification?.artifacts || [];
  const missing = verification?.missing || [];
  const rows = [
    ...artifacts.map((item) => ({ ...item, missing: false })),
    ...missing.map((path) => ({ path, missing: true, required: true, bytes: 0, sha256: "" })),
  ];
  if (!rows.length) {
    root.innerHTML = `<li><div><strong>暂无硬件解析产物</strong><span>请先完成资料解析。</span></div></li>`;
    return;
  }
  root.innerHTML = rows.map((item) => `
    <li>
      <div>
        <strong>${escapeHtml(item.path || "-")}</strong>
        <span>${item.missing ? "缺失" : `${item.required ? "必核查" : "参考"} · ${escapeHtml(item.note || item.kind || "text")} · ${formatBytes(item.bytes)} · ${escapeHtml(String(item.sha256 || "").slice(0, 12))}`}</span>
      </div>
      ${item.missing ? "" : `<button type="button" class="text-btn" data-hardware-preview="${escapeHtml(item.path)}">预览</button>`}
    </li>
  `).join("");
  root.querySelectorAll("[data-hardware-preview]").forEach((button) => {
    button.addEventListener("click", () => previewHardwareArtifact(button.dataset.hardwarePreview || "").catch(showError));
  });
}

async function previewHardwareArtifact(path) {
  const name = activeProjectName();
  if (!name || !path) return;
  props("hardwareVerifyPreview", "textContent", "读取中...");
  const data = await getJson(`/api/projects/${encodeURIComponent(name)}/artifact?path=${encodeURIComponent(path)}`);
  props("hardwareVerifyPreview", "textContent", `# ${data.path}\n\n${data.content || ""}`);
}

function closeHardwareVerificationDialog(result = false) {
  $("hardwareVerifyDialog")?.setAttribute("hidden", "");
  if (hardwareVerifyResolve) {
    hardwareVerifyResolve(result);
    hardwareVerifyResolve = null;
  }
}

async function confirmHardwareVerificationDialog() {
  const name = activeProjectName();
  if (!name) return;
  $("hardwareVerifyOk").disabled = true;
  try {
    const data = await postJson(`/api/projects/${encodeURIComponent(name)}/hardware-verification`, { confirm: "yes" });
    state.projectState = data.state;
    renderProjectState(data.state);
    setProjectWorkStatus("硬件解析已人工确认", "已记录核查状态，可进入下一步", "done");
    closeHardwareVerificationDialog(true);
  } catch (error) {
    $("hardwareVerifyOk").disabled = $("hardwareVerifyInput").value.trim().toLowerCase() !== "yes";
    throw error;
  }
}

function statusText(report) {
  if (!report) return "missing";
  return report.status || "unknown";
}

function boardPreflightStatusLabel(status) {
  const labels = {
    passed: "通过",
    warning: "有警告",
    failed: "失败",
    running: "执行中",
  };
  return labels[status] || status || "未知";
}

function statusLabel(status) {
  const labels = {
    passed: "全部通过",
    build_passed: "构建通过",
    build_failed: "构建失败",
    flash_failed: "烧录失败",
    verify_failed: "验证失败",
    template_initialized: "模板已初始化",
    stm32_project_removed: "已回退工程",
    generated_cleared: "生成内容已清理",
  };
  return labels[status] || status || "未知";
}

function serialStatusLabel(status) {
  const labels = {
    usable: "已接入",
    present_but_unusable: "已接入但不可打开",
    missing: "未接入",
    not_checked: "未检测",
  };
  return labels[status] || status || "未知";
}

function formatTokenCount(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return Number(value).toLocaleString();
}

function formatCacheRatio(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return `${Math.round(Number(value) * 1000) / 10}%`;
}

function formatWriteModes(modes = {}) {
  const labels = {
    patch_apply: "小补丁",
    full_file_create: "完整新建",
    full_file_replace: "完整覆盖",
    unknown: "未知",
  };
  const parts = Object.entries(modes || {}).map(([key, count]) => `${labels[key] || key} ${count}`);
  return parts.length ? parts.join(" / ") : "-";
}

function codeAgentLabel(backend) {
  const value = String(backend || "").toLowerCase();
  if (value === "opencode" || value === "open_code") return "代码智能体";
  if (value === "deepseek") return "DeepSeek";
  if (value === "kimi") return "Kimi";
  return backend || "代码生成智能体";
}

function flashMethodStatusLabel(status, method = "", compact = false) {
  if (method === "UART Bootloader" && status === "possible") {
    return compact ? "需BOOT0" : "串口可见，需 BOOT0";
  }
  const labels = {
    available: "可用",
    possible: "可能",
    tool_ready: "未接入",
    needs_permission: "需权限",
  };
  return labels[status] || status || "未知";
}

function flashMethodName(method, compact = false) {
  if (!compact) return method;
  const names = {
    "SWD/ST-Link": "SWD",
    "SWD/CMSIS-DAP": "DAP",
    "SWD/J-Link": "J-Link",
    "UART Bootloader": "UART",
    "USB DFU": "DFU",
  };
  return names[method] || method;
}

function flashMethodDisplay(item, compact = false) {
  const label = flashMethodStatusLabel(item.status, item.method, compact);
  const method = flashMethodName(item.method, compact);
  return label ? `${method}(${label})` : method;
}

function serialPortDisplay(device) {
  const value = String(device || "");
  if (value.startsWith("/dev/serial/by-id/")) {
    return value
      .slice("/dev/serial/by-id/".length)
      .replace(/-if\d+-port\d+$/, "");
  }
  return value;
}

async function refreshBoardLiveStatus() {
  if (boardLiveStatusInFlight) {
    boardLiveStatusRefreshQueued = true;
    return;
  }
  boardLiveStatusInFlight = true;
  try {
    do {
      boardLiveStatusRefreshQueued = false;
      const requestId = ++boardLiveStatusRequestId;
      try {
        const status = await getJson("/api/board-live-status");
        if (requestId !== boardLiveStatusRequestId) return;
        state.boardLiveStatus = status;
        renderBoardLiveStatus(status);
      } catch (error) {
        if (requestId !== boardLiveStatusRequestId) return;
        renderBoardLiveStatus(null, error?.message || String(error));
      }
    } while (boardLiveStatusRefreshQueued);
  } finally {
    boardLiveStatusInFlight = false;
  }
}

function boardLiveStatusInterval() {
  return document.hidden ? BOARD_LIVE_STATUS_HIDDEN_INTERVAL_MS : BOARD_LIVE_STATUS_VISIBLE_INTERVAL_MS;
}

function scheduleBoardLiveStatusRefresh(delay = boardLiveStatusInterval()) {
  if (boardLiveStatusTimer) clearTimeout(boardLiveStatusTimer);
  boardLiveStatusTimer = setTimeout(async () => {
    await refreshBoardLiveStatus();
    scheduleBoardLiveStatusRefresh();
  }, delay);
}

function startBoardLiveStatusPolling() {
  if (!$("topbarFlashStatus") || !$("topbarSerialStatus")) return;
  if (boardLiveStatusPollingStarted) return;
  boardLiveStatusPollingStarted = true;
  refreshBoardLiveStatus();
  scheduleBoardLiveStatusRefresh();
  window.addEventListener("focus", () => {
    refreshBoardLiveStatus();
    scheduleBoardLiveStatusRefresh();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshBoardLiveStatus();
    scheduleBoardLiveStatusRefresh();
  });
}

function renderBoardLiveStatus(status, error = "") {
  const flashEl = $("topbarFlashStatus");
  const serialEl = $("topbarSerialStatus");
  if (!flashEl || !serialEl) return;
  if (!status) {
    boardLiveStatusSignature = "";
    setHardwarePill(flashEl, "烧录：检测失败", "missing");
    setHardwarePill(serialEl, error ? `串口：${error}` : "串口：检测失败", "missing");
    renderParseConsole();
    return;
  }
  const signature = JSON.stringify({
    flash: (status.flash_methods || []).map((item) => [item.method, item.status, item.tools]),
    serial: (status.serial?.ports || []).map((item) => [item.device, item.openable, item.error]),
    serialStatus: status.serial?.status,
  });
  if (signature === boardLiveStatusSignature) {
    renderParseConsole();
    return;
  }
  boardLiveStatusSignature = signature;

  const methods = status.flash_methods || [];
  const boardMethods = methods.filter((item) => ["available", "possible", "needs_permission"].includes(item.status));
  const toolReadyMethods = methods.filter((item) => item.status === "tool_ready");
  const shownMethods = boardMethods.length ? boardMethods : toolReadyMethods;
  const flashText = shownMethods.length
    ? `烧录：${shownMethods.map((item) => flashMethodDisplay(item, true)).join(" / ")}`
    : "烧录：未检测到板端接口";
  const flashFullText = shownMethods.length
    ? `烧录：${shownMethods.map((item) => flashMethodDisplay(item)).join(" / ")}`
    : flashText;
  const flashKind = boardMethods.some((item) => ["available", "possible"].includes(item.status))
    ? "ok"
    : boardMethods.length || toolReadyMethods.length
      ? "warning"
      : "missing";

  const serial = status.serial || {};
  const openablePorts = (serial.ports || []).filter((item) => item.openable);
  const serialText = openablePorts.length
    ? `串口：${openablePorts.map((item) => serialPortDisplay(item.device)).join(" / ")}`
    : `串口：${serialStatusLabel(serial.status || "missing")}`;
  const serialFullText = openablePorts.length
    ? `串口：${openablePorts.map((item) => item.device).join(" / ")}`
    : serialText;
  const serialKind = serial.status === "usable" ? "ok" : serial.status === "present_but_unusable" ? "warning" : "missing";

  setHardwarePill(flashEl, flashText, flashKind);
  setHardwarePill(serialEl, serialText, serialKind);
  const toolReadyText = boardMethods.length && toolReadyMethods.length
    ? `\n工具已安装但未接入：${toolReadyMethods.map((item) => item.method).join(" / ")}`
    : "";
  const title = `更新时间：${status.generated_at || "-"}\n${flashFullText}\n${serialFullText}${toolReadyText}`;
  flashEl.title = title;
  serialEl.title = title;
  renderParseConsole();
}

function setHardwarePill(el, text, kind) {
  el.textContent = text;
  el.className = `hardware-pill status-${kind || "unknown"}`;
}

function pathTail(path) {
  if (!path) return "-";
  const parts = path.split("/");
  return parts.slice(-3).join("/");
}

function activeProjectName() {
  return state.activeProject || "";
}

function consoleStorageKey(kind, projectName = activeProjectName()) {
  return projectName ? `embeddedConsole:${kind}:${projectName}:v${CONSOLE_STORAGE_VERSION}` : "";
}

function trimStoredText(value, limit = CONSOLE_TEXT_STORAGE_LIMIT) {
  const text = String(value || "");
  return text.length > limit ? text.slice(-limit) : text;
}

function serializeTimeline(timeline, itemLimit = CONSOLE_TIMELINE_STORAGE_LIMIT, textLimit = CONSOLE_TIMELINE_ITEM_TEXT_LIMIT) {
  return (timeline || []).slice(-itemLimit).map((item) => ({
    id: item.id || "",
    type: item.type || "status",
    title: item.title || "",
    text: trimStoredText(item.text || "", textLimit),
    preview: trimStoredText(item.preview || "", 2000),
    meta: slimTimelineMeta(item.meta || {}),
    time: item.time || "",
    activeKey: item.activeKey || "",
  }));
}

function slimTimelineMeta(meta) {
  const kept = {};
  const keys = [
    "kind", "raw_type", "phase", "batch", "tool", "target", "status", "action",
    "summary", "label", "elapsed_seconds", "round", "title", "backend", "count",
  ];
  for (const key of keys) {
    if (meta[key] !== undefined && meta[key] !== null) kept[key] = meta[key];
  }
  if (meta.detail) kept.detail = trimStoredText(meta.detail, 12000);
  if (Array.isArray(meta.files)) kept.files = meta.files.slice(0, 120);
  if (Array.isArray(meta.records)) kept.records = meta.records.slice(0, 120);
  return kept;
}

function safeWriteLocalStorage(key, value) {
  if (!key) return;
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    try {
      const slim = {
        ...value,
        prompt: trimStoredText(value.prompt || "", 120000),
        terminal: trimStoredText(value.terminal || "", 120000),
        reasoning: trimStoredText(value.reasoning || "", 120000),
        content: trimStoredText(value.content || "", 120000),
        log: trimStoredText(value.log || "", 120000),
        timeline: serializeTimeline(value.timeline || [], 120, 24000),
      };
      localStorage.setItem(key, JSON.stringify(slim));
    } catch {
      // Browser storage is best-effort; source logs are still written under the project output directory.
    }
  }
}

function saveParseConsoleState(projectName = activeProjectName()) {
  const key = consoleStorageKey("parse", projectName);
  if (!key) return;
  safeWriteLocalStorage(key, {
    status: parseConsoleState.status || "idle",
    prompt: trimStoredText(parseConsoleState.prompt),
    reasoning: trimStoredText(parseConsoleState.reasoning),
    content: trimStoredText(parseConsoleState.content),
    log: trimStoredText(parseConsoleState.log),
    timeline: serializeTimeline(parseConsoleState.timeline),
    nextTimelineId: parseConsoleState.nextTimelineId || 1,
  });
}

function saveGenerateConsoleState(projectName = activeProjectName()) {
  const key = consoleStorageKey("generate", projectName);
  if (!key) return;
  safeWriteLocalStorage(key, {
    status: generateConsoleState.status || "idle",
    prompt: trimStoredText(generateConsoleState.prompt),
    terminal: trimStoredText(generateConsoleState.terminal),
    reasoning: trimStoredText(generateConsoleState.reasoning),
    content: trimStoredText(generateConsoleState.content),
    log: trimStoredText(generateConsoleState.log),
    timeline: serializeTimeline(generateConsoleState.timeline),
    nextTimelineId: generateConsoleState.nextTimelineId || 1,
  });
}

function saveRepairDialogState(projectName = activeProjectName()) {
  const key = consoleStorageKey("repair", projectName);
  if (!key) return;
  safeWriteLocalStorage(key, {
    status: repairDialogState.status || "idle",
    log: trimStoredText(repairDialogState.log),
    serialLog: trimStoredText(repairDialogState.serialLog, 200000),
    serialStatus: repairDialogState.serialStatus || "未读取",
  });
}

function restoreConsoleStates(projectName = activeProjectName()) {
  restoreParseConsoleState(projectName);
  restoreGenerateConsoleState(projectName);
  restoreRepairDialogState(projectName);
}

function restoreParseConsoleState(projectName = activeProjectName()) {
  const raw = localStorage.getItem(consoleStorageKey("parse", projectName));
  if (!raw) {
    resetParseConsole({ persist: false });
    return;
  }
  try {
    const data = JSON.parse(raw);
    parseConsoleState.status = data.status || "idle";
    parseConsoleState.prompt = data.prompt || "";
    parseConsoleState.hardware = "";
    parseConsoleState.reasoning = data.reasoning || "";
    parseConsoleState.content = data.content || "";
    parseConsoleState.log = data.log || "";
    parseConsoleState.timeline = Array.isArray(data.timeline) ? data.timeline : [];
    parseConsoleState.timelineActive = {};
    parseConsoleState.selectedTimelineIndex = -1;
    parseConsoleState.selectedTimelineId = "";
    parseConsoleState.nextTimelineId = Math.max(Number(data.nextTimelineId || 1), parseConsoleState.timeline.length + 1);
    parseConsoleState.detailPinned = false;
    resetParseConsoleScrollState();
  } catch {
    resetParseConsole({ persist: false });
  }
}

function restoreGenerateConsoleState(projectName = activeProjectName()) {
  const raw = localStorage.getItem(consoleStorageKey("generate", projectName));
  if (!raw) {
    resetGenerateConsole({ persist: false });
    return;
  }
  try {
    const data = JSON.parse(raw);
    generateConsoleState.status = data.status || "idle";
    generateConsoleState.prompt = data.prompt || "";
    generateConsoleState.terminal = data.terminal || "";
    generateConsoleState.reasoning = data.reasoning || "";
    generateConsoleState.content = data.content || "";
    generateConsoleState.log = data.log || "";
    generateConsoleState.timeline = Array.isArray(data.timeline) ? data.timeline : [];
    generateConsoleState.timelineActive = {};
    generateConsoleState.selectedTimelineIndex = -1;
    generateConsoleState.selectedTimelineId = "";
    generateConsoleState.nextTimelineId = Math.max(Number(data.nextTimelineId || 1), generateConsoleState.timeline.length + 1);
    generateConsoleState.detailPinned = false;
    resetGenerateConsoleScrollState();
  } catch {
    resetGenerateConsole({ persist: false });
  }
}

function restoreRepairDialogState(projectName = activeProjectName()) {
  const raw = localStorage.getItem(consoleStorageKey("repair", projectName));
  if (!raw) {
    resetRepairDialog({ persist: false });
    return;
  }
  try {
    const data = JSON.parse(raw);
    repairDialogState.status = data.status || "idle";
    repairDialogState.log = data.log || "";
    repairDialogState.pendingUser = "";
    repairDialogState.serialLog = data.serialLog || "";
    repairDialogState.serialStatus = data.serialStatus || "未读取";
  } catch {
    resetRepairDialog({ persist: false });
  }
}

function clearProjectConsoleStorage(projectName = activeProjectName(), kinds = ["generate"]) {
  for (const kind of kinds) {
    const key = consoleStorageKey(kind, projectName);
    if (key) localStorage.removeItem(key);
  }
}

function projectWorkStatusHistoryKey(projectName = activeProjectName()) {
  return projectName ? `projectWorkStatusHistory:${projectName}` : "projectWorkStatusHistory";
}

function loadProjectWorkStatusHistory(projectName = activeProjectName()) {
  try {
    const raw = localStorage.getItem(projectWorkStatusHistoryKey(projectName));
    state.projectWorkStatusHistory = raw ? JSON.parse(raw) : [];
  } catch {
    state.projectWorkStatusHistory = [];
  }
  renderProjectWorkStatusHistory();
}

function saveProjectWorkStatusHistory(projectName = activeProjectName()) {
  if (!projectName) return;
  localStorage.setItem(projectWorkStatusHistoryKey(projectName), JSON.stringify(state.projectWorkStatusHistory.slice(-120)));
}

function appendProjectWorkStatusHistory(message, detail, kind) {
  const projectName = activeProjectName();
  if (!projectName) return;
  const last = state.projectWorkStatusHistory[state.projectWorkStatusHistory.length - 1];
  if (last && last.message === message && last.detail === detail && last.kind === kind) return;
  state.projectWorkStatusHistory.push({
    time: new Date().toLocaleString("zh-CN", { hour12: false }),
    message: message || "空闲",
    detail: detail || "",
    kind: kind || "info",
  });
  state.projectWorkStatusHistory = state.projectWorkStatusHistory.slice(-120);
  saveProjectWorkStatusHistory(projectName);
  renderProjectWorkStatusHistory();
}

function setProjectWorkStatus(message, detail = "", kind = "info", options = {}) {
  const banner = $("projectWorkStatus");
  if (!banner) return;
  banner.className = `project-work-status status-${kind || "info"}`;
  props("projectWorkStatusText", "textContent", message || "空闲");
  props("projectWorkStatusDetail", "textContent", detail || "");
  if (options.record !== false) {
    appendProjectWorkStatusHistory(message, detail, kind);
  }
}

function openProjectWorkStatusHistory() {
  renderProjectWorkStatusHistory();
  $("projectWorkStatusHistoryDialog")?.removeAttribute("hidden");
}

function closeProjectWorkStatusHistory() {
  $("projectWorkStatusHistoryDialog")?.setAttribute("hidden", "");
}

function clearProjectWorkStatusHistory() {
  state.projectWorkStatusHistory = [];
  localStorage.removeItem(projectWorkStatusHistoryKey());
  renderProjectWorkStatusHistory();
}

function renderProjectWorkStatusHistory() {
  const list = $("projectWorkStatusHistoryList");
  if (!list) return;
  if (!state.projectWorkStatusHistory.length) {
    list.innerHTML = `<div class="empty">暂无状态历史</div>`;
    return;
  }
  list.innerHTML = state.projectWorkStatusHistory.slice().reverse().map((item) => `
    <div class="status-history-row status-${escapeHtml(item.kind || "info")}">
      <div class="status-history-time">${escapeHtml(item.time || "-")}</div>
      <div class="status-history-body">
        <strong>${escapeHtml(item.message || "空闲")}</strong>
        ${item.detail ? `<span>${escapeHtml(item.detail)}</span>` : ""}
      </div>
    </div>
  `).join("");
}

function idleProjectWorkStatus(projectState = state.projectState) {
  const metadata = projectState?.metadata || {};
  const summaryStatus = projectState?.summary?.status || metadata.status || "已打开";
  const chip = metadata.target_chip ? `目标芯片 ${metadata.target_chip}` : "尚未设置目标芯片";
  setProjectWorkStatus(`当前状态：${summaryStatus}`, chip, "info", { record: false });
}

function renderProjectProgress(projectState = state.projectState) {
  const model = projectProgressModel(projectState);
  props("projectProgressPercent", "textContent", `${model.percent}%`);
  props("projectProgressTitle", "textContent", model.title);
  props("projectProgressDetail", "textContent", model.detail);
  props("projectProgressStep", "textContent", model.stepText);
  props("projectNextActionText", "textContent", model.nextAction);
  const primaryAction = $("projectPrimaryActionBtn");
  if (primaryAction) {
    primaryAction.textContent = model.action?.label || "开始";
    primaryAction.dataset.workflowAction = model.action?.id || "";
    primaryAction.disabled = !model.action?.enabled || !projectState;
    primaryAction.title = model.action?.detail || "";
  }

  const track = $("projectProgressBar")?.parentElement;
  if (track) track.setAttribute("aria-valuenow", String(model.percent));
  const bar = $("projectProgressBar");
  if (bar) {
    bar.className = `project-progress-bar status-${model.barKind}`;
    bar.style.width = `${model.percent}%`;
  }

  const stepsRoot = $("projectProgressSteps");
  if (stepsRoot) {
    stepsRoot.innerHTML = model.steps.map((step) => `
      <div class="project-progress-step status-${escapeHtml(step.status)}">
        <strong>${escapeHtml(step.label)}</strong>
        <span>${escapeHtml(step.detail)}</span>
      </div>
    `).join("");
  }

  const canResetTemplate = Boolean(projectState && (projectState.metadata || {}).target_chip);
  const hasStm32Project = projectHasStm32Project(projectState);
  const hasGeneratedCleanup = Boolean(projectState?.generated_cleanup?.available);
  const hasGeneratedRun = Boolean(projectState && (
    hasGeneratedCleanup ||
    hasStm32Project ||
    projectState.summary ||
    generationPipelineStatuses().has((projectState.metadata || {}).status || "")
  ));
  const rollbackBtn = $("rollbackGeneratedProjectBtn");
  if (rollbackBtn) rollbackBtn.disabled = !hasGeneratedRun;
  const deleteBtn = $("deleteGeneratedProjectBtn");
  if (deleteBtn) deleteBtn.disabled = !canResetTemplate;
}

function projectProgressModel(projectState) {
  if (projectState?.workflow) {
    const workflow = projectState.workflow;
    const action = workflow.next_action || {};
    return {
      steps: workflow.steps || progressStepSkeleton(),
      percent: Number(workflow.percent || 0),
      title: workflow.title || "当前流程",
      detail: workflow.detail || "",
      nextAction: action.detail || workflow.detail || "",
      stepText: workflow.step_text || `0/${(workflow.steps || []).length || 8}`,
      barKind: workflow.bar_kind || "current",
      action: {
        id: action.id || "",
        label: action.label || "开始",
        detail: action.detail || "",
        enabled: action.enabled !== false,
      },
    };
  }

  if (!projectState) {
    const steps = progressStepSkeleton();
    return {
      steps,
      percent: 0,
      title: "未打开项目",
      detail: "打开项目后显示当前阶段和下一步动作",
      nextAction: "打开已有项目或创建新项目",
      stepText: `0/${steps.length}`,
      barKind: "current",
      action: { id: "", label: "开始", detail: "", enabled: false },
    };
  }

  const metadata = projectState.metadata || {};
  const projectBase = projectState.project_base || projectState.context?.project_base || metadata.project_base || {};
  const requirements = projectState.requirements || {};
  const targetChip = String(metadata.target_chip || "").trim();
  const templateStatus = String(metadata.template_status || "");
  const cubemxBaseReady = projectBase.type === "cubemx_project";
  const hasInputDocs = projectHasInputDocs(projectState);
  const hardwareReady = projectHasHardwareArtifacts(projectState);
  const verification = hardwareVerification(projectState);
  const hardwareVerified = hardwareReady && Boolean(verification.verified);
  const requirementsReady = Boolean(requirements.ready);
  const contextReady = Boolean(projectState.context?.digest || projectState.context?.generated_at);
  const projectDirReady = projectHasStm32Project(projectState) || templateStatus === "ready" || cubemxBaseReady;
  const codeAgentReady = projectDirReady && requirementsReady;

  const steps = [
    {
      label: "项目配置",
      status: !targetChip ? "current" : templateStatus === "failed" ? "failed" : "done",
      detail: targetChip
        ? `${targetChip}${cubemxBaseReady ? " · CubeMX 工程基座" : templateStatus ? ` · 模板 ${templateStatus}` : ""}`
        : "设置目标芯片",
    },
    {
      label: "工程基座",
      status: !targetChip || templateStatus === "failed" ? "pending" : cubemxBaseReady ? "done" : templateStatus === "ready" ? "warning" : "current",
      detail: cubemxBaseReady
        ? "已使用上传的 CubeMX Makefile/CMake 工程"
        : templateStatus === "ready"
          ? "当前使用内置模板兜底；推荐上传 CubeMX 工程"
          : "上传 CubeMX 工程压缩包，或保存项目配置使用内置模板兜底",
    },
    {
      label: "资料上传",
      status: !projectDirReady || templateStatus === "failed" ? "pending" : hasInputDocs ? "done" : "current",
      detail: hasInputDocs ? `${projectState.files?.length || 0} 个项目文件 · ${metadata.manual_ids?.length || 0} 本手册` : "上传原理图、模块资料或选择手册",
    },
    {
      label: "资料解析",
      status: !hasInputDocs ? "pending" : hardwareReady ? "done" : "current",
      detail: hardwareReady ? "硬件知识与引脚映射已生成" : "提取硬件知识和引脚映射",
    },
    {
      label: "硬件核查",
      status: !hardwareReady ? "pending" : hardwareVerified ? "done" : "current",
      detail: hardwareVerified ? `已确认 ${verification.verified_at || ""}`.trim() : "人工核对解析产物与真实原理图",
    },
    {
      label: "需求对话",
      status: !hardwareVerified ? "pending" : requirementsReady ? "done" : "current",
      detail: requirementsReady ? "结构化需求可用" : requirementsMissingText(requirements),
    },
    {
      label: "上下文准备",
      status: !requirementsReady ? "pending" : contextReady ? "done" : "current",
      detail: contextReady ? "项目上下文已生成" : "整理给代码智能体读取的上下文文件",
    },
    {
      label: "代码智能体",
      status: !codeAgentReady ? "pending" : "current",
      detail: codeAgentReady ? "打开终端并恢复本工程会话" : projectDirReady ? "等待需求文档" : "等待 STM32 工程目录",
    },
  ];

  const completeCount = steps.filter((step) => ["done", "warning"].includes(step.status)).length;
  const percent = Math.round((completeCount / steps.length) * 100);
  const activeIndex = steps.findIndex((step) => ["current", "failed"].includes(step.status));
  const currentIndex = activeIndex >= 0 ? activeIndex : steps.length - 1;
  const current = steps[currentIndex];
  const barKind = steps.some((step) => step.status === "failed")
    ? "failed"
    : steps.some((step) => step.status === "warning")
      ? "warning"
      : "current";

  return {
    steps,
    percent,
    title: progressTitleFor(current, false),
    detail: current.detail || "",
    nextAction: nextProjectAction({
      targetChip,
      templateStatus,
      hasInputDocs,
      hardwareReady,
      hardwareVerified,
      verification,
      requirements,
      requirementsReady,
      contextReady,
      projectDirReady,
      codeAgentReady,
      cubemxBaseReady,
    }),
    stepText: `${Math.min(completeCount + 1, steps.length)}/${steps.length}`,
    barKind,
    action: { id: fallbackProjectActionId({ targetChip, hasInputDocs, hardwareReady, hardwareVerified, requirementsReady, codeAgentReady, cubemxBaseReady }), label: "继续下一步", detail: "", enabled: true },
  };
}

function progressStepSkeleton() {
  return ["项目配置", "工程基座", "资料上传", "资料解析", "硬件核查", "需求对话", "上下文准备", "代码智能体"].map((label) => ({
    label,
    status: "pending",
    detail: "等待开始",
  }));
}

function projectHasInputDocs(projectState) {
  if (!projectState) return false;
  const files = projectState.files || [];
  const manuals = projectState.metadata?.manual_ids || [];
  return files.length > 0 || manuals.length > 0;
}

function projectHasStm32Project(projectState) {
  if (!projectState) return false;
  return Boolean(projectState.generated_project_dir || projectState.metadata?.generated_project_dir || projectState.metadata?.template_status === "ready");
}

function projectHasHardwareArtifacts(projectState) {
  const artifacts = projectState?.context?.parsed_artifacts || [];
  const paths = new Set(artifacts.map((item) => String(item.path || "")));
  return paths.has("output/analysis/hardware_knowledge.md") && paths.has("output/analysis/pin_map.json");
}

function requirementsMissingText(requirements) {
  const missing = requirements?.missing || [];
  if (!missing.length) return "等待需求对话总结";
  return missing.slice(0, 2).join("；");
}

function generationPipelineStatuses() {
  return new Set(["passed", "build_passed", "build_failed", "flash_failed", "verify_failed"]);
}

function progressTitleFor(current, finished) {
  if (finished) return "资料准备完成";
  if (current?.status === "failed") return `${current.label}需要处理`;
  return `当前：${current?.label || "准备中"}`;
}

function nextProjectAction(model) {
  if (!model.targetChip) return "填写目标芯片和封装，然后点击“保存”。";
  if (model.templateStatus === "failed") return "检查目标芯片、本地 SDK 和模板配置，修复后重新保存项目配置。";
  if (!model.cubemxBaseReady && !model.projectDirReady) return "推荐先上传 CubeMX Makefile/CMake 工程压缩包；没有 CubeMX 工程时可保存项目配置使用内置模板兜底。";
  if (!model.cubemxBaseReady && model.projectDirReady && !model.hasInputDocs) return "当前使用内置模板兜底；实际开发前建议上传 CubeMX Makefile/CMake 工程压缩包，也可以继续上传资料。";
  if (!model.hasInputDocs) return "上传原理图、模块资料，或在手册库中选择项目引用手册。";
  if (!model.hardwareReady) return "点击“解析资料”，生成 pin_map.json 和 hardware_knowledge.md。";
  if (!model.hardwareVerified) return "进入下一步前需人工核查 board_profile.json、pin_map.json、hardware_knowledge.md 等解析产物与真实原理图一致。";
  if (!model.requirementsReady) return `点击“需求对话”，补齐：${requirementsMissingText(model.requirements)}。`;
  if (!model.contextReady) return "保存需求后会自动刷新项目上下文；可查看项目详情确认上下文 digest。";
  if (!model.projectDirReady && model.cubemxBaseReady) return "点击“打开代码智能体”会先恢复上传的 CubeMX 工程基座，再进入工程目录。";
  if (!model.projectDirReady) return "保存项目配置以准备 output/stm32_project 工程目录。";
  return "点击“打开代码智能体”，进入工程目录继续开发。";
}

function fallbackProjectActionId(model) {
  if (!model.targetChip) return "project_config";
  if (!model.cubemxBaseReady && !model.hasInputDocs) return "upload_cubemx";
  if (!model.hasInputDocs) return "upload_materials";
  if (!model.hardwareReady) return "parse_documents";
  if (!model.hardwareVerified) return "verify_hardware";
  if (!model.requirementsReady) return "requirements_chat";
  return "open_code_agent";
}

async function runProjectWorkflowAction() {
  const button = $("projectPrimaryActionBtn");
  const actionId = button?.dataset.workflowAction || "";
  if (!actionId) return;
  if (button) button.disabled = true;
  try {
    switch (actionId) {
      case "project_config":
        $("projectChipInput")?.scrollIntoView({ behavior: "smooth", block: "center" });
        setTimeout(() => $("projectChipInput")?.focus(), 250);
        break;
      case "upload_cubemx":
        focusCubeMXUpload();
        break;
      case "upload_materials":
        focusProjectUpload();
        break;
      case "parse_documents":
        await parseProject();
        break;
      case "verify_hardware":
        await requestHardwareVerification();
        break;
      case "requirements_chat":
        await openChatDialogWithHardwareGate();
        break;
      case "open_code_agent":
        await openOpencodeTerminal();
        break;
      default:
        setProjectWorkStatus("未知流程动作", actionId, "warning");
    }
  } finally {
    renderProjectProgress(state.projectState);
  }
}

function resetParseConsole(options = {}) {
  parseConsoleState.status = "ready";
  parseConsoleState.prompt = "";
  parseConsoleState.hardware = "";
  parseConsoleState.reasoning = "";
  parseConsoleState.content = "";
  parseConsoleState.log = "";
  parseConsoleState.timeline = [];
  parseConsoleState.timelineActive = {};
  parseConsoleState.selectedTimelineIndex = -1;
  parseConsoleState.selectedTimelineId = "";
  parseConsoleState.nextTimelineId = 1;
  parseConsoleState.detailPinned = false;
  resetParseConsoleScrollState();
  if (options.persist !== false) saveParseConsoleState();
  renderParseConsole();
}

function prepareParseConsoleForRun(title, detail = "") {
  parseConsoleState.timelineActive = {};
  parseConsoleState.selectedTimelineId = "";
  parseConsoleState.selectedTimelineIndex = -1;
  parseConsoleState.detailPinned = false;
  resetParseConsoleScrollState();
  appendParseTimeline("status", title, detail, { preview: detail });
  saveParseConsoleState();
}

function openParseConsole() {
  renderParseConsole();
  $("parseConsoleDialog")?.removeAttribute("hidden");
}

function closeParseConsole() {
  $("parseConsoleDialog")?.setAttribute("hidden", "");
}

function clearParseConsole() {
  resetParseConsole({ persist: false });
  parseConsoleState.status = "idle";
  clearProjectConsoleStorage(activeProjectName(), ["parse"]);
  renderParseConsole();
}

function setParseConsoleStatus(status) {
  const wasRunning = parseConsoleState.status === "running";
  parseConsoleState.status = status;
  if (status === "running" && !wasRunning) {
    resetParseConsoleScrollState();
  } else if (status !== "running") {
    clearParseConsoleResumeTimers();
  }
  saveParseConsoleState();
  renderParseConsole();
}

function appendParsePrompt(value) {
  parseConsoleState.prompt += value;
  saveParseConsoleState();
  renderPromptViewerIfOpen("资料解析提示", parseConsoleState.prompt);
}

function appendParseReasoning(value) {
  parseConsoleState.reasoning += value;
  appendParseTimeline("reasoning", "Kimi 思考", value, { merge: true, activeKey: "reasoning" });
  saveParseConsoleState();
  renderParseConsole();
}

function appendParseContent(value) {
  parseConsoleState.content += value;
  appendParseTimeline("answer", "Kimi 输出", value, { merge: true, activeKey: "content" });
  saveParseConsoleState();
  renderParseConsole();
}

function appendParseLog(value) {
  parseConsoleState.log += value;
  appendParseTimeline("status", parseLogTitle(value), value, { preview: parseLogPreview(value) });
  saveParseConsoleState();
  renderParseConsole();
}

function renderParseConsole() {
  props("parseConsoleStatus", "textContent", parseConsoleState.status || "idle");
  renderParseTimeline();
  renderParseDetail();
  PARSE_CONSOLE_PANE_IDS.forEach(maybeAutoScrollParseConsolePane);
}

function appendParseTimeline(type, title, value, options = {}) {
  const text = String(value || "");
  if (!text.trim()) return;
  const timeline = parseConsoleState.timeline;
  const activeKey = options.activeKey ? `${type}:${title}:${options.activeKey}` : "";
  if (options.merge && activeKey) {
    const activeId = parseConsoleState.timelineActive[activeKey];
    const active = activeId ? timeline.find((item) => item.id === activeId) : null;
    if (active && active.type === type && active.title === title) {
      active.text += text;
      if (options.preview) active.preview = String(options.preview);
      maybeFollowParseTimeline(active.id);
      saveParseConsoleState();
      return;
    }
  }
  const last = timeline[timeline.length - 1];
  if (options.merge && last && last.type === type && last.title === title) {
    last.text += text;
    if (options.preview) last.preview = String(options.preview);
    if (activeKey) parseConsoleState.timelineActive[activeKey] = last.id;
    maybeFollowParseTimeline(last.id);
    saveParseConsoleState();
    return;
  }
  const item = {
    id: options.id || `parse-timeline-${parseConsoleState.nextTimelineId++}`,
    type,
    title,
    text,
    preview: options.preview ? String(options.preview) : "",
    meta: options.meta || {},
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    activeKey,
  };
  timeline.push(item);
  if (activeKey) parseConsoleState.timelineActive[activeKey] = item.id;
  maybeFollowParseTimeline(item.id);
  compactParseTimeline();
  saveParseConsoleState();
}

function maybeFollowParseTimeline(id) {
  if (!parseConsoleState.detailPinned) {
    parseConsoleState.selectedTimelineId = "";
    parseConsoleState.selectedTimelineIndex = parseConsoleState.timeline.findIndex((item) => item.id === id);
    syncParseTimelineSelection();
  }
}

function compactParseTimeline() {
  const maxItems = 260;
  const timeline = parseConsoleState.timeline;
  if (timeline.length <= maxItems) return;
  parseConsoleState.timeline = timeline.slice(-maxItems);
  const remainingIds = new Set(parseConsoleState.timeline.map((item) => item.id));
  for (const [key, id] of Object.entries(parseConsoleState.timelineActive)) {
    if (!remainingIds.has(id)) delete parseConsoleState.timelineActive[key];
  }
  syncParseTimelineSelection();
}

function syncParseTimelineSelection() {
  const timeline = parseConsoleState.timeline;
  if (!timeline.length) {
    parseConsoleState.selectedTimelineId = "";
    parseConsoleState.selectedTimelineIndex = -1;
    return null;
  }
  let index = timeline.findIndex((item) => item.id === parseConsoleState.selectedTimelineId);
  if (index < 0) {
    index = timeline.length - 1;
    if (!parseConsoleState.detailPinned) {
      parseConsoleState.selectedTimelineId = "";
    } else {
      parseConsoleState.selectedTimelineId = timeline[index].id;
    }
    if (parseConsoleState.detailPinned) parseConsoleState.detailPinned = false;
  }
  parseConsoleState.selectedTimelineIndex = index;
  return timeline[index];
}

function selectParseTimelineItem(id) {
  if (!parseConsoleState.timeline.some((item) => item.id === id)) return;
  if (parseConsoleState.detailPinned && parseConsoleState.selectedTimelineId === id) {
    parseConsoleState.selectedTimelineId = "";
    parseConsoleState.detailPinned = false;
    renderParseConsole();
    return;
  }
  parseConsoleState.selectedTimelineId = id;
  parseConsoleState.detailPinned = true;
  syncParseTimelineSelection();
  renderParseConsole();
}

function closeParseTimelineGroup(activeKey) {
  for (const key of Object.keys(parseConsoleState.timelineActive)) {
    if (key.endsWith(`:${activeKey}`)) delete parseConsoleState.timelineActive[key];
  }
}

function renderParseTimeline() {
  const root = $("parseConsoleTimeline");
  if (!root) return;
  if (!parseConsoleState.timeline.length) {
    root.innerHTML = `<div class="generate-stream-empty">等待资料解析输出...</div>`;
    return;
  }
  syncParseTimelineSelection();
  const activeIds = new Set(Object.values(parseConsoleState.timelineActive));
  root.innerHTML = parseConsoleState.timeline
    .map((item) => renderTimelineItem(item, {
      active: activeIds.has(item.id),
      selected: parseConsoleState.detailPinned && item.id === parseConsoleState.selectedTimelineId,
      idAttribute: "data-parse-timeline-id",
    }))
    .join("");
  root.querySelectorAll("[data-parse-timeline-id]").forEach((button) => {
    button.addEventListener("click", () => selectParseTimelineItem(button.dataset.parseTimelineId || ""));
  });
}

function renderParseDetail() {
  const root = $("parseConsoleDetail");
  if (!root) return;
  const logLines = parseConsoleState.log.split("\n").filter(Boolean).length;
  root.innerHTML = `
    <div class="generate-files-head">
      <span>硬件状态</span>
      <button type="button" class="generate-files-filter">实时</button>
    </div>
    <div class="parse-side-content">
      <pre>${escapeHtml(parseConsoleState.hardware || hardwareConsoleSummary())}</pre>
      <div class="parse-side-metrics">
        <div><strong>${escapeHtml(parseConsoleState.status || "idle")}</strong><span>状态</span></div>
        <div><strong>${logLines}</strong><span>事件</span></div>
        <div><strong>${formatTokenCount(parseConsoleState.content.length)}</strong><span>输出字符</span></div>
        <div><strong>${formatTokenCount(parseConsoleState.reasoning.length)}</strong><span>思考字符</span></div>
      </div>
    </div>
  `;
}

function parseLogTitle(value) {
  const text = String(value || "").trim();
  const match = text.match(/^\[([^\]]+)]\s*(.*)$/);
  const key = match ? match[1] : "";
  const labels = {
    start: "资料解析开始",
    parse_start: "Kimi 解析开始",
    page_start: "读取原理图页面",
    stream_retry: "流式响应重试",
    page_done: "页面解析完成",
    done: "解析完成",
    error: "解析失败",
    heartbeat: "心跳",
    preflight_start: "开发板预检开始",
    preflight_done: "开发板预检完成",
    preflight_blockers: "预检阻止项",
    preflight_warnings: "预检警告",
    preflight_flash_methods: "烧录工具检查",
    preflight_error: "开发板预检失败",
  };
  return labels[key] || "资料解析事件";
}

function parseLogPreview(value) {
  const text = String(value || "").trim();
  return text.replace(/^\[[^\]]+]\s*/, "");
}

function resetParseConsoleScrollState() {
  clearParseConsoleResumeTimers();
  for (const id of PARSE_CONSOLE_PANE_IDS) {
    const pane = parseConsoleScrollState[id];
    pane.programmatic = false;
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
  }
}

function clearParseConsoleResumeTimers() {
  for (const id of PARSE_CONSOLE_PANE_IDS) {
    const pane = parseConsoleScrollState[id];
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
  }
}

function markParseConsoleUserScroll(id) {
  const pane = parseConsoleScrollState[id];
  if (!pane || pane.programmatic || parseConsoleState.status !== "running") return;
  if (isScrolledToBottom($(id))) {
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
    return;
  }
  pane.userLocked = true;
  pane.lastUserScrollAt = Date.now();
  if (pane.resumeTimer) clearTimeout(pane.resumeTimer);
  pane.resumeTimer = setTimeout(() => {
    pane.resumeTimer = null;
    if (parseConsoleState.status !== "running") return;
    if (Date.now() - pane.lastUserScrollAt >= PARSE_CONSOLE_AUTO_RESUME_MS) {
      pane.userLocked = false;
      scrollParseConsolePaneToBottom(id);
    }
  }, PARSE_CONSOLE_AUTO_RESUME_MS);
}

function maybeAutoScrollParseConsolePane(id) {
  if (parseConsoleState.status !== "running") return;
  const pane = parseConsoleScrollState[id];
  if (!pane) return;
  if (pane.userLocked) {
    if (Date.now() - pane.lastUserScrollAt < PARSE_CONSOLE_AUTO_RESUME_MS) return;
    pane.userLocked = false;
  }
  scrollParseConsolePaneToBottom(id);
}

function scrollParseConsolePaneToBottom(id) {
  const el = $(id);
  const pane = parseConsoleScrollState[id];
  if (!el || !pane) return;
  pane.programmatic = true;
  el.scrollTop = el.scrollHeight;
  setTimeout(() => {
    pane.programmatic = false;
  }, 50);
}

function bindParseConsoleScrollEvents() {
  for (const id of PARSE_CONSOLE_PANE_IDS) {
    const el = $(id);
    if (!el) continue;
    el.addEventListener("scroll", () => markParseConsoleUserScroll(id), { passive: true });
    el.addEventListener("wheel", () => markParseConsoleUserScroll(id), { passive: true });
    el.addEventListener("touchmove", () => markParseConsoleUserScroll(id), { passive: true });
    el.addEventListener("keydown", () => markParseConsoleUserScroll(id));
  }
}

function resetGenerateConsole(options = {}) {
  generateConsoleState.status = "ready";
  generateConsoleState.prompt = "";
  generateConsoleState.terminal = "";
  generateConsoleState.reasoning = "";
  generateConsoleState.content = "";
  generateConsoleState.log = "";
  generateConsoleState.timeline = [];
  generateConsoleState.timelineActive = {};
  generateConsoleState.selectedTimelineIndex = -1;
  generateConsoleState.selectedTimelineId = "";
  generateConsoleState.nextTimelineId = 1;
  generateConsoleState.detailPinned = false;
  resetGenerateConsoleScrollState();
  if (options.persist !== false) saveGenerateConsoleState();
  renderGenerateConsole();
}

function prepareGenerateConsoleForRun(title, detail = "") {
  generateConsoleState.timelineActive = {};
  generateConsoleState.selectedTimelineId = "";
  generateConsoleState.selectedTimelineIndex = -1;
  generateConsoleState.detailPinned = false;
  resetGenerateConsoleScrollState();
  appendGenerateStatus(title, detail);
  saveGenerateConsoleState();
}

function openGenerateConsole() {
  markGenerateConsoleDisconnectedIfNeeded();
  renderGenerateConsole();
  $("generateConsoleDialog")?.removeAttribute("hidden");
}

function closeGenerateConsole() {
  $("generateConsoleDialog")?.setAttribute("hidden", "");
}

function clearGenerateConsole() {
  resetGenerateConsole({ persist: false });
  generateConsoleState.status = "idle";
  clearProjectConsoleStorage(activeProjectName(), ["generate"]);
  renderGenerateConsole();
}

function markGenerateConsoleDisconnectedIfNeeded() {
  if (generateConsoleState.status !== "running" || generateStreamActive) return;
  generateConsoleState.status = "interrupted";
  const last = generateConsoleState.timeline[generateConsoleState.timeline.length - 1];
  if (last?.title !== "生成连接已断开") {
    appendGenerateStatus("生成连接已断开", "页面当前没有连接到后端事件流。请查看事件日志或重新生成。");
  } else {
    saveGenerateConsoleState();
  }
}

function setGenerateConsoleStatus(status) {
  const wasRunning = generateConsoleState.status === "running";
  generateConsoleState.status = status;
  if (status === "running" && !wasRunning) {
    resetGenerateConsoleScrollState();
  } else if (status !== "running") {
    clearGenerateConsoleResumeTimers();
  }
  saveGenerateConsoleState();
  renderGenerateConsole();
}

function appendGeneratePrompt(value) {
  generateConsoleState.prompt += value;
  saveGenerateConsoleState();
  renderPromptViewerIfOpen("工程生成必要提示", generateConsoleState.prompt);
}

function appendGenerateTerminal(value) {
  generateConsoleState.terminal += value;
  appendGenerateTimeline("terminal", "工具 / 终端", value, { merge: true });
  renderGenerateConsole();
}

function appendGenerateReasoning(value) {
  generateConsoleState.reasoning += value;
  appendGenerateTimeline("reasoning", "思考", value, { merge: true, activeKey: "llm" });
  renderGenerateConsole();
}

function appendGenerateContent(value) {
  generateConsoleState.content += value;
  appendGenerateTimeline("answer", "输出", value, { merge: true, activeKey: "llm" });
  renderGenerateConsole();
}

function appendGenerateLog(value) {
  generateConsoleState.log += value;
  saveGenerateConsoleState();
  renderPromptViewerIfOpen("工程生成事件日志", generateConsoleState.log);
  renderGenerateConsole();
}

function appendGenerateStatus(title, value, options = {}) {
  appendGenerateTimeline("status", title, value, options);
  renderGenerateConsole();
}

function appendGenerateOpenCodeEvent(data) {
  const kind = data.kind || "event";
  if (kind === "step" && data.raw_type === "step_start") {
    return;
  }
  const title = data.label || `${data.raw_type || "事件"}`;
  const chunks = [];
  if (data.summary) chunks.push(`**${data.summary}**`);
  const meta = [
    data.session_label ? `会话: ${data.session_label}` : "",
    data.raw_type ? `事件: ${data.raw_type}` : "",
    data.phase ? `阶段: ${data.phase}` : "",
    data.batch ? `模块: ${data.batch}` : "",
    data.tool ? `工具: ${data.tool}` : "",
    data.target ? `目标: ${data.target}` : "",
    data.status ? `状态: ${data.status}` : "",
    data.elapsed_seconds !== null && data.elapsed_seconds !== undefined ? `耗时: ${data.elapsed_seconds}s` : "",
  ].filter(Boolean);
  if (meta.length) chunks.push(meta.join(" · "));
  if (data.detail) chunks.push(`\`\`\`text\n${safeCodeFence(data.detail)}\n\`\`\``);
  const displayTitle = data.is_subagent && data.session_label ? `子智能体 · ${data.session_label} · ${title}` : title;
  appendGenerateTimeline(`opencode-${kind}`, displayTitle, chunks.join("\n\n"), {
    merge: kind === "assistant" || kind === "reasoning",
    activeKey: kind === "assistant" || kind === "reasoning" ? `opencode-${kind}` : "",
    preview: data.summary || data.detail || "",
    meta: data,
  });
  renderGenerateConsole();
}

function summarizeFileChange(files, fallback) {
  const list = Array.isArray(files) ? files.filter(Boolean) : [];
  if (!list.length) return fallback;
  const visible = list.slice(0, 3).join(", ");
  const extra = list.length > 3 ? ` 等 ${list.length} 个文件` : "";
  return `${visible}${extra}`;
}

function safeCodeFence(value) {
  return String(value || "").replace(/```/g, "`\u200b``");
}

function appendGenerateTimeline(type, title, value, options = {}) {
  const text = String(value || "");
  if (!text.trim()) return;
  const timeline = generateConsoleState.timeline;
  const activeKey = options.activeKey ? `${type}:${title}:${options.activeKey}` : "";
  if (options.merge && activeKey) {
    const activeId = generateConsoleState.timelineActive[activeKey];
    const active = activeId ? timeline.find((item) => item.id === activeId) : null;
    if (active && active.type === type && active.title === title) {
      active.text += text;
      if (options.preview) active.preview = String(options.preview);
      maybeFollowGenerateTimeline(active.id);
      saveGenerateConsoleState();
      return;
    }
  }
  const last = timeline[timeline.length - 1];
  if (options.merge && last && last.type === type && last.title === title) {
    last.text += text;
    if (options.preview) last.preview = String(options.preview);
    if (activeKey) generateConsoleState.timelineActive[activeKey] = last.id;
    maybeFollowGenerateTimeline(last.id);
    saveGenerateConsoleState();
    return;
  }
  const item = {
    id: options.id || `generate-timeline-${generateConsoleState.nextTimelineId++}`,
    type,
    title,
    text,
    preview: options.preview ? String(options.preview) : "",
    meta: options.meta || {},
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    activeKey,
  };
  timeline.push(item);
  if (activeKey) generateConsoleState.timelineActive[activeKey] = item.id;
  maybeFollowGenerateTimeline(item.id);
  compactGenerateTimeline();
  saveGenerateConsoleState();
}

function maybeFollowGenerateTimeline(id) {
  if (!generateConsoleState.detailPinned) {
    generateConsoleState.selectedTimelineId = "";
    generateConsoleState.selectedTimelineIndex = generateConsoleState.timeline.findIndex((item) => item.id === id);
    syncGenerateTimelineSelection();
  }
}

function compactGenerateTimeline() {
  const maxItems = 240;
  const timeline = generateConsoleState.timeline;
  if (timeline.length <= maxItems) return;
  const removed = timeline.length - maxItems;
  generateConsoleState.timeline = timeline.slice(-maxItems);
  const remainingIds = new Set(generateConsoleState.timeline.map((item) => item.id));
  for (const [key, id] of Object.entries(generateConsoleState.timelineActive)) {
    if (!remainingIds.has(id)) delete generateConsoleState.timelineActive[key];
  }
  syncGenerateTimelineSelection();
}

function syncGenerateTimelineSelection() {
  const timeline = generateConsoleState.timeline;
  if (!timeline.length) {
    generateConsoleState.selectedTimelineId = "";
    generateConsoleState.selectedTimelineIndex = -1;
    return null;
  }
  let index = timeline.findIndex((item) => item.id === generateConsoleState.selectedTimelineId);
  if (index < 0) {
    index = timeline.length - 1;
    if (!generateConsoleState.detailPinned) {
      generateConsoleState.selectedTimelineId = "";
    } else {
      generateConsoleState.selectedTimelineId = timeline[index].id;
    }
    if (generateConsoleState.detailPinned) generateConsoleState.detailPinned = false;
  }
  generateConsoleState.selectedTimelineIndex = index;
  return timeline[index];
}

function selectGenerateTimelineItem(id) {
  if (!generateConsoleState.timeline.some((item) => item.id === id)) return;
  if (generateConsoleState.detailPinned && generateConsoleState.selectedTimelineId === id) {
    generateConsoleState.selectedTimelineId = "";
    generateConsoleState.detailPinned = false;
    renderGenerateConsole();
    return;
  }
  generateConsoleState.selectedTimelineId = id;
  generateConsoleState.detailPinned = true;
  syncGenerateTimelineSelection();
  renderGenerateConsole();
}

function followGenerateTimelineLatest() {
  generateConsoleState.detailPinned = false;
  const last = generateConsoleState.timeline[generateConsoleState.timeline.length - 1];
  generateConsoleState.selectedTimelineId = last?.id || "";
  syncGenerateTimelineSelection();
  renderGenerateConsole();
}

function closeGenerateTimelineGroup(activeKey = "llm") {
  for (const key of Object.keys(generateConsoleState.timelineActive)) {
    if (key.endsWith(`:${activeKey}`)) delete generateConsoleState.timelineActive[key];
  }
}

function renderGenerateConsole() {
  props("generateConsoleStatus", "textContent", generateConsoleState.status || "idle");
  renderGenerateTimeline();
  renderGenerateDetail();
  GENERATE_CONSOLE_PANE_IDS.forEach(scheduleGenerateConsoleAutoScroll);
}

function renderGenerateTimeline() {
  const root = $("generateConsoleTimeline");
  if (!root) return;
  if (!generateConsoleState.timeline.length) {
    root.innerHTML = `<div class="generate-stream-empty">等待工程生成输出...</div>`;
    renderGenerateDetail();
    return;
  }
  syncGenerateTimelineSelection();
  const activeIds = new Set(Object.values(generateConsoleState.timelineActive));
  root.innerHTML = generateConsoleState.timeline
    .map((item) => renderTimelineItem(item, {
      active: activeIds.has(item.id),
      selected: generateConsoleState.detailPinned && item.id === generateConsoleState.selectedTimelineId,
    }))
    .join("");
  root.querySelectorAll("[data-generate-timeline-id]").forEach((button) => {
    button.addEventListener("click", () => selectGenerateTimelineItem(button.dataset.generateTimelineId || ""));
  });
}

function renderTimelineItem(item, { active = false, selected = false, idAttribute = "data-generate-timeline-id" } = {}) {
  const type = item.type || "answer";
  const title = item.title || timelineTitle(type);
  const time = item.time ? `<span class="stream-item-time">${escapeHtml(item.time)}</span>` : "";
  const preview = timelinePreview(item);
  const flags = [
    selected ? "selected" : "",
    active ? "active" : "",
  ].filter(Boolean).join(" ");
  const kind = timelineKindLabel(type);
  const isText = type === "answer" || type === "reasoning" || type === "opencode-assistant" || type === "opencode-reasoning";
  const body = isText
    ? `<div class="stream-text markdown-body">${renderMarkdown(item.text || "")}</div>`
    : "";
  const detail = selected && !isText
    ? `<div class="stream-detail timeline-${escapeHtml(type)}">${renderMarkdown(item.text || "")}</div>`
    : "";
  return `
    <article class="generate-stream-item stream-${escapeHtml(type)} ${flags}">
      <button type="button" class="stream-item-head" ${idAttribute}="${escapeHtml(item.id || "")}">
        <span class="stream-kind">${escapeHtml(kind)}</span>
        <span class="stream-title">${escapeHtml(title)}</span>
        ${preview && !isText ? `<span class="stream-preview">${escapeHtml(preview)}</span>` : ""}
        ${time}
      </button>
      ${body}
      ${detail}
    </article>
  `;
}

function renderGenerateDetail() {
  const root = $("generateConsoleDetail");
  if (!root) return;
  const previousLog = $("generateEventLogContent");
  const previousScrollTop = previousLog ? previousLog.scrollTop : 0;
  const preserveUserScroll = generateEventLogScrollState.userLocked;
  const lines = generateConsoleState.log.split("\n").filter(Boolean);
  const status = generateConsoleState.status || "idle";
  root.innerHTML = `
    <div class="generate-files-head">
      <span>工程生成事件日志</span>
      <span class="generate-log-count">${escapeHtml(status)} · ${lines.length} 行</span>
    </div>
    <pre id="generateEventLogContent" class="generate-event-log" tabindex="0" aria-label="工程生成事件日志">${escapeHtml(generateConsoleState.log || "暂无事件日志。")}</pre>
  `;
  bindGenerateEventLogScrollEvents();
  if (preserveUserScroll) {
    const currentLog = $("generateEventLogContent");
    if (currentLog) currentLog.scrollTop = previousScrollTop;
  }
  scheduleGenerateEventLogAutoScroll();
}

function resetGenerateEventLogScrollState() {
  clearGenerateEventLogResumeTimer();
  generateEventLogScrollState.programmatic = false;
  generateEventLogScrollState.userLocked = false;
  generateEventLogScrollState.lastUserScrollAt = 0;
  generateEventLogScrollState.lastManualInputAt = 0;
  generateEventLogScrollState.scrollToken = 0;
}

function clearGenerateEventLogResumeTimer() {
  if (!generateEventLogScrollState.resumeTimer) return;
  clearTimeout(generateEventLogScrollState.resumeTimer);
  generateEventLogScrollState.resumeTimer = null;
}

function generateEventLogElement() {
  return $("generateEventLogContent");
}

function markGenerateEventLogUserScroll() {
  const log = generateEventLogElement();
  if (!log || generateEventLogScrollState.programmatic) return;
  generateEventLogScrollState.lastManualInputAt = Date.now();
  requestAnimationFrame(() => updateGenerateEventLogUserScrollLock(true));
}

function syncGenerateEventLogScrollPosition() {
  updateGenerateEventLogUserScrollLock(false);
}

function updateGenerateEventLogUserScrollLock(fromManualInput = false) {
  const log = generateEventLogElement();
  if (!log || generateEventLogScrollState.programmatic) return;
  if (isScrolledToBottom(log)) {
    generateEventLogScrollState.userLocked = false;
    generateEventLogScrollState.lastUserScrollAt = 0;
    clearGenerateEventLogResumeTimer();
    return;
  }
  const manualRecently = Date.now() - (generateEventLogScrollState.lastManualInputAt || 0) < 1000;
  if (!fromManualInput && !manualRecently) return;
  generateEventLogScrollState.userLocked = true;
  generateEventLogScrollState.lastUserScrollAt = Date.now();
  clearGenerateEventLogResumeTimer();
  generateEventLogScrollState.resumeTimer = setTimeout(() => {
    generateEventLogScrollState.resumeTimer = null;
    if (Date.now() - generateEventLogScrollState.lastUserScrollAt >= GENERATE_CONSOLE_AUTO_RESUME_MS) {
      generateEventLogScrollState.userLocked = false;
      scrollGenerateEventLogToBottom();
    }
  }, GENERATE_CONSOLE_AUTO_RESUME_MS);
}

function maybeAutoScrollGenerateEventLog() {
  const log = generateEventLogElement();
  if (!log) return;
  if (generateEventLogScrollState.userLocked) {
    if (Date.now() - generateEventLogScrollState.lastUserScrollAt < GENERATE_CONSOLE_AUTO_RESUME_MS) return;
    generateEventLogScrollState.userLocked = false;
  }
  scrollGenerateEventLogToBottom();
}

function scheduleGenerateEventLogAutoScroll() {
  requestAnimationFrame(() => {
    maybeAutoScrollGenerateEventLog();
    setTimeout(maybeAutoScrollGenerateEventLog, 80);
  });
}

function scrollGenerateEventLogToBottom() {
  const log = generateEventLogElement();
  if (!log) return;
  generateEventLogScrollState.programmatic = true;
  const token = (generateEventLogScrollState.scrollToken || 0) + 1;
  generateEventLogScrollState.scrollToken = token;
  log.scrollTop = log.scrollHeight;
  setTimeout(() => {
    if (generateEventLogScrollState.scrollToken !== token) return;
    generateEventLogScrollState.programmatic = false;
  }, 120);
}

function bindGenerateEventLogScrollEvents() {
  const log = generateEventLogElement();
  if (!log || log.dataset.scrollBound === "1") return;
  log.dataset.scrollBound = "1";
  log.addEventListener("scroll", syncGenerateEventLogScrollPosition, { passive: true });
  log.addEventListener("wheel", markGenerateEventLogUserScroll, { passive: true });
  log.addEventListener("touchmove", markGenerateEventLogUserScroll, { passive: true });
  log.addEventListener("mousedown", markGenerateEventLogUserScroll);
  log.addEventListener("keydown", markGenerateEventLogUserScroll);
}

function timelinePreview(item) {
  const value = String(item.preview || item.text || "");
  const plain = value
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/[#*_`>-]/g, " ")
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
  return plain ? (plain.length > 96 ? `${plain.slice(0, 96)}...` : plain) : "查看详情";
}

function timelineKindLabel(type) {
  if (type === "reasoning" || type === "opencode-reasoning") return "思考";
  if (type === "terminal") return "终端";
  if (type === "status") return "状态";
  if (type === "answer" || type === "opencode-assistant") return "输出";
  if (type === "opencode-tool") return "工具";
  if (type === "opencode-file") return "文件";
  if (type === "opencode-step") return "步骤";
  if (type === "opencode-process") return "进程";
  if (type === "opencode-error" || type === "opencode-stderr") return "错误";
  if (type.startsWith("opencode-")) return "事件";
  return "事件";
}

function timelineTitle(type) {
  if (type === "reasoning") return "思考";
  if (type === "terminal") return "工具 / 终端";
  if (type === "status") return "状态";
  return "输出";
}

function openPromptViewer(title, content) {
  props("promptViewerTitle", "textContent", title);
  props("promptViewerContent", "textContent", content || "暂无必要提示。");
  $("promptViewerDialog")?.removeAttribute("hidden");
}

function closePromptViewer() {
  $("promptViewerDialog")?.setAttribute("hidden", "");
}

function renderPromptViewerIfOpen(title, content) {
  const dialog = $("promptViewerDialog");
  if (!dialog || dialog.hasAttribute("hidden")) return;
  if ($("promptViewerTitle")?.textContent !== title) return;
  props("promptViewerContent", "textContent", content || "暂无必要提示。");
}

function hardwareConsoleSummary() {
  const status = state.boardLiveStatus;
  if (!status || status.error) return status?.error ? `硬件状态检测失败：${status.error}` : "等待硬件状态刷新...";
  const flash = status.summary?.flash || "未知";
  const serial = status.summary?.serial || "未知";
  const tools = Object.entries(status.tools || {})
    .filter(([, item]) => item?.available)
    .map(([name]) => name)
    .join(", ");
  return [
    `烧录：${flash}`,
    `串口：${serial}`,
    `工具：${tools || "未检测到"}`,
    `更新时间：${status.generated_at || "-"}`,
  ].join("\n");
}

function resetGenerateConsoleScrollState() {
  clearGenerateConsoleResumeTimers();
  resetGenerateEventLogScrollState();
  for (const id of GENERATE_CONSOLE_PANE_IDS) {
    const pane = generateConsoleScrollState[id];
    pane.programmatic = false;
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    pane.lastManualInputAt = 0;
    pane.scrollToken = 0;
  }
}

function clearGenerateConsoleResumeTimers() {
  for (const id of GENERATE_CONSOLE_PANE_IDS) {
    const pane = generateConsoleScrollState[id];
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
  }
}

function markGenerateConsoleUserScroll(id) {
  const pane = generateConsoleScrollState[id];
  if (!pane || pane.programmatic || generateConsoleState.status !== "running") return;
  pane.lastManualInputAt = Date.now();
  requestAnimationFrame(() => updateGenerateConsoleUserScrollLock(id, true));
}

function syncGenerateConsoleScrollPosition(id) {
  updateGenerateConsoleUserScrollLock(id, false);
}

function updateGenerateConsoleUserScrollLock(id, fromManualInput) {
  const pane = generateConsoleScrollState[id];
  const el = $(id);
  if (!pane || !el || pane.programmatic || generateConsoleState.status !== "running") return;
  if (isScrolledToBottom($(id))) {
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
    return;
  }
  const manualRecently = Date.now() - (pane.lastManualInputAt || 0) < 1000;
  if (!fromManualInput && !manualRecently) return;
  pane.userLocked = true;
  pane.lastUserScrollAt = Date.now();
  if (pane.resumeTimer) clearTimeout(pane.resumeTimer);
  pane.resumeTimer = setTimeout(() => {
    pane.resumeTimer = null;
    if (generateConsoleState.status !== "running") return;
    if (Date.now() - pane.lastUserScrollAt >= GENERATE_CONSOLE_AUTO_RESUME_MS) {
      pane.userLocked = false;
      scrollGenerateConsolePaneToBottom(id);
    }
  }, GENERATE_CONSOLE_AUTO_RESUME_MS);
}

function maybeAutoScrollGenerateConsolePane(id) {
  if (generateConsoleState.status !== "running") return;
  const pane = generateConsoleScrollState[id];
  if (!pane) return;
  if (pane.userLocked) {
    if (Date.now() - pane.lastUserScrollAt < GENERATE_CONSOLE_AUTO_RESUME_MS) return;
    pane.userLocked = false;
  }
  scrollGenerateConsolePaneToBottom(id);
}

function scheduleGenerateConsoleAutoScroll(id) {
  if (generateConsoleState.status !== "running") return;
  requestAnimationFrame(() => {
    maybeAutoScrollGenerateConsolePane(id);
    setTimeout(() => maybeAutoScrollGenerateConsolePane(id), 80);
  });
}

function scrollGenerateConsolePaneToBottom(id) {
  const el = $(id);
  const pane = generateConsoleScrollState[id];
  if (!el || !pane) return;
  pane.programmatic = true;
  const token = (pane.scrollToken || 0) + 1;
  pane.scrollToken = token;
  el.scrollTop = el.scrollHeight;
  setTimeout(() => {
    if (pane.scrollToken !== token) return;
    pane.programmatic = false;
  }, 120);
}

function bindGenerateConsoleScrollEvents() {
  for (const id of GENERATE_CONSOLE_PANE_IDS) {
    const el = $(id);
    if (!el) continue;
    el.addEventListener("scroll", () => syncGenerateConsoleScrollPosition(id), { passive: true });
    el.addEventListener("wheel", () => markGenerateConsoleUserScroll(id), { passive: true });
    el.addEventListener("touchmove", () => markGenerateConsoleUserScroll(id), { passive: true });
    el.addEventListener("mousedown", () => markGenerateConsoleUserScroll(id));
    el.addEventListener("keydown", () => markGenerateConsoleUserScroll(id));
  }
}

function initGenerateConsoleSplitter() {
  const splitter = $("generateConsoleSplitter");
  const workbench = $("generateConsoleWorkbench");
  if (!splitter || !workbench) return;
  const saved = Number(localStorage.getItem("generateFilePaneWidth") || 0);
  if (saved > 0) {
    workbench.style.setProperty("--generate-file-pane-width", `${Math.max(220, Math.min(saved, 720))}px`);
  }
  let dragging = false;
  const resize = (clientX) => {
    const rect = workbench.getBoundingClientRect();
    if (!rect.width) return;
    const max = Math.max(220, rect.width - 420);
    const width = Math.max(220, Math.min(max, rect.right - clientX));
    workbench.style.setProperty("--generate-file-pane-width", `${Math.round(width)}px`);
    localStorage.setItem("generateFilePaneWidth", String(Math.round(width)));
  };
  splitter.addEventListener("pointerdown", (event) => {
    dragging = true;
    splitter.classList.add("dragging");
    splitter.setPointerCapture?.(event.pointerId);
    resize(event.clientX);
  });
  splitter.addEventListener("pointermove", (event) => {
    if (!dragging) return;
    resize(event.clientX);
  });
  const stop = (event) => {
    if (!dragging) return;
    dragging = false;
    splitter.classList.remove("dragging");
    splitter.releasePointerCapture?.(event.pointerId);
  };
  splitter.addEventListener("pointerup", stop);
  splitter.addEventListener("pointercancel", stop);
}

function startChatAutoScroll() {
  stopChatAutoScroll();
  for (const id of CHAT_LOG_IDS) {
    const pane = chatScrollStates[id];
    if (!pane) continue;
    pane.streaming = true;
    pane.programmatic = false;
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    pane.lastManualInputAt = 0;
    pane.scrollToken = 0;
    scrollChatToBottom(id);
  }
}

function stopChatAutoScroll() {
  for (const pane of Object.values(chatScrollStates)) {
    pane.streaming = false;
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
  }
}

function markChatUserScroll(id = "chatDialogLog") {
  const pane = chatScrollStates[id];
  const log = $(id);
  if (!pane || !log || pane.programmatic || !pane.streaming) return;
  pane.lastManualInputAt = Date.now();
  requestAnimationFrame(() => updateChatUserScrollLock(id, true));
}

function syncChatScrollPosition(id = "chatDialogLog") {
  updateChatUserScrollLock(id, false);
}

function updateChatUserScrollLock(id = "chatDialogLog", fromManualInput = false) {
  const pane = chatScrollStates[id];
  const log = $(id);
  if (!pane || !log || pane.programmatic || !pane.streaming) return;
  if (isScrolledToBottom(log)) {
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
    return;
  }
  const manualRecently = Date.now() - (pane.lastManualInputAt || 0) < 1000;
  if (!fromManualInput && !manualRecently) return;
  pane.userLocked = true;
  pane.lastUserScrollAt = Date.now();
  if (pane.resumeTimer) clearTimeout(pane.resumeTimer);
  pane.resumeTimer = setTimeout(() => {
    pane.resumeTimer = null;
    if (!pane.streaming) return;
    if (Date.now() - pane.lastUserScrollAt >= CHAT_AUTO_RESUME_MS) {
      pane.userLocked = false;
      scrollChatToBottom(id);
    }
  }, CHAT_AUTO_RESUME_MS);
}

function maybeAutoScrollChat() {
  for (const id of CHAT_LOG_IDS) {
    const pane = chatScrollStates[id];
    if (!pane?.streaming) continue;
    if (pane.userLocked) {
      if (Date.now() - pane.lastUserScrollAt < CHAT_AUTO_RESUME_MS) continue;
      pane.userLocked = false;
    }
    scrollChatToBottom(id);
  }
}

function scheduleChatAutoScroll() {
  requestAnimationFrame(() => {
    maybeAutoScrollChat();
    setTimeout(maybeAutoScrollChat, 80);
  });
}

function scrollChatToBottom(id = "chatDialogLog") {
  const log = $(id);
  const pane = chatScrollStates[id];
  if (!log || !pane) return;
  pane.programmatic = true;
  const token = (pane.scrollToken || 0) + 1;
  pane.scrollToken = token;
  log.scrollTop = log.scrollHeight;
  setTimeout(() => {
    if (pane.scrollToken !== token) return;
    pane.programmatic = false;
  }, 120);
}

function bindChatScrollEvents() {
  for (const id of CHAT_LOG_IDS) {
    const log = $(id);
    if (!log) continue;
    const mark = () => markChatUserScroll(id);
    log.addEventListener("scroll", () => syncChatScrollPosition(id), { passive: true });
    log.addEventListener("wheel", mark, { passive: true });
    log.addEventListener("touchmove", mark, { passive: true });
    log.addEventListener("mousedown", mark);
    log.addEventListener("keydown", mark);
  }
}

function createStreamingPaneScrollState() {
  return {
    programmatic: false,
    userLocked: false,
    lastUserScrollAt: 0,
    lastManualInputAt: 0,
    scrollToken: 0,
    resumeTimer: null,
  };
}

function bindStreamingPaneScrollEvents(el, pane, isRunning) {
  if (!el || !pane) return;
  const mark = () => markStreamingPaneUserScroll(el, pane, isRunning);
  el.addEventListener("scroll", () => syncStreamingPaneScrollPosition(el, pane, isRunning), { passive: true });
  el.addEventListener("wheel", mark, { passive: true });
  el.addEventListener("touchmove", mark, { passive: true });
  el.addEventListener("mousedown", mark);
  el.addEventListener("keydown", mark);
}

function markStreamingPaneUserScroll(el, pane, isRunning) {
  if (pane.programmatic || !isRunning()) return;
  pane.lastManualInputAt = Date.now();
  requestAnimationFrame(() => updateStreamingPaneUserScrollLock(el, pane, isRunning, true));
}

function syncStreamingPaneScrollPosition(el, pane, isRunning) {
  updateStreamingPaneUserScrollLock(el, pane, isRunning, false);
}

function updateStreamingPaneUserScrollLock(el, pane, isRunning, fromManualInput) {
  if (!el || !pane || pane.programmatic || !isRunning()) return;
  if (isScrolledToBottom(el)) {
    pane.userLocked = false;
    pane.lastUserScrollAt = 0;
    if (pane.resumeTimer) {
      clearTimeout(pane.resumeTimer);
      pane.resumeTimer = null;
    }
    return;
  }
  const manualRecently = Date.now() - (pane.lastManualInputAt || 0) < 1000;
  if (!fromManualInput && !manualRecently) return;
  pane.userLocked = true;
  pane.lastUserScrollAt = Date.now();
  if (pane.resumeTimer) clearTimeout(pane.resumeTimer);
  pane.resumeTimer = setTimeout(() => {
    pane.resumeTimer = null;
    if (!isRunning()) return;
    if (Date.now() - pane.lastUserScrollAt >= CHAT_AUTO_RESUME_MS) {
      pane.userLocked = false;
      scrollStreamingPaneToBottom(el, pane);
    }
  }, CHAT_AUTO_RESUME_MS);
}

function maybeAutoScrollStreamingPane(el, pane, isRunning) {
  if (!el || !pane || !isRunning()) return;
  if (pane.userLocked) {
    if (Date.now() - pane.lastUserScrollAt < CHAT_AUTO_RESUME_MS) return;
    pane.userLocked = false;
  }
  scrollStreamingPaneToBottom(el, pane);
}

function stopStreamingPaneAutoScroll(pane) {
  if (!pane?.resumeTimer) return;
  clearTimeout(pane.resumeTimer);
  pane.resumeTimer = null;
}

function scrollStreamingPaneToBottom(el, pane) {
  if (!el || !pane) return;
  pane.programmatic = true;
  const token = (pane.scrollToken || 0) + 1;
  pane.scrollToken = token;
  el.scrollTop = el.scrollHeight;
  setTimeout(() => {
    if (pane.scrollToken !== token) return;
    pane.programmatic = false;
  }, 120);
}

function isScrolledToBottom(el) {
  if (!el) return false;
  return el.scrollHeight - el.scrollTop - el.clientHeight <= 24;
}

function compactStPart(value) {
  return String(value || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

function stripKnownStOrderSuffix(value) {
  return compactStPart(value).replace(/[THUYVIBNP][0-9X]$/, "");
}

function exactTypedPartForChip(chip) {
  return compactStPart(chip?._orderablePart || "");
}

function selectedTargetChip(chip) {
  return exactTypedPartForChip(chip);
}

function isConcreteStPart(value) {
  return /^STM32[A-Z][0-9A-Z]{3,}[A-Z][0-9A-Z][A-Z][0-9X]$/.test(compactStPart(value));
}

function inferStm32Package(partNumber) {
  const part = compactStPart(partNumber);
  const match = part.match(/^STM32[A-Z]\d{3}[A-Z0-9]?([A-Z])([0-9A-Z])([A-Z])[0-9A-Z]/);
  if (!match) return "";
  const pinCode = match[1];
  const packageCode = match[3];
  const pinCounts = {
    F: "20",
    G: "28",
    K: "32",
    T: "36",
    C: "48",
    R: "64",
    V: "100",
    Z: "144",
    I: "176",
    B: "208",
    N: "216",
  };
  const packages = {
    T: "LQFP",
    H: "BGA",
    U: "UFQFPN",
    Y: "WLCSP",
    V: "WLCSP",
    I: "UFBGA",
    B: "BGA",
    N: "BGA",
    P: "TSSOP",
  };
  const packageName = packages[packageCode];
  const pinCount = pinCounts[pinCode];
  return packageName && pinCount ? `${packageName}${pinCount}` : "";
}

function basePartForOrderable(chip, orderablePart) {
  const orderable = compactStPart(orderablePart);
  const bases = (chip?.part_numbers || []).map(compactStPart).filter(Boolean);
  return bases.find((base) => orderable.startsWith(base)) || stripKnownStOrderSuffix(orderable);
}

/* ── Dark mode ─────────────────────────── */

function initTheme() {
  const saved = localStorage.getItem("theme");
  if (saved === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
  }
  updateThemeToggle();
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme");
  const next = current === "dark" ? "" : "dark";
  if (next) {
    document.documentElement.setAttribute("data-theme", next);
  } else {
    document.documentElement.removeAttribute("data-theme");
  }
  localStorage.setItem("theme", next || "light");
  updateThemeToggle();
}

function updateThemeToggle() {
  const button = $("themeToggle");
  if (!button) return;
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  button.textContent = isDark ? "☾" : "☀";
  button.title = isDark ? "当前深色模式，点击切换浅色模式" : "当前浅色模式，点击切换深色模式";
  button.setAttribute("aria-label", button.title);
  button.classList.toggle("theme-moon", isDark);
  button.classList.toggle("theme-sun", !isDark);
}

/* ── Page switching ────────────────────── */

function switchPage(pageName) {
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.page === pageName);
  });
  document.querySelectorAll(".page").forEach((page) => {
    page.classList.toggle("active", page.id === `page-${pageName}`);
  });
  localStorage.setItem("page", pageName);
}

function initPage() {
  const saved = localStorage.getItem("page") || "home";
  switchPage(saved);
}

/* ── Refresh / load ────────────────────── */

async function refresh() {
  const [appState, catalog, manuals] = await Promise.all([
    getJson("/api/state"),
    getJson("/api/st-catalog"),
    getJson("/api/manuals"),
  ]);
  state.catalog = catalog;
  state.manuals = manuals.manuals || [];

  props("chipCount", "textContent", catalog.summary?.chip_count ?? "-");
  props("familyCount", "textContent", catalog.summary?.family_count ?? "-");
  props("pipelineStatus", "textContent", state.projectState?.summary?.status || appState.summary?.status || "-");
  props("targetChip", "textContent", state.projectState?.metadata?.target_chip || appState.config?.target_chip || "-");

  renderFamilies(catalog);
  renderManualLibrary();
  renderReports(state.projectState?.reports || appState.reports || {});
  await Promise.all([renderChips(), loadProjects(state.activeProject)]);
}

function renderFamilies(catalog) {
  const select = $("familySelect");
  if (!select) return;
  const current = select.value;
  const families = Object.keys(catalog.families || {}).sort();
  select.innerHTML = `<option value="">全部家族</option>` +
    families.map((family) => `<option value="${escapeHtml(family)}">${escapeHtml(family)}</option>`).join("");
  select.value = families.includes(current) ? current : "";
}

async function renderChips() {
  const tbody = $("chipTable");
  if (!tbody) return;
  const params = new URLSearchParams();
  if (state.query) params.set("query", state.query);
  if (state.family) params.set("family", state.family);
  params.set("limit", "300");
  const data = await getJson(`/api/chips?${params}`);
  tbody.innerHTML = data.chips.map((chip) => `
    <tr>
      <td><strong>${escapeHtml(chip.chip_id)}</strong></td>
      <td>${escapeHtml(chip.define_symbol)}</td>
      <td>${escapeHtml(chip.family)}</td>
      <td>${escapeHtml(chip.sdk_name || "-")}</td>
      <td class="path" title="${escapeHtml(chip.startup_path || "")}">${escapeHtml(pathTail(chip.startup_path))}</td>
      <td class="path" title="${escapeHtml(chip.linker_path || "")}">${escapeHtml(pathTail(chip.linker_path))}</td>
    </tr>
  `).join("");
}

function renderReports(reports) {
  const root = $("reports");
  if (!root) return;
  root.innerHTML = ["build", "static_quality", "flash", "serial_debug", "runtime_log_gate", "verify"].map((name) => {
    const report = reports[name];
    const status = statusText(report);
    const details = name === "serial_debug"
      ? [
          `port: ${report?.port || "-"}`,
          `bytes: ${report?.bytes_read ?? "-"}`,
          report?.stdout ? `stdout: ${String(report.stdout).slice(-160)}` : "",
        ].filter(Boolean)
      : name === "runtime_log_gate"
        ? [
            `missing: ${(report?.missing_events || []).join(", ") || "-"}`,
            `forbidden: ${(report?.forbidden_events || []).join(", ") || "-"}`,
          ]
        : [
            `returncode: ${report?.returncode ?? "-"}`,
            `warnings: ${report?.warnings ?? "-"} · errors: ${report?.errors ?? "-"}`,
            `elapsed: ${report?.elapsed_seconds ?? "-"}s`,
          ];
    return `
      <div class="report ${escapeHtml(status)}">
        <div><strong>${name}</strong> · ${escapeHtml(status)}</div>
        ${details.map((line) => `<div>${escapeHtml(line)}</div>`).join("")}
      </div>
    `;
  }).join("");
}

/* ── Projects ──────────────────────────── */

async function loadProjects(preferred = "") {
  const data = await getJson("/api/projects");
  state.projects = data.projects || [];
  renderProjectList();
  if (preferred && state.projects.some((p) => p.project_name === preferred)) {
    await openProject(preferred);
  }
}

function renderProjectList() {
  const root = $("projectList");
  renderHomeProjectList();
  if (!root) return;
  if (!state.projects.length) {
    root.innerHTML = `<div class="empty">暂无项目，点击上方「新建项目」创建</div>`;
    return;
  }
  root.innerHTML = state.projects.map((project) => {
    const name = project.project_name || "?";
    const chip = project.target_chip || "";
    const status = project.status || "";
    const files = project.file_count ?? 0;
    return `
      <div class="project-card" data-project="${escapeHtml(name)}">
        <div class="project-card-left">
          <strong>${escapeHtml(name)}</strong>
          <span>${escapeHtml(chip || "未设置芯片")} · ${escapeHtml(status)} · ${files} 文件</span>
        </div>
        <div class="project-card-actions" onclick="event.stopPropagation()">
          <button class="text-btn danger-text" data-delete-project="${escapeHtml(name)}">删除</button>
        </div>
      </div>
    `;
  }).join("");

  root.querySelectorAll(".project-card").forEach((card) => {
    card.addEventListener("click", () => openProject(card.dataset.project).catch(showError));
  });
  root.querySelectorAll("[data-delete-project]").forEach((btn) => {
    btn.addEventListener("click", () => showDeleteProjectDialog(btn.dataset.deleteProject));
  });
}

function renderHomeProjectList() {
  const root = $("homeProjectList");
  if (!root) return;
  if (!state.projects.length) {
    root.innerHTML = `<div class="empty">暂无项目，先新建一个项目。</div>`;
    return;
  }
  root.innerHTML = state.projects.slice(0, 6).map((project) => {
    const name = project.project_name || "?";
    const chip = project.target_chip || "未设置芯片";
    const status = project.status || "-";
    return `
      <button class="home-project-row" type="button" data-home-project="${escapeHtml(name)}">
        <strong>${escapeHtml(name)}</strong>
        <span>${escapeHtml(chip)} · ${escapeHtml(status)}</span>
      </button>
    `;
  }).join("");
  root.querySelectorAll("[data-home-project]").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        switchPage("workspace");
        await openProject(button.dataset.homeProject);
      } catch (error) {
        showError(error);
      }
    });
  });
}

async function openProject(name) {
  if (!name) return;
  state.activeProject = name;
  clearProjectUploadFiles();
  loadProjectWorkStatusHistory(name);
  state.projectState = await getJson(`/api/projects/${encodeURIComponent(name)}/state`);
  restoreConsoleStates(name);
  renderProjectState(state.projectState);
  $("workspaceWelcome").style.display = "none";
  $("workspaceOpen").style.display = "";
  const metadata = state.projectState?.metadata || {};
  $("projectHeaderName").textContent = name;
  $("projectHeaderChip").textContent = metadata.target_chip || "";
  idleProjectWorkStatus(state.projectState);
}

async function closeProject() {
  state.activeProject = "";
  state.projectState = null;
  state.projectWorkStatusHistory = [];
  clearProjectUploadFiles();
  renderProjectWorkStatusHistory();
  renderProjectState(null);
  $("workspaceOpen").style.display = "none";
  $("workspaceWelcome").style.display = "";
  await loadProjects();
}

function renderProjectState(projectState) {
  if (!projectState) {
    props("projectChipInput", "value", "");
    props("projectPackageInput", "value", "");
    props("projectFiles", "innerHTML", "");
    props("chatDialogLog", "innerHTML", "");
    props("repairDialogLog", "innerHTML", "");
    renderProjectDetails(null);
    renderProjectProgress(null);
    renderProjectBaseStatus(null);
    renderRepairDialog();
    props("cacheStats", "textContent", "cache: -");
    props("projectManualSelector", "innerHTML", "");
    $("projectHeaderName").textContent = "-";
    $("projectHeaderChip").textContent = "";
    setProjectWorkStatus("未打开项目", "打开已有项目或创建新项目开始", "info");
    return;
  }
  const metadata = projectState.metadata || {};
  props("projectChipInput", "value", metadata.target_chip || "");
  props("projectPackageInput", "value", metadata.target_package || "");
  $("pipelineStatus").textContent = projectState.summary?.status || metadata.status || "-";
  $("targetChip").textContent = metadata.target_chip || "-";
  $("projectHeaderName").textContent = state.activeProject || "-";
  $("projectHeaderChip").textContent = metadata.target_chip || "";
  idleProjectWorkStatus(projectState);
  renderReports(projectState.reports || {});
  renderProjectFiles(projectState.files || []);
  renderProjectManualSelector(projectState);
  renderChat(projectState.chat || []);
  renderRepairChat(projectState.repair_chat || []);
  renderProjectDetails(projectState);
  renderProjectProgress(projectState);
  renderProjectBaseStatus(projectState);
  renderRepairDialog();
}

function renderProjectBaseStatus(projectState = state.projectState) {
  const status = $("cubemxBaseStatus");
  const restoreBtn = $("restoreProjectBaseBtn");
  if (!status && !restoreBtn) return;
  if (!projectState) {
    if (status) status.textContent = "未打开项目";
    if (restoreBtn) restoreBtn.disabled = true;
    return;
  }
  const metadata = projectState.metadata || {};
  const projectBase = projectBaseForState(projectState);
  const usesCubeMXBase = projectBase.type === "cubemx_project";
  if (restoreBtn) {
    restoreBtn.disabled = !(usesCubeMXBase || metadata.target_chip);
    restoreBtn.textContent = usesCubeMXBase ? "恢复上传的 CubeMX 工程" : "恢复内置模板";
  }
  if (projectBase.type === "cubemx_project") {
    const toolchain = projectBase.toolchain || "未知工具链";
    const root = projectBase.project_root || projectBase.path || "";
    if (status) status.textContent = `已使用 CubeMX 工程基座 · ${toolchain}${root ? ` · ${root}` : ""}`;
    return;
  }
  if (metadata.template_status === "ready") {
    if (status) status.textContent = `未上传 CubeMX 工程，当前使用内置模板兜底 · ${metadata.template_name || "已就绪"}`;
    return;
  }
  if (status) status.textContent = "推荐上传 CubeMX 工程；未上传时使用内置模板兜底";
}

function projectBaseForState(projectState = state.projectState) {
  const metadata = projectState?.metadata || {};
  return projectState?.project_base || projectState?.context?.project_base || metadata.project_base || {};
}

function projectDetailPayload(projectState = state.projectState) {
  if (!projectState) return {};
  const metadata = projectState.metadata || {};
  return {
    status: projectState.summary?.status || metadata.status || "-",
    metadata,
    context: projectState.context,
    hardware_verification: projectState.hardware_verification || null,
    reports: projectState.reports || {},
    board_preflight: projectState.board_preflight || null,
    requirements: projectState.requirements || null,
    selected_manuals: projectState.selected_manuals || [],
    project_base: projectState.project_base || projectState.context?.project_base || projectState.metadata?.project_base || null,
    generated_project_dir: projectState.generated_project_dir,
    output_dir: projectState.output_dir,
    files: projectState.files || [],
  };
}

function renderProjectDetails(projectState = state.projectState) {
  const output = $("projectOutput");
  if (!output) return;
  updateProjectDetailToggle();
  if (!projectState) {
    output.textContent = "未打开项目。";
    return;
  }
  const payload = projectDetailPayload(projectState);
  output.textContent = state.projectDetailMode === "json"
    ? JSON.stringify(payload, null, 2)
    : projectDetailHumanText(payload);
}

function updateProjectDetailToggle() {
  for (const button of document.querySelectorAll("[data-detail-mode]")) {
    const active = button.dataset.detailMode === state.projectDetailMode;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

function setProjectDetailMode(mode) {
  state.projectDetailMode = mode === "json" ? "json" : "human";
  localStorage.setItem("projectDetailMode", state.projectDetailMode);
  renderProjectDetails(state.projectState);
}

function projectDetailHumanText(payload) {
  const metadata = payload.metadata || {};
  const context = payload.context || {};
  const platform = context.platform || {};
  const capability = platform.mcu_capability || {};
  const template = platform.template || {};
  const routing = context.document_index?.routing || {};
  const reports = payload.reports || {};
  const preflight = payload.board_preflight || null;
  const verification = payload.hardware_verification || null;
  const requirements = payload.requirements || null;
  const selectedManuals = payload.selected_manuals || [];
  const projectBase = payload.project_base || {};
  const files = payload.files || [];
  const parsedArtifacts = context.parsed_artifacts || [];
  const lines = [
    `项目：${metadata.project_name || state.activeProject || "-"}`,
    `当前状态：${payload.status || "-"}`,
    `目标芯片：${metadata.target_chip || "未设置"}`,
    `封装：${metadata.target_package || "未设置"}`,
    `厂商：${metadata.target_vendor || "未设置"}`,
    `工程基座：${projectBase.type === "cubemx_project" ? "CubeMX 工程" : "内置模板"}${projectBase.toolchain ? ` · ${projectBase.toolchain}` : ""}`,
    `模板：${metadata.template_name || "未初始化"}${metadata.template_status ? ` · ${metadata.template_status}` : ""}`,
    `MCU 能力：${capability.family || "-"} · ${capability.status || "-"}`,
    `模板索引：${template.id || "-"} · ${template.status || "-"}`,
    "",
    "路径",
    `- 输出目录：${payload.output_dir || "-"}`,
    `- STM32 工程目录：${payload.generated_project_dir || "尚未准备"}`,
    "",
    "资料与解析",
    `- 项目文件：${files.length} 个`,
    `- 选中手册：${selectedManuals.length} 本`,
    `- 文本 chunk：${routing.text_chunk_count ?? 0}`,
    `- Kimi 视觉页：${routing.kimi_visual_page_count ?? 0}`,
    `- 上下文 digest：${context.digest || "-"}`,
    `- 上下文生成时间：${context.generated_at || "-"}`,
    "",
    "Kimi 解析产物",
  ];
  if (parsedArtifacts.length) {
    for (const item of parsedArtifacts) {
      lines.push(`- ${item.path} · ${item.bytes ?? 0} bytes`);
    }
  } else {
    lines.push("- 暂无");
  }
  lines.push("", "硬件核查");
  lines.push(`- 状态：${verification?.verified ? "已人工确认" : verification?.ready ? "待人工确认" : "不可确认"}`);
  if (verification?.verified_at) lines.push(`- 确认时间：${verification.verified_at}`);
  if (verification && !verification.ready && verification.missing?.length) {
    lines.push(`- 缺失：${verification.missing.join("；")}`);
  }
  lines.push("", "需求文档");
  lines.push(`- 状态：${requirements?.ready ? "可用于生成" : "未就绪"}`);
  if (requirements && !requirements.ready && requirements.missing?.length) {
    lines.push(`- 缺失：${requirements.missing.join("；")}`);
  }
  lines.push("", "代码智能体准备");
  lines.push(`- 工程目录：${payload.generated_project_dir || metadata.generated_project_dir || (metadata.template_status === "ready" ? "已准备" : "未准备")}`);
  lines.push(`- 上下文：${context.digest ? "已生成" : "未生成"}${context.digest ? ` · ${context.digest}` : ""}`);
  lines.push(`- 需求：${requirements?.ready ? "可用" : "未就绪"}`);
  lines.push("", "历史报告（如有）");
  if (preflight) {
    lines.push(`- 硬件检查记录：${boardPreflightStatusLabel(preflight.status)}`);
    lines.push(`  时间：${preflight.generated_at || "-"}`);
    lines.push(`  摘要：${preflight.summary || "-"}`);
    const methods = (preflight.flash_methods || []).map((item) => `${item.method}(${item.status})`).join("，");
    lines.push(`  可用烧录方式：${methods || "-"}`);
    const serialPorts = (preflight.serial?.ports || []).map((item) => `${item.device}${item.openable ? "" : " 不可打开"}`).join("，");
    lines.push(`  调试串口：${preflight.serial?.status || "-"}${serialPorts ? ` · ${serialPorts}` : ""}`);
    const blockers = preflight.blockers || [];
    const warnings = preflight.warnings || [];
    if (blockers.length) lines.push(`  阻止项：${blockers.join("；")}`);
    if (warnings.length) lines.push(`  警告：${warnings.slice(0, 4).join("；")}${warnings.length > 4 ? "；..." : ""}`);
  }
  for (const name of ["build", "static_quality", "flash", "serial_debug", "runtime_log_gate", "verify"]) {
    const report = reports[name];
    lines.push(`- ${name}: ${statusText(report)}${report?.returncode !== undefined ? ` · returncode ${report.returncode}` : ""}`);
  }
  const serialReport = reports.serial_debug || null;
  if (serialReport) {
    lines.push("", "串口输出记录");
    lines.push(`- 端口：${serialReport.port || "-"}`);
    lines.push(`- 波特率：${serialReport.baud || "-"}`);
    lines.push(`- 状态：${serialReport.status || "-"}`);
    lines.push(`- 字节数：${serialReport.bytes_read ?? 0}`);
    const stdout = String(serialReport.stdout || "").trim();
    const stderr = String(serialReport.stderr || "").trim();
    if (stdout) {
      lines.push("```serial");
      lines.push(stdout.slice(-4000));
      lines.push("```");
    } else if (stderr) {
      lines.push("```serial");
      lines.push(stderr.slice(-2000));
      lines.push("```");
    } else {
      lines.push("- 暂无串口输出。");
    }
  }
  const runtimeGate = reports.runtime_log_gate || null;
  if (runtimeGate) {
    lines.push("", "运行日志验收");
    lines.push(`- 状态：${runtimeGate.status || "-"}`);
    lines.push(`- 必需事件：${(runtimeGate.required_events || []).join("，") || "-"}`);
    lines.push(`- 缺失事件：${(runtimeGate.missing_events || []).join("，") || "-"}`);
    lines.push(`- 禁止事件：${(runtimeGate.forbidden_events || []).join("，") || "-"}`);
  }
  if (selectedManuals.length) {
    lines.push("", "引用手册");
    for (const manual of selectedManuals) {
      lines.push(`- ${manual.filename || manual.manual_id || "-"} · ${manual.status || "-"}`);
    }
  }
  return lines.join("\n");
}

function props(id, prop, value) {
  const el = $(id);
  if (el) el[prop] = value;
}

/* ── Manuals ───────────────────────────── */

function manualStatusLabel(status) {
  const labels = {
    uploaded: "未解析",
    parsing: "解析中",
    parsed: "已解析",
    partial: "部分完成",
    failed: "解析失败",
  };
  return labels[status] || status || "未知";
}

function renderManualLibrary() {
  const root = $("manualList");
  if (!root) return;
  if (!state.manuals.length) {
    root.innerHTML = `<div class="empty">暂无手册</div>`;
    return;
  }
  root.innerHTML = state.manuals.map((manual) => {
    const status = manual.status || "uploaded";
    const isParsing = status === "parsing";
    const isParsed = status === "parsed" || status === "partial";
    const canParse = status === "uploaded";
    const canReparse = isParsed || status === "failed";
    const chunks = manual.chunk_count ?? "-";
    const kb = manual.bytes ? (manual.bytes / 1024).toFixed(1) + " KB" : "-";
    const report = manual.parse_report || {};
    const totalPages = report.total_pages;
    const statsParts = [];
    if (totalPages) statsParts.push(`页数: ${totalPages}`);
    if (chunks !== "-") statsParts.push(`chunks: ${chunks}`);
    statsParts.push(kb);
    const statsText = statsParts.join(" · ");
    const errorText = status === "failed" ? `<span class="manual-error">${escapeHtml(manual.error || "")}</span>` : "";
    return `
    <div class="manual-row">
      <div>
        <div class="manual-title-row">
          <strong>${escapeHtml(manual.filename || manual.manual_id)}</strong>
          <span class="status-badge status-${escapeHtml(status)}"${status === "parsing" ? ` data-parse-progress="${escapeHtml(manual.manual_id)}"` : ""}>${status === "parsing" ? "解析中 0s" : manualStatusLabel(status)}</span>
        </div>
        <span>${escapeHtml(statsText)}</span>
        ${errorText}
        <span class="path">${escapeHtml(manual.manual_id)}</span>
      </div>
      <div class="manual-row-actions">
        ${canParse ? `<button data-parse-manual="${escapeHtml(manual.manual_id)}" class="text-btn">解析</button>` : ""}
        ${isParsing ? `<button data-manual-progress="${escapeHtml(manual.manual_id)}" class="text-btn">进度</button>` : ""}
        ${canReparse ? `<button data-reparse-manual="${escapeHtml(manual.manual_id)}" class="text-btn">重新解析</button>` : ""}
        ${isParsed ? `<button data-view-manual="${escapeHtml(manual.manual_id)}" class="text-btn">查看</button>` : ""}
        <button data-delete-manual="${escapeHtml(manual.manual_id)}" class="text-btn danger-text">删除</button>
      </div>
    </div>
  `}).join("");
  document.querySelectorAll("[data-parse-manual]").forEach((button) => {
    button.addEventListener("click", () => parseManual(button.dataset.parseManual).catch(showError));
  });
  document.querySelectorAll("[data-reparse-manual]").forEach((button) => {
    button.addEventListener("click", () => reparseManual(button.dataset.reparseManual).catch(showError));
  });
  document.querySelectorAll("[data-manual-progress]").forEach((button) => {
    button.addEventListener("click", () => {
      openManualParseProgress(button.dataset.manualProgress);
      pollProgress(button.dataset.manualProgress);
    });
  });
  document.querySelectorAll("[data-view-manual]").forEach((button) => {
    button.addEventListener("click", () => viewManual(button.dataset.viewManual));
  });
  document.querySelectorAll("[data-delete-manual]").forEach((button) => {
    button.addEventListener("click", () => deleteManual(button.dataset.deleteManual).catch(showError));
  });
}

function renderProjectManualSelector(projectState) {
  const root = $("projectManualSelector");
  if (!root) return;
  const selected = new Set(projectState?.metadata?.manual_ids || []);
  if (!state.manuals.length) {
    root.innerHTML = `<div class="empty">请先在上传手册</div>`;
    return;
  }
  root.innerHTML = state.manuals.map((manual) => `
    <label class="manual-choice">
      <input type="checkbox" value="${escapeHtml(manual.manual_id)}" ${selected.has(manual.manual_id) ? "checked" : ""} />
      <span>
        <strong>${escapeHtml(manual.filename || manual.manual_id)}</strong>
        <small>${escapeHtml(manual.status || "-")} · chunks: ${escapeHtml(manual.chunk_count ?? "-")}</small>
      </span>
    </label>
  `).join("");
}

function renderProjectFiles(files) {
  const root = $("projectFiles");
  if (!root) return;
  if (!files.length) {
    root.innerHTML = `<div class="empty">暂无文件</div>`;
    return;
  }
  root.innerHTML = files.map((file) => `
    <div class="file-row">
      <strong>${escapeHtml(file.path)}</strong>
      <span>${escapeHtml(file.kind)} · ${escapeHtml(file.bytes)} bytes</span>
    </div>
  `).join("");
}

/* ── Chat ──────────────────────────────── */

function renderChat(messages) {
  const roots = chatLogRoots();
  if (!roots.length) return;
  const previousScrollTop = Object.fromEntries(roots.map((root) => [root.id, root.scrollTop]));
  for (const root of roots) {
    root.innerHTML = "";
  }
  for (const message of messages) {
    appendChatMessage(message.role, message.content, { reasoning: message.reasoning_content || "", skipScroll: true });
  }
  for (const root of roots) {
    const pane = chatScrollStates[root.id];
    if (pane?.streaming && pane.userLocked) {
      root.scrollTop = previousScrollTop[root.id] || 0;
    } else {
      root.scrollTop = root.scrollHeight;
    }
  }
  renderChatDialogStatus();
}

function appendChatMessage(role, content, options = {}) {
  const roots = chatLogRoots();
  if (!roots.length) return {};
  const instances = [];
  const api = {
    item: null,
    contentNode: null,
    reasoningNode: null,
    streaming: Boolean(options.streaming),
    contentRaw: content || "",
    reasoningRaw: options.reasoning || "",
    setContent(value) {
      api.contentRaw = value || "";
      for (const instance of instances) instance.scheduleContentRender();
    },
    appendContent(value) {
      api.contentRaw += value || "";
      for (const instance of instances) instance.scheduleContentRender();
    },
    setReasoning(value) {
      api.reasoningRaw = value || "";
      for (const instance of instances) instance.scheduleReasoningRender();
    },
    appendReasoning(value) {
      api.reasoningRaw += value || "";
      for (const instance of instances) instance.scheduleReasoningRender();
    },
    addClass(className) {
      for (const instance of instances) instance.item.classList.add(className);
    },
    finish() {
      api.streaming = false;
      for (const instance of instances) instance.finish();
      renderChatDialogStatus();
    },
  };

  for (const root of roots) {
    const instance = createChatMessageInstance(root, role, api, options);
    instances.push(instance);
    if (!api.item) {
      api.item = instance.item;
      api.contentNode = instance.contentNode;
      api.reasoningNode = instance.reasoningNode;
    }
  }
  if (!options.skipScroll) {
    if (Object.values(chatScrollStates).some((pane) => pane.streaming)) {
      scheduleChatAutoScroll();
    } else {
      for (const id of CHAT_LOG_IDS) scrollChatToBottom(id);
    }
  }
  renderChatDialogStatus();
  return api;
}

function chatLogRoots() {
  return CHAT_LOG_IDS.map((id) => $(id)).filter(Boolean);
}

function createChatMessageInstance(root, role, api, options = {}) {
  const item = document.createElement("div");
  item.className = `chat-message ${role}`;
  const label = document.createElement("strong");
  label.className = "chat-role";
  label.textContent = role;
  const contentNode = document.createElement("div");
  contentNode.className = role === "assistant" ? "chat-content markdown-body" : "chat-content";
  item.append(label);
  let reasoningNode = null;
  let reasoningScroll = null;
  let reasoningDetails = null;
  let contentRenderTimer = null;
  let reasoningRenderTimer = null;
  const renderContentNow = () => {
    if (contentRenderTimer) {
      clearTimeout(contentRenderTimer);
      contentRenderTimer = null;
    }
    if (role === "assistant") {
      setMarkdownContent(contentNode, api.contentRaw);
    } else {
      contentNode.textContent = api.contentRaw;
    }
    if (api.streaming) scheduleChatAutoScroll();
  };
  const renderReasoningNow = () => {
    if (reasoningRenderTimer) {
      clearTimeout(reasoningRenderTimer);
      reasoningRenderTimer = null;
    }
    if (!reasoningNode) return;
    setMarkdownContent(reasoningNode, api.reasoningRaw);
    maybeAutoScrollStreamingPane(reasoningNode, reasoningScroll, () => api.streaming);
    if (api.streaming) scheduleChatAutoScroll();
  };
  const scheduleContentRender = () => {
    if (!api.streaming) {
      renderContentNow();
      return;
    }
    if (contentRenderTimer) return;
    contentRenderTimer = setTimeout(renderContentNow, CHAT_STREAM_RENDER_DELAY_MS);
  };
  const scheduleReasoningRender = () => {
    if (!api.streaming) {
      renderReasoningNow();
      return;
    }
    if (reasoningRenderTimer) return;
    reasoningRenderTimer = setTimeout(renderReasoningNow, CHAT_STREAM_RENDER_DELAY_MS);
  };
  if (role === "assistant" && (options.streaming || options.reasoning)) {
    const details = document.createElement("details");
    details.className = "chat-reasoning";
    details.open = Boolean(options.streaming);
    const summary = document.createElement("summary");
    summary.textContent = "思考";
    reasoningNode = document.createElement("div");
    reasoningNode.className = "reasoning-content markdown-body";
    reasoningDetails = details;
    reasoningScroll = createStreamingPaneScrollState();
    bindStreamingPaneScrollEvents(reasoningNode, reasoningScroll, () => api.streaming);
    renderReasoningNow();
    details.append(summary, reasoningNode);
    item.append(details);
  }
  renderContentNow();
  item.append(contentNode);
  root.append(item);
  return {
    item,
    contentNode,
    reasoningNode,
    scheduleContentRender,
    scheduleReasoningRender,
    finish() {
      renderContentNow();
      renderReasoningNow();
      if (reasoningDetails) {
        reasoningDetails.open = false;
        reasoningDetails.hidden = !api.reasoningRaw;
      }
      stopStreamingPaneAutoScroll(reasoningScroll);
    },
  };
}

function openChatDialog() {
  renderChatDialogStatus();
  $("chatDialog")?.removeAttribute("hidden");
  const pane = chatScrollStates.chatDialogLog;
  if (!pane?.streaming || !pane.userLocked) {
    scrollChatToBottom("chatDialogLog");
  }
  $("chatInput")?.focus();
}

async function openChatDialogWithHardwareGate() {
  if (!(await ensureHardwareVerifiedForNextStep("需求对话"))) return;
  openChatDialog();
}

function closeChatDialog() {
  $("chatDialog")?.setAttribute("hidden", "");
}

function renderChatDialogStatus() {
  const status = Object.values(chatScrollStates).some((pane) => pane.streaming) ? "streaming" : "ready";
  const count = $("chatDialogLog")?.children.length || 0;
  props("chatDialogStatus", "textContent", `${status} · ${count} 条消息`);
}

/* ── Repair chat ───────────────────────── */

function resetRepairDialog(options = {}) {
  repairDialogState.status = "idle";
  repairDialogState.log = "";
  repairDialogState.pendingUser = "";
  repairDialogState.serialLog = "";
  repairDialogState.serialStatus = "未读取";
  if (options.persist !== false) saveRepairDialogState();
  renderRepairDialog();
}

function openRepairDialog() {
  renderRepairDialog();
  $("repairDialog")?.removeAttribute("hidden");
  $("repairInput")?.focus();
}

function closeRepairDialog() {
  $("repairDialog")?.setAttribute("hidden", "");
}

function renderRepairChat(messages = state.projectState?.repair_chat || []) {
  const root = $("repairDialogLog");
  if (!root) return;
  if (!messages.length) {
    root.innerHTML = `<div class="empty">暂无调试修复对话。描述板上现象后，代码智能体会基于已有工程做增量修复。</div>`;
  } else {
    root.innerHTML = messages.map((message) => {
      const role = String(message.role || "assistant");
      const content = String(message.content || "");
      const body = role === "assistant" ? renderMarkdown(content) : escapeHtml(content);
      return `
        <div class="chat-message ${escapeHtml(role)}">
          <strong class="chat-role">${escapeHtml(role)}</strong>
          <div class="${role === "assistant" ? "chat-content markdown-body" : "chat-content"}">${body}</div>
        </div>
      `;
    }).join("");
    root.scrollTop = root.scrollHeight;
  }
  props("repairChatCount", "textContent", `${messages.length} 条`);
}

function renderRepairDialog() {
  const messages = [...(state.projectState?.repair_chat || [])];
  if (repairDialogState.pendingUser) messages.push({ role: "user", content: repairDialogState.pendingUser });
  renderRepairChat(messages);
  props("repairDialogStatus", "textContent", repairDialogStatusText());
  const log = $("repairEventLog");
  if (log) {
    log.textContent = repairDialogState.log || "暂无事件日志。";
    log.scrollTop = log.scrollHeight;
  }
  const lines = repairDialogState.log.split("\n").filter(Boolean).length;
  props("repairEventCount", "textContent", `${lines} 行`);
  const serial = $("repairSerialOutput");
  if (serial && serial.value !== repairDialogState.serialLog) serial.value = repairDialogState.serialLog;
  const serialBytes = new Blob([repairDialogState.serialLog || ""]).size;
  props("repairSerialStatus", "textContent", `${repairDialogState.serialStatus || "未读取"} · ${serialBytes} bytes`);
}

function repairDialogStatusText() {
  const count = state.projectState?.repair_chat?.length || 0;
  const status = repairStreamActive ? "running" : (repairDialogState.status || "ready");
  return `${status} · ${count} 条消息`;
}

function appendRepairEventLog(line) {
  repairDialogState.log += line.endsWith("\n") ? line : `${line}\n`;
  saveRepairDialogState();
  renderRepairDialog();
}

function syncRepairSerialFromInput() {
  repairDialogState.serialLog = $("repairSerialOutput")?.value || "";
  repairDialogState.serialStatus = repairDialogState.serialLog ? "手动内容" : "未读取";
  saveRepairDialogState();
  renderRepairDialog();
}

function repairEventLine(type, data = {}) {
  if (type === "repair_stream_start") return `[repair_stream_start] 项目: ${data.project || activeProjectName()}\n`;
  if (type === "repair_prepare") return `[repair_prepare] ${data.project || ""} · ${data.project_dir || ""}\n`;
  if (type === "repair_auto_debug_start") {
    return `[repair_auto_debug_start] 自动复位并采集串口 · ${data.capture_seconds || "-"}s · ${data.reset_command || "无复位命令"}\n`;
  }
  if (type === "repair_auto_debug_done") {
    return `[repair_auto_debug_done] ${data.status || ""} · reset=${data.reset_status || "-"} · ${data.port || "-"} · ${data.bytes_read || 0} bytes · ${data.report || ""}\n`;
  }
  if (type === "repair_context") return `[repair_context] round ${data.round ?? "-"} · ${data.kind || ""} · ${data.path || ""}\n`;
  if (type === "repair_backend") return `[repair_backend] ${data.backend || "-"} · ${data.model || "-"} · ${data.command || "-"}\n`;
  if (type === "reuse") return `[reuse] ${data.kind || ""} · ${data.message || ""}\n`;
  if (type === "sdk_index_start") return `[sdk_index_start] ${data.sdk_path || ""} · ${data.reason || ""}\n`;
  if (type === "opencode_context_ready") return `[代码智能体上下文] round ${data.round ?? "-"} · ${data.phase || ""} · ${data.task || ""}\n`;
  if (type === "llm_request") return `[llm_request] round ${data.round ?? "-"} · ${data.phase || ""} · ${data.title || ""} · ${data.model || ""}\n`;
  if (type === "opencode_event") {
    const bits = [data.kind, data.raw_type, data.tool, data.status, data.summary || data.label].filter(Boolean).join(" · ");
    return `[代码智能体事件] ${bits}\n`;
  }
  if (type === "opencode_file_touched" || type === "opencode_files_changed") {
    return `[代码智能体文件] ${data.count || 0} 个文件\n${(data.files || []).join("\n")}${data.files?.length ? "\n" : ""}`;
  }
  if (type === "local_tool_start") return `[tool_start] ${data.tool || ""} · ${JSON.stringify(data.args || {})}\n`;
  if (type === "local_tool_done") return `[tool_done] ${data.tool || ""} · ${data.elapsed_seconds || 0}s · ${JSON.stringify(data.result || {}).slice(0, 2000)}\n`;
  if (type === "files_written") return `[files_written] round ${data.round ?? "-"} · ${data.count || 0} 个文件\n${(data.files || []).join("\n")}${data.files?.length ? "\n" : ""}`;
  if (type === "repair_codegen_done") return `[repair_codegen_done] round ${data.round ?? "-"} · ${data.response_path || ""}\n${(data.files_written || []).join("\n")}${data.files_written?.length ? "\n" : ""}`;
  if (type === "repair_build_start") return `[repair_build_start] ${data.command || ""} · ${data.cwd || ""}\n`;
  if (type === "repair_build_done") return `[repair_build_done] ${data.status || ""} · returncode ${data.returncode ?? "-"} · warnings ${data.warnings ?? "-"} · errors ${data.errors ?? "-"} · ${data.report || ""}\n`;
  if (type === "repair_static_quality_done") return `[repair_static_quality_done] ${data.status || ""} · findings ${data.finding_count ?? data.findings ?? 0} · ${data.report || ""}\n`;
  if (type === "repair_result") return `[repair_result] ${data.status || ""} · round ${data.round ?? "-"}\n`;
  if (type === "done") return `[done] ${data.result?.status || "unknown"}\n`;
  if (type === "error") return `[error] ${data.error || "repair stream failed"}\n`;
  if (type === "heartbeat") return `[heartbeat]\n`;
  return `[${type}] ${JSON.stringify(data).slice(0, 3000)}\n`;
}

async function sendRepair() {
  const name = activeProjectName();
  if (!name) return;
  const input = $("repairInput");
  const message = input?.value.trim() || "";
  if (!message) return;
  repairDialogState.serialLog = $("repairSerialOutput")?.value || repairDialogState.serialLog || "";
  input.value = "";
  repairDialogState.status = "running";
  repairDialogState.pendingUser = message;
  appendRepairEventLog(`[start] 项目: ${name}\n`);
  setProjectWorkStatus("调试修复中...", "详情见调试修复窗口", "running");
  renderRepairChat([...(state.projectState?.repair_chat || []), { role: "user", content: message }]);
  repairStreamActive = true;
  $("sendRepairBtn").disabled = true;
  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(name)}/repair-stream`,
      { message, serial_log: repairDialogState.serialLog },
      (event) => {
        const data = event.data || {};
        appendRepairEventLog(repairEventLine(event.type, data));
        if (event.type === "repair_auto_debug_start") {
          setProjectWorkStatus("自动复位并读取串口", `${data.capture_seconds || "-"}s`, "running");
        } else if (event.type === "repair_auto_debug_done") {
          const text = data.stdout || data.stderr || "";
          if (text) repairDialogState.serialLog = text;
          repairDialogState.serialStatus = `自动复位 ${data.status || "unknown"} · ${data.port || "-"} · ${data.bytes_read || 0} bytes`;
          renderRepairDialog();
          setProjectWorkStatus("自动复位串口采集完成", repairDialogState.serialStatus, data.status === "captured" ? "done" : "warning");
        } else if (event.type === "repair_backend") {
          setProjectWorkStatus("代码智能体调试修复已启动", data.model || data.agent || "", "running");
        } else if (event.type === "opencode_event") {
          if (data.kind === "tool") setProjectWorkStatus(`调试工具: ${data.tool || "-"}`, data.summary || data.status || "", "running");
          if (data.kind === "reasoning") setProjectWorkStatus("代码智能体正在分析修复", data.summary || "", "running");
        } else if (event.type === "opencode_file_touched" || event.type === "opencode_files_changed") {
          setProjectWorkStatus("调试修复已修改文件", `${data.count || 0} 个文件`, "running");
        } else if (event.type === "repair_build_done") {
          setProjectWorkStatus(data.status === "passed" ? "调试修复构建通过" : "调试修复构建失败", `warnings ${data.warnings || 0} · errors ${data.errors || 0}`, data.status === "passed" ? "done" : "warning");
        } else if (event.type === "done") {
          state.projectState = data.state;
          repairDialogState.status = data.result?.status || "done";
          repairDialogState.pendingUser = "";
          renderProjectState(data.state);
          setProjectWorkStatus("调试修复完成", data.result?.status || "done", data.result?.status === "repair_build_passed" ? "done" : "warning");
        } else if (event.type === "error") {
          if (data.state) {
            state.projectState = data.state;
            repairDialogState.pendingUser = "";
            renderProjectState(data.state);
          }
          throw new Error(data.error || "repair stream failed");
        }
      }
    );
  } catch (error) {
    const msg = error?.message || String(error);
    repairDialogState.status = "failed";
    appendRepairEventLog(`[error] ${msg}\n`);
    setProjectWorkStatus("调试修复失败", msg, "failed");
  } finally {
    repairStreamActive = false;
    $("sendRepairBtn").disabled = false;
    saveRepairDialogState();
    renderRepairDialog();
    renderProjectProgress(state.projectState);
  }
}

async function captureRepairSerial() {
  const name = activeProjectName();
  if (!name) return;
  const seconds = Number($("repairSerialSeconds")?.value || 5);
  $("captureRepairSerialBtn").disabled = true;
  repairDialogState.serialStatus = "读取中";
  appendRepairEventLog(`[serial_capture_start] ${seconds}s\n`);
  setProjectWorkStatus("读取调试串口中...", `${seconds}s`, "running");
  try {
    const data = await postJson(`/api/projects/${encodeURIComponent(name)}/repair-serial`, { capture_seconds: seconds });
    state.projectState = data.state;
    const result = data.result || {};
    const stdout = result.stdout || "";
    const stderr = result.stderr || "";
    repairDialogState.serialLog = stdout || stderr || "";
    repairDialogState.serialStatus = `${result.status || "unknown"} · ${result.port || "-"} · ${result.bytes_read || 0} bytes`;
    appendRepairEventLog(`[serial_capture_done] ${repairDialogState.serialStatus} · ${result.report || ""}\n`);
    renderProjectState(data.state);
    setProjectWorkStatus("串口读取完成", repairDialogState.serialStatus, result.status === "captured" ? "done" : "warning");
  } catch (error) {
    const msg = error?.message || String(error);
    repairDialogState.serialStatus = "读取失败";
    appendRepairEventLog(`[serial_capture_error] ${msg}\n`);
    setProjectWorkStatus("串口读取失败", msg, "failed");
  } finally {
    $("captureRepairSerialBtn").disabled = false;
    saveRepairDialogState();
    renderRepairDialog();
  }
}

function clearRepairSerial() {
  repairDialogState.serialLog = "";
  repairDialogState.serialStatus = "未读取";
  saveRepairDialogState();
  renderRepairDialog();
}

/* ── SSE stream ────────────────────────── */

async function postEventStream(url, payload, onEvent) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `${res.status} ${res.statusText}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let splitAt;
    while ((splitAt = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, splitAt);
      buffer = buffer.slice(splitAt + 2);
      const event = parseSseBlock(block);
      if (event) onEvent(event);
    }
  }
  if (buffer.trim()) {
    const event = parseSseBlock(buffer);
    if (event) onEvent(event);
  }
}

function parseSseBlock(block) {
  let type = "message";
  const data = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) type = line.slice(6).trim();
    if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
  }
  if (!data.length) return null;
  return { type, data: JSON.parse(data.join("\n")) };
}

/* ── Actions ───────────────────────────── */

let _selectedChip = null;
let _chipSearchTimer = null;

function showNewProjectDialog() {
  $("newProjectName").value = "";
  $("newProjectChip").value = "";
  $("newProjectChipResults").innerHTML = "";
  $("newProjectChipSelected").textContent = "";
  $("newProjectCreate").disabled = true;
  _selectedChip = null;
  $("newProjectFamily").innerHTML = '<option value="">全部家族</option>';
  if (state.catalog) {
    const families = Object.keys(state.catalog.families || {}).sort();
    families.forEach((f) => {
      const opt = document.createElement("option");
      opt.value = f;
      opt.textContent = f;
      $("newProjectFamily").appendChild(opt);
    });
  }
  $("newProjectDialog").removeAttribute("hidden");
  $("newProjectName").focus();
}

function updateCreateButton() {
  const name = $("newProjectName").value.trim();
  $("newProjectCreate").disabled = !name || !selectedTargetChip(_selectedChip);
}

function selectChipInDialog(chip) {
  _selectedChip = chip;
  const part = selectedTargetChip(chip);
  const cmsis = chip.define_symbol || chip.chip_id || "";
  const pkg = inferStm32Package(part);
  $("newProjectChipSelected").textContent =
    `已选择: ${part} · ${chip.family || ""} · ${chip.sdk_name || ""}` +
    (cmsis ? ` · CMSIS: ${cmsis}` : "") +
    (pkg ? ` · ${pkg}` : "");
  $("newProjectChip").value = part;
  updateCreateButton();
  // Highlight in table
  document.querySelectorAll("#newProjectChipResults tr").forEach((row) => {
    row.classList.toggle("selected", row.dataset.chipId === chip.chip_id && row.dataset.part === chip._orderablePart);
  });
}

async function searchChipsForNewProject() {
  const query = $("newProjectChip").value.trim();
  const family = $("newProjectFamily").value;
  if (!query && !family) {
    $("newProjectChipResults").innerHTML = "";
    return;
  }
  try {
    const params = new URLSearchParams();
    if (query) params.set("query", query);
    if (family) params.set("family", family);
    params.set("limit", "30");
    const data = await getJson(`/api/chips?${params}`);
    const chips = data.chips || [];
    if (!chips.length) {
      $("newProjectChipResults").innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:16px">未找到匹配芯片</td></tr>';
      return;
    }
    // Expand CMSIS density buckets into concrete selectable order-code candidates.
    let rows = [];
    chips.forEach((chip) => {
      const parts = chip.orderable_part_numbers && chip.orderable_part_numbers.length ? chip.orderable_part_numbers : [];
      parts.forEach((part) => {
        rows.push({ part, basePart: basePartForOrderable(chip, part), chip });
      });
    });
    // If query is specific, filter rows by query match (strip package/temp suffix)
    if (query) {
      const rawQuery = compactStPart(query);
      const q = stripKnownStOrderSuffix(query);
      rows = rows.filter((r) => {
        const p = compactStPart(r.part);
        if (isConcreteStPart(rawQuery)) {
          return p === rawQuery;
        }
        const base = compactStPart(r.basePart);
        return p.includes(q) || base.includes(q) || q.includes(base);
      });
    }
    if (!rows.length) {
      $("newProjectChipResults").innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:16px">未找到匹配型号</td></tr>';
      return;
    }
    $("newProjectChipResults").innerHTML = rows.map(({part, basePart, chip}, i) => {
      const family = chip.family || "";
      const sdk = chip.sdk_name || "";
      const pkg = inferStm32Package(part);
      const isSelected = _selectedChip && _selectedChip.chip_id === chip.chip_id && _selectedChip._orderablePart === part;
      return `
      <tr class="${isSelected ? "selected" : ""}" data-chip-id="${escapeHtml(chip.chip_id)}" data-part="${escapeHtml(part)}">
        <td><strong>${escapeHtml(part)}</strong></td>
        <td>${escapeHtml(pkg || family)}</td>
        <td>${escapeHtml(sdk)}</td>
        <td style="font-size:11px;color:var(--text-muted)">${escapeHtml(basePart)} / ${escapeHtml(chip.define_symbol || "")}</td>
      </tr>
    `}).join("");
    document.querySelectorAll("#newProjectChipResults tr").forEach((row) => {
      row.addEventListener("click", () => {
        const chip = chips.find((c) => c.chip_id === row.dataset.chipId);
        if (chip) {
          chip._orderablePart = row.dataset.part;
          chip._basePart = basePartForOrderable(chip, row.dataset.part);
          selectChipInDialog(chip);
        }
      });
    });
  } catch (e) {
    // ignore
  }
}

async function createProject() {
  const name = $("newProjectName").value.trim();
  if (!name || !_selectedChip) return;
  const chip = selectedTargetChip(_selectedChip);
  if (!chip) return;
  const targetPackage = inferStm32Package(chip);
  const data = await postJson("/api/projects", { project_name: name });
  const metadataResult = await postJson(`/api/projects/${encodeURIComponent(name)}/metadata`, {
    target_chip: chip,
    target_vendor: "STMicroelectronics",
    target_package: targetPackage,
  });
  $("newProjectDialog").setAttribute("hidden", "");
  _selectedChip = null;
  await loadProjects();
  await openProject(name);
  showTemplateInitStatus(metadataResult.template, "新项目已创建");
}

function showDeleteProjectDialog(projectName) {
  $("deleteProjectMessage").textContent = `确定要删除项目「${projectName}」吗？`;
  $("deleteProjectInput").value = "";
  $("deleteProjectOk").disabled = true;
  $("deleteProjectDialog").removeAttribute("hidden");
  $("deleteProjectInput").focus();
  $("deleteProjectDialog")._projectName = projectName;
}

async function deleteProject() {
  const name = $("deleteProjectDialog")._projectName;
  if (!name) return;
  $("deleteProjectDialog").setAttribute("hidden", "");
  const res = await fetch(`/api/projects/${encodeURIComponent(name)}`, { method: "DELETE" });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  if (state.activeProject === name) {
    await closeProject();
  }
  await loadProjects();
}

function renderDeleteImpactList(rootId, items, kind) {
  const root = $(rootId);
  if (!root) return;
  root.innerHTML = "";
  const mark = kind === "delete" ? "删除" : "保留";
  for (const item of items) {
    const value = typeof item === "string" ? { path: item } : item;
    const li = document.createElement("li");
    const markNode = document.createElement("span");
    markNode.className = "impact-mark";
    markNode.textContent = mark;
    const body = document.createElement("span");
    const code = document.createElement("code");
    code.textContent = value.path || "-";
    body.appendChild(code);
    if (value.note) {
      const note = document.createElement("small");
      note.textContent = value.note;
      body.appendChild(note);
    }
    li.appendChild(markNode);
    li.appendChild(body);
    root.appendChild(li);
  }
}

function configureGeneratedProjectDeleteDialog(options) {
  $("deleteGeneratedProjectTitle").textContent = options.title;
  $("deleteGeneratedProjectMessage").textContent = options.message;
  $("deleteGeneratedProjectAlert").textContent = options.alert;
  renderDeleteImpactList("deleteGeneratedProjectDeleteList", options.deleteItems || [], "delete");
  renderDeleteImpactList("deleteGeneratedProjectKeepList", options.keepItems || [], "keep");
  $("deleteGeneratedProjectInput").value = "";
  $("deleteGeneratedProjectOk").disabled = true;
  $("deleteGeneratedProjectOk").textContent = options.confirmText;
  $("deleteGeneratedProjectDialog")._mode = options.mode;
  $("deleteGeneratedProjectDialog").removeAttribute("hidden");
  $("deleteGeneratedProjectInput").focus();
}

function showDeleteGeneratedProjectDialog() {
  const name = activeProjectName();
  if (!name) return;
  const projectBase = projectBaseForState();
  const usesCubeMXBase = projectBase.type === "cubemx_project";
  const baseLabel = usesCubeMXBase ? "上传的 CubeMX 工程基座" : "标准 STM32 模板";
  configureGeneratedProjectDeleteDialog({
    mode: "reset-template",
    title: `删除并恢复${baseLabel}：${name}`,
    message: `这会清空项目「${name}」的生成侧产物，然后重新恢复一份${baseLabel}。`,
    alert: `输入 yes 后会立即删除红色清单中的内容，并尝试恢复${baseLabel}。此操作不可撤销。`,
    confirmText: `删除并恢复${usesCubeMXBase ? "CubeMX 基座" : "标准模板"}`,
    deleteItems: [
      { path: "chat_history.jsonl", note: "需求对话记录" },
      { path: "repair_chat.jsonl", note: "调试修复对话记录" },
      { path: "requirements.md", note: "从对话整理出的需求文档" },
      { path: "project_config.json", note: "本次工程生成配置" },
      { path: "project_context.json", note: "项目上下文缓存" },
      { path: "logs/", note: "项目会话日志" },
      { path: "output/stm32_project/", note: "当前 STM32 工程" },
      { path: "output/reports/", note: "工程生成报告目录" },
      { path: "output/model_outputs/", note: "模型计划与生成响应" },
      { path: "output/repair/", note: "自动修复上下文" },
      { path: "output/logs/", note: "生成事件和工具写入日志" },
      { path: "output/reports/build_report.json", note: "构建报告" },
      { path: "output/reports/static_quality_report.json", note: "静态质量报告" },
      { path: "output/reports/flash_report.json", note: "烧录报告" },
      { path: "output/reports/serial_debug_report.json", note: "串口输出记录" },
      { path: "output/reports/runtime_log_gate_report.json", note: "运行日志验收报告" },
      { path: "output/reports/verify_report.json", note: "验证报告" },
      { path: "output/reports/board_preflight_report.json", note: "历史硬件检查记录" },
      { path: "output/pipeline_summary.json", note: "流水线摘要" },
      { path: "output/其他非硬件解析产物", note: "除绿色清单外的 output 生成内容" },
    ],
    keepItems: [
      { path: "project.json", note: "项目基础信息" },
      { path: "uploads/", note: "上传的原理图/资料" },
      ...(usesCubeMXBase ? [{ path: "uploads/cubemx_project/", note: "原始 CubeMX 工程压缩包" }] : []),
      ...(usesCubeMXBase ? [{ path: "output/base_project/", note: "已验证的 CubeMX 工程基座" }] : []),
      ...(usesCubeMXBase ? [{ path: "output/agent_overlay/", note: "AI 生成的 BSP、模块和 embedded_agent.mk" }] : []),
      { path: "output/analysis/hardware_knowledge.md", note: "Kimi 已解析硬件信息" },
      { path: "output/analysis/pin_map.json", note: "Kimi 已解析引脚映射" },
      { path: "output/analysis/board_profile.json", note: "人工核查用板级描述" },
      { path: "output/analysis/raw_schematic_pages.json", note: "原理图解析原始结果" },
      { path: "output/analysis/schematic_pages/", note: "原理图页面图像" },
      { path: "derived/selected_manuals.md", note: "项目引用手册摘要" },
    ],
  });
}

function showRollbackGeneratedProjectDialog() {
  const name = activeProjectName();
  if (!name) return;
  const cleanup = state.projectState?.generated_cleanup || {};
  const usesCubeMXBase = projectBaseForState().type === "cubemx_project";
  configureGeneratedProjectDeleteDialog({
    mode: "rollback-stm32",
    title: `回退生成工程：${name}`,
    message: `这只会删除项目「${name}」本次生成出来的 STM32 工程、生成报告和可重建缓存，不会删除需求、上传文件或 Kimi 解析结果。`,
    alert: `当前检测到 ${cleanup.count || 0} 项可清理生成产物。输入 yes 后只删除红色清单中的生成产物；绿色清单会完整保留。`,
    confirmText: "回退生成工程",
    deleteItems: [
      { path: "output/stm32_project/", note: "本次生成的 STM32 工程目录" },
      { path: "repair_chat.jsonl", note: "调试修复对话记录" },
      { path: "output/sdk/", note: "SDK 索引缓存，下次生成会自动重建" },
      { path: "output/reports/", note: "历史生成报告目录" },
      { path: "output/pipeline_summary.json", note: "流水线摘要" },
      { path: "output/reports/build_report.json", note: "构建报告" },
      { path: "output/reports/validation_report.json", note: "工程生成前置校验报告" },
      { path: "output/reports/static_quality_report.json", note: "静态质量报告" },
      { path: "output/reports/flash_report.json", note: "烧录报告" },
      { path: "output/reports/serial_debug_report.json", note: "串口输出记录" },
      { path: "output/reports/runtime_log_gate_report.json", note: "运行日志验收报告" },
      { path: "output/reports/verify_report.json", note: "验证报告" },
      { path: "output/model_outputs/", note: "模型计划与生成响应" },
      { path: "output/repair/", note: "自动修复上下文" },
      { path: "output/logs/git_events.jsonl", note: "工程 Git 事件" },
      { path: "output/logs/model_write_events.jsonl", note: "模型写入事件" },
      { path: "output/logs/opencode_events/", note: "代码智能体流式事件日志" },
    ],
    keepItems: [
      { path: "chat_history.jsonl", note: "需求对话" },
      { path: "requirements.md", note: "需求文档" },
      { path: "project_config.json", note: "工程生成配置" },
      { path: "project.json", note: "项目基础信息" },
      { path: "uploads/", note: "上传的原理图/资料" },
      ...(usesCubeMXBase ? [{ path: "uploads/cubemx_project/", note: "原始 CubeMX 工程压缩包" }] : []),
      ...(usesCubeMXBase ? [{ path: "output/base_project/", note: "已验证的 CubeMX 工程基座" }] : []),
      ...(usesCubeMXBase ? [{ path: "output/agent_overlay/", note: "AI 生成的 BSP、模块和 embedded_agent.mk" }] : []),
      { path: "output/analysis/hardware_knowledge.md", note: "Kimi 已解析硬件信息" },
      { path: "output/analysis/pin_map.json", note: "Kimi 已解析引脚映射" },
      { path: "output/analysis/board_profile.json", note: "人工核查用板级描述" },
      { path: "output/analysis/raw_schematic_pages.json", note: "原理图解析原始结果" },
      { path: "output/analysis/schematic_pages/", note: "原理图页面图像" },
      { path: "output/reports/board_preflight_report.json", note: "历史硬件检查记录" },
    ],
  });
}

async function confirmGeneratedProjectDeletion() {
  const mode = $("deleteGeneratedProjectDialog")._mode || "reset-template";
  if (mode === "rollback-stm32") {
    await rollbackGeneratedProject();
    return;
  }
  await deleteGeneratedProject();
}

async function deleteGeneratedProject() {
  const name = activeProjectName();
  if (!name) return;
  const projectBase = projectBaseForState();
  const usesCubeMXBase = projectBase.type === "cubemx_project";
  const baseLabel = usesCubeMXBase ? "上传的 CubeMX 工程基座" : "标准 STM32 模板基座";
  $("deleteGeneratedProjectDialog").setAttribute("hidden", "");
  setProjectWorkStatus("重置生成工程中...", `删除旧生成产物，并恢复${baseLabel}`, "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/generated-project`, { confirm: "yes" });
  state.projectState = data.state;
  renderProjectState(data.state);
  clearProjectConsoleStorage(name, ["generate", "repair"]);
  clearGenerateConsole();
  resetRepairDialog({ persist: false });
  const cleared = data.result?.cleared || {};
  const template = data.result?.template || {};
  if (template.status === "ready") {
    setProjectWorkStatus(
      `已恢复${baseLabel}`,
      `删除 ${cleared.removed?.length || 0} 项，${template.template || "-"} 已就绪`,
      "done"
    );
  } else {
    setProjectWorkStatus(
      "旧生成内容已删除，工程基座未恢复",
      template.reason || "请检查目标芯片和本地模板配置",
      "warning"
    );
  }
}

async function rollbackGeneratedProject() {
  const name = activeProjectName();
  if (!name) return;
  $("deleteGeneratedProjectDialog").setAttribute("hidden", "");
  setProjectWorkStatus("回退生成工程中...", "只删除 STM32 工程、生成报告和可重建缓存，保留需求对话", "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/generated-stm32-project`, { confirm: "yes" });
  state.projectState = data.state;
  renderProjectState(data.state);
  clearProjectConsoleStorage(name, ["generate", "repair"]);
  clearGenerateConsole();
  resetRepairDialog({ persist: false });
  const removed = data.result?.removed || [];
  setProjectWorkStatus("已回退生成工程", `删除 ${removed.length} 项，需求对话和解析结果已保留`, "done");
}

async function openOpencodeTerminal() {
  const name = activeProjectName();
  if (!name) return;
  setProjectWorkStatus("正在打开代码智能体...", "准备当前项目终端启动脚本", "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/opencode-terminal`, {});
  state.projectState = data.state || state.projectState;
  if (data.state) renderProjectState(data.state);
  const result = data.result || {};
  const status = result.status || "unknown";
  const manualText = [
    result.message || "",
    "",
    "工程目录：",
    result.project_dir || "-",
    "",
    "启动脚本：",
    result.script || "-",
    "",
    "手动执行命令：",
    result.manual_command || "-",
  ].join("\n");
  if (status === "opened") {
    setProjectWorkStatus("代码智能体终端已打开", result.project_dir || "", "done");
    return;
  }
  setProjectWorkStatus("需要手动打开代码智能体", result.message || "未能自动打开系统终端", "warning");
  openPromptViewer("打开代码智能体", manualText);
}

async function boardPreflight() {
  const name = activeProjectName();
  if (!name) return;
  if (!(await ensureHardwareVerifiedForNextStep("开发板预检"))) return;
  setBoardPreflightButtonsDisabled(true);
  openParseConsole();
  prepareParseConsoleForRun("新一轮开发板预检", `项目：${name}\n开始时间：${new Date().toLocaleString("zh-CN", { hour12: false })}`);
  setParseConsoleStatus("running");
  appendParseLog(`[preflight_start] 项目: ${name}\n`);
  setProjectWorkStatus("开发板预检中...", "只读检查芯片库、烧录工具、调试器和串口", "running");
  try {
    const data = await postJson(`/api/projects/${encodeURIComponent(name)}/board-preflight`, {});
    state.projectState = data.state;
    renderProjectState(data.state);
    refreshBoardLiveStatus();
    const result = data.result || {};
    const status = result.status || "unknown";
    const kind = status === "passed" ? "done" : status === "failed" ? "failed" : "warning";
    appendParseLog(`[preflight_done] ${status} · ${result.summary || ""}\n`);
    if (result.blockers?.length) appendParseLog(`[preflight_blockers] ${result.blockers.join("；")}\n`);
    if (result.warnings?.length) appendParseLog(`[preflight_warnings] ${result.warnings.join("；")}\n`);
    if (result.flash_methods?.length) {
      appendParseLog(
        `[preflight_flash_methods] ${result.flash_methods.map((item) => `${item.method}:${item.status}`).join(", ")}\n`
      );
    }
    setProjectWorkStatus(`开发板预检${boardPreflightStatusLabel(status)}`, result.summary || "", kind);
  } catch (error) {
    const msg = error?.message || String(error);
    appendParseLog(`[preflight_error] ${msg}\n`);
    setParseConsoleStatus("failed");
    setProjectWorkStatus("开发板预检失败", msg, "failed");
  } finally {
    if (parseConsoleState.status === "running") setParseConsoleStatus("done");
    setBoardPreflightButtonsDisabled(false);
    renderProjectProgress(state.projectState);
  }
}

function setBoardPreflightButtonsDisabled(disabled) {
  for (const id of ["boardPreflightBtn", "progressBoardPreflightBtn"]) {
    const button = $(id);
    if (button) button.disabled = disabled;
  }
}

async function saveProjectMetadata() {
  const name = activeProjectName();
  if (!name) return;
  setProjectWorkStatus("保存项目配置中...", "正在更新目标芯片和封装", "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/metadata`, {
    target_chip: $("projectChipInput").value.trim(),
    target_package: $("projectPackageInput").value.trim(),
    target_vendor: "STMicroelectronics",
  });
  state.projectState = data.state;
  renderProjectState(data.state);
  showTemplateInitStatus(data.template, "项目配置已保存");
}

function showTemplateInitStatus(template, fallbackMessage) {
  if (!template) {
    setProjectWorkStatus(fallbackMessage, "", "done");
    return;
  }
  if (template.status === "ready") {
    setProjectWorkStatus(
      `${fallbackMessage}，模板已复制`,
      `${template.template || "-"} · ${template.file_count || 0} 个文件/SDK 项`,
      "done"
    );
  } else if (template.status === "failed") {
    setProjectWorkStatus(`${fallbackMessage}，模板初始化失败`, template.reason || "", "warning");
  } else {
    setProjectWorkStatus(fallbackMessage, template.reason || "未匹配到模板", "warning");
  }
}

async function uploadFiles(event) {
  event.preventDefault();
  const name = activeProjectName();
  const files = state.pendingProjectFiles || [];
  if (!name || !files.length) return;
  setProjectWorkStatus("上传项目文件中...", `${files.length} 个文件`, "running");
  const form = new FormData();
  for (const file of files) form.append("file", file, file.name);
  const res = await fetch(`/api/projects/${encodeURIComponent(name)}/files`, {
    method: "POST",
    body: form,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  clearProjectUploadFiles();
  state.projectState = data.state;
  renderProjectState(data.state);
  setProjectWorkStatus("项目文件已上传", `${data.saved?.length || 0} 个文件`, "done");
}

async function uploadCubeMXProject(event) {
  event.preventDefault();
  const name = activeProjectName();
  const fileInput = $("cubemxFileInput");
  const files = Array.from(fileInput?.files || []);
  if (!name || !files.length) return;
  if (files.length !== 1 || !isSupportedCubeMXArchiveName(files[0]?.name || "")) {
    setProjectWorkStatus(
      "请上传 CubeMX 工程压缩包",
      "把 CubeMX 生成的整个 Makefile/CMake 工程文件夹压缩成 zip、tar、tgz、tar.gz、tar.xz 或 tar.bz2 后再上传。",
      "warning"
    );
    return;
  }
  setProjectWorkStatus("上传 CubeMX 工程基座中...", `${files.length} 个文件`, "running");
  const form = new FormData();
  for (const file of files) {
    form.append("file", file, file.name);
  }
  const res = await fetch(`/api/projects/${encodeURIComponent(name)}/cubemx-project`, {
    method: "POST",
    body: form,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  if (fileInput) fileInput.value = "";
  renderCubeMXUploadSelection();
  state.projectState = data.state;
  renderProjectState(data.state);
  const result = data.result || {};
  const base = result.project_base || {};
  if (result.status === "ready" && base.type === "cubemx_project") {
    setProjectWorkStatus(
      "CubeMX 工程基座已替换并就绪",
      `${base.toolchain || "-"} · 当前 stm32_project 已重置为上传的工程基座`,
      "done"
    );
  } else {
    setProjectWorkStatus(
      "CubeMX 工程未通过验证，未替换当前基座",
      `${(result.blockers || []).join("；") || "请确认 CubeMX 已选择 Makefile 或 CMake 生成工程"}。当前工程和已验证基座已保留，请修正后重新上传压缩包。`,
      "warning"
    );
  }
}

async function restoreProjectBase() {
  const name = activeProjectName();
  if (!name) return;
  const projectBase = projectBaseForState();
  const label = projectBase.type === "cubemx_project" ? "上传的 CubeMX 工程基座" : "内置模板";
  const confirmed = await showConfirm(
    `确定要恢复为${label}吗？\n\n会删除当前 output/stm32_project、生成报告、修复上下文和代码智能体会话，然后重新复制一份干净工程基座。需求对话、requirements.md、上传资料和硬件解析结果会保留。`
  );
  if (!confirmed) return;
  setProjectWorkStatus("恢复工程基座中...", `正在恢复为${label}`, "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/project-base-restore`, { confirm: "yes" });
  state.projectState = data.state;
  renderProjectState(data.state);
  clearProjectConsoleStorage(name, ["generate", "repair"]);
  clearGenerateConsole();
  resetRepairDialog({ persist: false });
  const cleared = data.result?.cleared || {};
  const template = data.result?.template || {};
  if (template.status === "ready") {
    setProjectWorkStatus(
      `已恢复${label}`,
      `删除 ${cleared.removed?.length || 0} 项，${template.template || label} 已就绪`,
      "done"
    );
  } else {
    setProjectWorkStatus(
      "工程基座未恢复",
      template.reason || "请检查 CubeMX 工程基座或目标芯片配置",
      "warning"
    );
  }
}

async function uploadManuals(event) {
  event.preventDefault();
  const input = $("manualFileInput");
  if (!input.files.length) return;
  const form = new FormData();
  for (const file of input.files) form.append("file", file, file.name);
  const res = await fetch("/api/manuals", {
    method: "POST",
    body: form,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  input.value = "";
  renderUploadSelection("manualFileInput", "manualUploadSelection");
  state.manuals = data.manuals || [];
  renderManualLibrary();
  renderProjectManualSelector(state.projectState);
  setProjectWorkStatus("手册已上传", `${data.saved?.length || 0} 个文件`, "done");
}

function renderUploadSelection(inputId, outputId) {
  const input = $(inputId);
  const output = $(outputId);
  if (!input || !output) return;
  const files = Array.from(input.files || []);
  if (!files.length) {
    output.textContent = "未选择文件";
    return;
  }
  const total = files.reduce((sum, file) => sum + Number(file.size || 0), 0);
  const names = files.slice(0, 4).map((file) => file.name).join("，");
  output.textContent = `${files.length} 个文件 · ${formatBytes(total)} · ${names}${files.length > 4 ? " ..." : ""}`;
}

function projectUploadFileKey(file) {
  return `${file.name}::${file.size || 0}::${file.lastModified || 0}`;
}

function addProjectUploadFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const seen = new Set((state.pendingProjectFiles || []).map(projectUploadFileKey));
  for (const file of files) {
    const key = projectUploadFileKey(file);
    if (seen.has(key)) continue;
    state.pendingProjectFiles.push(file);
    seen.add(key);
  }
  const input = $("fileInput");
  if (input) input.value = "";
  renderProjectUploadSelection();
}

function removeProjectUploadFile(index) {
  if (!Number.isInteger(index) || index < 0) return;
  state.pendingProjectFiles.splice(index, 1);
  const input = $("fileInput");
  if (input) input.value = "";
  renderProjectUploadSelection();
}

function clearProjectUploadFiles() {
  state.pendingProjectFiles = [];
  const input = $("fileInput");
  if (input) input.value = "";
  renderProjectUploadSelection();
}

function renderProjectUploadSelection() {
  const output = $("projectUploadSelection");
  if (!output) return;
  const files = state.pendingProjectFiles || [];
  if (!files.length) {
    output.textContent = "未选择文件";
    return;
  }
  const total = files.reduce((sum, file) => sum + Number(file.size || 0), 0);
  output.innerHTML = `
    <div class="pending-upload-summary">${files.length} 个待上传文件 · ${formatBytes(total)}</div>
    <div class="pending-upload-list">
      ${files.map((file, index) => `
        <div class="pending-upload-card" title="${escapeHtml(file.name)}">
          <strong>${escapeHtml(file.name)}</strong>
          <small>${formatBytes(file.size || 0)}</small>
          <button
            class="pending-upload-remove"
            type="button"
            data-remove-project-upload="${index}"
            aria-label="移除 ${escapeHtml(file.name)}"
          >×</button>
        </div>
      `).join("")}
    </div>
  `;
}

function renderCubeMXUploadSelection() {
  const output = $("cubemxUploadSelection");
  if (!output) return;
  const files = Array.from($("cubemxFileInput")?.files || []);
  if (!files.length) {
    output.textContent = "未选择 CubeMX 工程压缩包";
    return;
  }
  const total = files.reduce((sum, file) => sum + Number(file.size || 0), 0);
  const names = files.slice(0, 4).map((file) => file.name).join("，");
  output.textContent = `${files.length} 个压缩包 · ${formatBytes(total)} · ${names}${files.length > 4 ? " ..." : ""}`;
}

function isSupportedCubeMXArchiveName(name) {
  const value = String(name || "").toLowerCase();
  return [
    ".zip",
    ".tar",
    ".tgz",
    ".tar.gz",
    ".tar.bz2",
    ".tbz",
    ".tbz2",
    ".tar.xz",
    ".txz",
  ].some((suffix) => value.endsWith(suffix));
}

function bindUploadDropzone(dropzoneId, inputId, outputId) {
  const dropzone = $(dropzoneId);
  const input = $(inputId);
  if (!dropzone || !input) return;
  input.addEventListener("change", () => {
    if (inputId === "fileInput") {
      addProjectUploadFiles(input.files);
      return;
    }
    renderUploadSelection(inputId, outputId);
  });
  for (const eventName of ["dragenter", "dragover"]) {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.add("dragging");
    });
  }
  for (const eventName of ["dragleave", "drop"]) {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.remove("dragging");
    });
  }
  dropzone.addEventListener("drop", (event) => {
    if (event.dataTransfer?.files?.length) {
      if (inputId === "fileInput") {
        addProjectUploadFiles(event.dataTransfer.files);
        return;
      }
      input.files = event.dataTransfer.files;
      renderUploadSelection(inputId, outputId);
    }
  });
}

function focusProjectUpload() {
  switchPage("workspace");
  $("uploadForm")?.scrollIntoView({ behavior: "smooth", block: "center" });
  setTimeout(() => $("fileInput")?.focus(), 250);
}

function focusCubeMXUpload() {
  switchPage("workspace");
  $("cubemxBasePanel")?.scrollIntoView({ behavior: "smooth", block: "center" });
  setTimeout(() => $("cubemxFileInput")?.focus(), 250);
}

async function requestHardwareVerification() {
  if (!state.projectState) return;
  if (!projectHasHardwareArtifacts(state.projectState)) {
    setProjectWorkStatus("请先解析资料", "需要生成 pin_map.json 和 hardware_knowledge.md 后才能人工核查。", "warning");
    openParseConsole();
    return;
  }
  await showHardwareVerificationDialog("需求对话");
  state.projectState = await getJson(`/api/projects/${encodeURIComponent(activeProjectName())}/state`);
  renderProjectState(state.projectState);
}

function viewManual(manualId) {
  if (!manualId) return;
  window.open(`/api/manuals/${encodeURIComponent(manualId)}/html`, "_blank");
}

async function deleteManual(manualId) {
  if (!manualId) return;
  const filename = state.manuals.find((m) => m.manual_id === manualId)?.filename || manualId;
  const confirmed = await showConfirm(`确定要删除手册 "${filename}" 吗？\n\n此操作不可撤销，解析结果将一并删除。`);
  if (!confirmed) return;
  const res = await fetch(`/api/manuals/${encodeURIComponent(manualId)}`, { method: "DELETE" });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  state.manuals = data.manuals || [];
  renderManualLibrary();
  renderProjectManualSelector(state.projectState);
  setProjectWorkStatus("手册已删除", data.result?.filename || manualId, "done");
}

async function parseManual(manualId, force = false) {
  if (!manualId) return;
  startParseProgress(manualId);
  try {
    await postJson(`/api/manuals/${encodeURIComponent(manualId)}/parse`, { force, use_vision: true });
    await pollProgress(manualId);
    stopParseProgress();
    await reloadManuals();
    const updated = state.manuals.find((m) => m.manual_id === manualId);
    if (updated?.status === "failed") {
      renderManualParseProgress(manualId, { status: "failed", phase: "failed", message: updated.error || "未知错误" });
      alert(`解析失败: ${updated.error || "未知错误"}`);
    } else {
      const report = updated?.parse_report || {};
      renderManualParseProgress(manualId, {
        status: updated?.status || "done",
        phase: "done",
        message: "手册解析完成",
        total_pages: report.total_pages || 0,
        parsed_pages: report.parsed_pages || 0,
        low_quality_pages: report.low_quality_pages || [],
        image_pages: report.image_pages || report.low_quality_pages || [],
        page_ocr_pages: report.page_ocr_pages || [],
        page_ocr_skipped_pages: report.page_ocr_skipped_pages || [],
        warnings: report.warnings || [],
      });
    }
  } catch (err) {
    stopParseProgress();
    await reloadManuals();
    renderManualParseProgress(manualId, { status: "failed", phase: "failed", message: err?.message || String(err) });
    alert(`解析失败: ${err?.message || String(err)}`);
  }
}

let _parseTimer = null;
let _parseStart = 0;
let _progressManualId = null;
let _lastManualParseProgress = null;

async function pollProgress(manualId) {
  try {
    const data = await getJson(`/api/manuals/${encodeURIComponent(manualId)}/progress`);
    const badge = document.querySelector(`[data-parse-progress="${manualId}"]`);
    const total = data.total_pages || 0;
    const parsed = data.parsed_pages || 0;
    const elapsed = Math.floor((Date.now() - _parseStart) / 1000);
    if (badge) {
      if (total > 0) {
        badge.textContent = `解析中 ${parsed}/${total} 页 ${elapsed}s`;
      } else {
        badge.textContent = `解析中 ${elapsed}s`;
      }
    }
    renderManualParseProgress(manualId, data);
    return data;
  } catch (e) {
    renderManualParseProgress(manualId, {
      status: "poll_error",
      phase: "poll_error",
      message: e?.message || String(e),
    });
    return null;
  }
}

function startParseProgress(manualId) {
  const manual = state.manuals.find((m) => m.manual_id === manualId);
  if (manual) manual.status = "parsing";
  renderManualLibrary();
  _parseStart = Date.now();
  _progressManualId = manualId;
  if (_parseTimer) clearInterval(_parseTimer);
  setProjectWorkStatus("手册解析中...", manual?.filename || manualId, "running");
  openManualParseProgress(manualId);
  pollProgress(manualId);
  _parseTimer = setInterval(() => pollProgress(manualId), 1200);
}

function stopParseProgress() {
  if (_parseTimer) {
    clearInterval(_parseTimer);
    _parseTimer = null;
  }
  _progressManualId = null;
}

function openManualParseProgress(manualId) {
  const manual = state.manuals.find((m) => m.manual_id === manualId);
  props("manualParseTitle", "textContent", manual?.filename || manualId || "手册解析");
  $("manualParseProgressDialog")?.removeAttribute("hidden");
  renderManualParseProgress(manualId, {
    status: "parsing",
    phase: "starting",
    message: "准备解析手册",
    total_pages: 0,
    parsed_pages: 0,
  });
}

function closeManualParseProgress() {
  $("manualParseProgressDialog")?.setAttribute("hidden", "");
}

function renderManualParseProgress(manualId, data = {}) {
  _lastManualParseProgress = { manualId, data };
  const dialog = $("manualParseProgressDialog");
  if (!dialog || dialog.hasAttribute("hidden")) return;

  const manual = state.manuals.find((m) => m.manual_id === manualId);
  const total = Number(data.total_pages || 0);
  const parsed = Number(data.parsed_pages || 0);
  const percent = total > 0 ? Math.max(0, Math.min(100, Math.round((parsed / total) * 100))) : 0;
  const status = data.status || manual?.status || "parsing";
  const phase = manualParsePhaseLabel(data.phase || status);
  const message = data.message || phase;
  const imagePages = data.image_pages || data.low_quality_pages || [];
  const ocrDone = data.page_ocr_pages || [];
  const ocrSkipped = data.page_ocr_skipped_pages || [];
  const warnings = data.warnings || [];

  props("manualParseStatus", "textContent", `${manualStatusLabel(status)} · ${phase}`);
  props("manualParsePercent", "textContent", total > 0 ? `${percent}%` : "-");
  props("manualParseCurrent", "textContent", total > 0 ? `${parsed}/${total} 页` : "等待页数");
  props("manualParseMessage", "textContent", message);
  const bar = $("manualParseProgressBar");
  if (bar) {
    bar.style.width = `${percent}%`;
    bar.className = `manual-parse-progress-bar status-${String(status).replace(/[^a-z0-9_-]/gi, "")}`;
  }
  const detail = $("manualParseDetail");
  if (detail) {
    detail.innerHTML = `
      <div><strong>当前阶段</strong><span>${escapeHtml(phase)}</span></div>
      <div><strong>当前页</strong><span>${escapeHtml(data.current_page || "-")}</span></div>
      <div><strong>含图片页</strong><span>${escapeHtml(formatPageList(imagePages))}</span></div>
      <div><strong>OCR 已缓存</strong><span>${escapeHtml(formatPageList(ocrDone))}</span></div>
      <div><strong>OCR 未完成</strong><span>${escapeHtml(formatPageList(ocrSkipped))}</span></div>
      <div><strong>更新时间</strong><span>${escapeHtml(data.updated_at || "-")}</span></div>
    `;
  }
  const log = $("manualParseLog");
  if (log) {
    const lines = [
      `状态: ${manualStatusLabel(status)} / ${phase}`,
      `进度: ${total > 0 ? `${parsed}/${total} 页 (${percent}%)` : "等待解析器上报页数"}`,
      `消息: ${message}`,
      `含图片页: ${formatPageList(imagePages)}`,
      `OCR 已缓存: ${formatPageList(ocrDone)}`,
      `OCR 未完成: ${formatPageList(ocrSkipped)}`,
    ];
    if (warnings.length) {
      lines.push("", "警告:");
      for (const warning of warnings.slice(-8)) lines.push(`- ${warning}`);
    }
    log.textContent = lines.join("\n");
  }
}

function manualParsePhaseLabel(phase) {
  const labels = {
    starting: "准备解析",
    page: "读取页面",
    low_quality_page: "发现含图片页",
    page_ocr: "页面 OCR",
    page_ocr_done: "OCR 已缓存",
    page_ocr_skipped: "OCR 未完成",
    done: "完成",
    failed: "失败",
    idle: "空闲",
    poll_error: "进度读取失败",
  };
  return labels[phase] || phase || "-";
}

function formatPageList(pages) {
  const values = Array.isArray(pages) ? pages.filter((item) => item !== undefined && item !== null) : [];
  if (!values.length) return "-";
  if (values.length > 20) {
    return `${values.slice(0, 20).join(", ")} ... 共 ${values.length} 页`;
  }
  return values.join(", ");
}

async function reparseManual(manualId) {
  if (!manualId) return;
  const manual = state.manuals.find((m) => m.manual_id === manualId);
  const filename = manual?.filename || manualId;
  const confirmed = await showConfirm(`确定要重新解析 "${filename}" 吗？\n\n原有解析结果将被清除，全部重新开始。`);
  if (!confirmed) return;
  await parseManual(manualId, true);
}

async function reloadManuals() {
  const data = await getJson("/api/manuals");
  state.manuals = data.manuals || [];
  renderManualLibrary();
  renderProjectManualSelector(state.projectState);
}

async function saveProjectManuals() {
  const name = activeProjectName();
  if (!name) return;
  const selector = $("projectManualSelector");
  const manualIds = Array.from(selector ? selector.querySelectorAll("input[type=checkbox]:checked") : [])
    .map((input) => input.value);
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/manuals`, { manual_ids: manualIds });
  state.projectState = data.state;
  renderProjectState(data.state);
  setProjectWorkStatus("项目引用手册已保存", `${manualIds.length} 本手册`, "done");
}

async function sendChat() {
  const name = activeProjectName();
  const message = $("chatInput").value.trim();
  if (!name || !message) return;
  if (!(await ensureHardwareVerifiedForNextStep("需求对话"))) return;
  $("sendChatBtn").disabled = true;
  setProjectWorkStatus("需求对话中...", "DeepSeek 正在整理需求，不在此阶段写入工程文件", "running");
  $("chatInput").value = "";
  appendChatMessage("user", message);
  const assistant = appendChatMessage("assistant", "", { streaming: true });
  startChatAutoScroll();
  renderChatDialogStatus();
  try {
    await postEventStream(`/api/projects/${encodeURIComponent(name)}/chat-stream`, { message }, (event) => {
      const data = event.data;
      if (event.type === "delta") {
        if (data.stream_event === "retry") {
          assistant.appendContent(
            `\n\n> [stream_retry] 第 ${data.attempt}/${data.max_attempts} 次请求：${data.reason || "流式响应未完整结束"}\n`
          );
          scheduleChatAutoScroll();
          return;
        }
        if (data.reasoning_content && assistant.reasoningNode) {
          assistant.appendReasoning(data.reasoning_content);
        }
        if (data.content) {
          assistant.appendContent(data.content);
        }
        scheduleChatAutoScroll();
      } else if (event.type === "done") {
        assistant.finish();
        state.projectState = data.state;
        renderProjectState(data.state);
        setProjectWorkStatus("需求已更新", "需求文档和项目上下文已准备，可打开代码智能体继续开发。", "done");
        $("cacheStats").textContent =
          `cache: ${data.cache?.prompt_cache_hit_tokens ?? 0} / ${data.cache?.prompt_cache_miss_tokens ?? 0}`;
      } else if (event.type === "error") {
        throw new Error(data.error || "chat stream failed");
      }
    });
  } catch (error) {
    const messageText = error?.message || String(error);
    assistant.addClass?.("error");
    assistant.item?.classList.add("error");
    assistant.setContent(messageText);
    if (assistant.reasoningNode && !assistant.reasoningRaw) {
      assistant.setReasoning("请求未完成");
    }
    setProjectWorkStatus("需求对话失败", messageText, "failed");
  } finally {
    assistant.finish?.();
    stopChatAutoScroll();
    renderChatDialogStatus();
    $("sendChatBtn").disabled = false;
  }
}

async function parseProject() {
  const name = activeProjectName();
  if (!name) return;
  $("parseProjectBtn").disabled = true;
  setProjectWorkStatus("资料解析已启动", "详情见资料解析窗口", "running");
  openParseConsole();
  prepareParseConsoleForRun("新一轮资料解析", `项目：${name}\n开始时间：${new Date().toLocaleString("zh-CN", { hour12: false })}`);
  setParseConsoleStatus("running");
  appendParseLog(`[start] 项目: ${name}\n`);

  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(name)}/parse-stream`,
      {},
      (event) => {
        const data = event.data;
        if (event.type === "parse_start") {
          closeParseTimelineGroup("reasoning");
          closeParseTimelineGroup("content");
          const pages = data.pages || 1;
          const chip = data.chip || "";
          setProjectWorkStatus("Kimi 正在解析原理图", `${chip || "-"} · ${pages} 页`, "running");
          appendParseLog(`[parse_start] 目标芯片: ${chip || "-"} · 原理图页数: ${pages}\n`);
          appendParsePrompt(`项目: ${name}\n目标芯片: ${chip || "-"}\n原理图页数: ${pages}\n\n`);
        } else if (event.type === "page_start") {
          setProjectWorkStatus("Kimi 正在解析原理图", `第 ${data.page}/${data.total} 页`, "running");
          appendParseLog(`[page_start] 第 ${data.page}/${data.total} 页: ${data.file || ""}\n`);
        } else if (event.type === "request") {
          appendParseTimeline(
            "status",
            "Kimi 请求",
            `第 ${data.page}/${data.total} 页 · 模型：${data.model || "-"} · stream=${Boolean(data.stream)}`,
            { preview: data.command || data.model || "" }
          );
          appendParsePrompt(
            `--- 第 ${data.page}/${data.total} 页请求 ---\n` +
            `命令: ${data.command}\n` +
            `模型: ${data.model}\n` +
            `thinking: ${JSON.stringify(data.thinking || {})}\n` +
            `stream: ${Boolean(data.stream)}\n` +
            `max_completion_tokens: ${data.max_completion_tokens ?? "-"}\n` +
            `response_format: ${JSON.stringify(data.response_format || {})}\n` +
            `image_input_mode: ${data.image_input_mode || "-"}\n` +
            `image_ref: ${JSON.stringify(data.image_ref || {})}\n` +
            `messages:\n${JSON.stringify(data.messages || [], null, 2)}\n\n`
          );
        } else if (event.type === "document_index") {
          const routing = data.routing || {};
          const documents = data.documents || [];
          const summary = [
            `文档数: ${routing.document_count ?? documents.length ?? 0}`,
            `文本块: ${routing.text_chunk_count ?? 0}`,
            `Kimi视觉页: ${routing.kimi_visual_page_count ?? 0}`,
            data.module_knowledge_path ? `模块知识: ${data.module_knowledge_path}` : "",
          ].filter(Boolean).join(" · ");
          setProjectWorkStatus("资料索引已生成", summary, "running");
          appendParseLog(`[document_index] ${summary}\n`);
          for (const doc of documents) {
            appendParseLog(
              `  - ${doc.path || "-"} · ${doc.route || "-"} · ` +
              `text_chunks=${doc.text_chunks ?? 0} · vision_pages=${doc.vision_pages ?? 0}` +
              (doc.parsed_outputs?.markdown ? ` · ${doc.parsed_outputs.markdown}` : "") +
              "\n"
            );
          }
          appendParseTimeline("status", "资料索引", summary, {
            preview: documents.map((doc) => `${doc.path || "-"} · ${doc.route || "-"}`).join("\n"),
          });
        } else if (event.type === "reasoning") {
          const reasoning = data.reasoning_delta || "";
          const content = data.content_delta || "";
          if (reasoning) appendParseReasoning(reasoning);
          if (content) appendParseContent(content);
        } else if (event.type === "stream_retry") {
          appendParseLog(
            `[stream_retry] 第 ${data.page} 页 · 第 ${data.attempt}/${data.max_attempts} 次请求 · ` +
            `${data.reason || "流式响应未完整结束"} · 已保留输出 ${data.prefix_content_chars || 0} chars` +
            (data.prefix_reasoning_chars ? ` · reasoning ${data.prefix_reasoning_chars} chars` : "") +
            "\n"
          );
        } else if (event.type === "page_done") {
          closeParseTimelineGroup("reasoning");
          closeParseTimelineGroup("content");
          const status = data.status || (data.error ? "failed" : "ok");
          appendParseLog(
            `[page_done] 第 ${data.page} 页 · ${status} · 芯片: ${data.chip || "?"} · ` +
            `pins: ${data.pins} · 外设: ${data.peripherals}` +
            (data.parse_error ? ` · JSON解析失败: ${data.parse_error}` : "") +
            (data.error ? ` · 错误: ${data.error}` : "") +
            "\n"
          );
        } else if (event.type === "parse_done" || event.type === "done") {
          closeParseTimelineGroup("reasoning");
          closeParseTimelineGroup("content");
          state.projectState = data.state || data.result?.state;
          if (state.projectState) renderProjectState(state.projectState);
          appendParseLog("[done] 解析完成\n");
          setParseConsoleStatus("done");
          setProjectWorkStatus("资料解析完成", "已更新硬件知识、引脚映射和模块资料索引；进入下一步前需要人工核查", "done");
        } else if (event.type === "reuse") {
          appendParseLog(`[reuse] ${data.message || "复用已有解析缓存"}\n`);
          appendParseTimeline("status", "复用缓存", data.message || "复用已有解析缓存", {
            preview: [
              data.hardware_knowledge_path,
              data.pin_map_path,
              data.raw_pages_path,
            ].filter(Boolean).join("\n"),
          });
          setProjectWorkStatus("复用原理图解析缓存", data.message || "已跳过 Kimi 视觉解析", "running");
        } else if (event.type === "error") {
          throw new Error(data.error || "parse stream failed");
        } else if (event.type === "heartbeat") {
          appendParseLog("[heartbeat]\n");
        }
      }
    );
  } catch (error) {
    const msg = error?.message || String(error);
    appendParseLog(`[error] ${msg}\n`);
    setParseConsoleStatus("failed");
    setProjectWorkStatus("Kimi 解析失败", msg, "failed");
  } finally {
    $("parseProjectBtn").disabled = false;
  }
}

async function generateProject() {
  const name = activeProjectName();
  if (!name) return;
  if (!(await ensureHardwareVerifiedForNextStep("工程生成"))) return;
  $("generateProjectBtn").disabled = true;
  setBoardPreflightButtonsDisabled(true);
  setProjectWorkStatus("生成 STM32 工程中...", "详情见工程生成窗口", "running");
  openGenerateConsole();
  prepareGenerateConsoleForRun("新一轮工程生成", `项目：${name}\n开始时间：${new Date().toLocaleString("zh-CN", { hour12: false })}`);
  setGenerateConsoleStatus("running");
  appendGenerateLog(`[start] 项目: ${name}\n`);
  appendGenerateStatus("启动", `已发送工程生成请求：${name}\n正在建立事件流...`);
  generateStreamActive = true;
  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(name)}/generate-stream`,
      {},
      (event) => {
        const data = event.data;
        if (event.type === "generate_stream_start") {
          setProjectWorkStatus("工程生成事件流已连接", data.project || name, "running");
          appendGenerateLog(`[generate_stream_start] 项目: ${data.project || name}\n`);
          appendGenerateStatus("事件流已连接", `后端已收到生成请求：${data.project || name}\n等待生成流程输出...`);
        } else if (event.type === "generate_prepare") {
          setProjectWorkStatus("准备工程生成上下文", data.step || "", "running");
          appendGenerateLog(`[generate_prepare] ${data.step || ""}\n`);
          appendGenerateStatus("准备上下文", `项目：${data.project || name}\n步骤：${data.step || "-"}`);
        } else if (event.type === "preflight_start") {
          setProjectWorkStatus("生成前开发板预检中...", `${data.chip || "-"} · 只读检查`, "running");
          appendGenerateLog(`[preflight_start] 项目: ${data.project || name} · 芯片: ${data.chip || "-"}\n`);
          appendGenerateStatus("开发板预检开始", `目标芯片：${data.chip || "-"}\n正在检查烧录工具、调试器和串口状态。`);
          appendGeneratePrompt(
            `--- 生成前开发板预检 ---\n` +
            `目的: 确认具体芯片、烧录工具、调试器连接和调试串口状态；不擦写、不烧录。\n` +
            `硬阻止: 芯片无效、不是具体订货号、SDK 缺失、实测芯片家族明显不匹配。\n\n`
          );
        } else if (event.type === "preflight_tools") {
          appendGenerateLog(`[preflight_tools] 可用工具: ${(data.available || []).join(", ") || "-"}\n`);
          appendGenerateStatus("预检工具", `可用工具：${(data.available || []).join("，") || "未检测到"}`);
        } else if (event.type === "preflight_done") {
          refreshBoardLiveStatus();
          const status = data.status || "unknown";
          const kind = status === "passed" ? "done" : status === "failed" ? "failed" : "warning";
          setProjectWorkStatus(`开发板预检${boardPreflightStatusLabel(status)}`, data.summary || "", kind);
          appendGenerateLog(`[preflight_done] ${status} · ${data.summary || ""}\n`);
          appendGenerateStatus(
            `开发板预检${boardPreflightStatusLabel(status)}`,
            [
              data.summary || "",
              data.blockers?.length ? `阻止项：${data.blockers.join("；")}` : "",
              data.warnings?.length ? `警告：${data.warnings.join("；")}` : "",
            ].filter(Boolean).join("\n")
          );
          if (data.blockers?.length) appendGenerateLog(`[preflight_blockers] ${data.blockers.join("；")}\n`);
          if (data.warnings?.length) appendGenerateLog(`[preflight_warnings] ${data.warnings.join("；")}\n`);
          if (data.flash_methods?.length) {
            appendGenerateLog(
              `[preflight_flash_methods] ${data.flash_methods.map((item) => `${item.method}:${item.status}`).join(", ")}\n`
            );
          }
        } else if (event.type === "preflight_blocked") {
          appendGenerateLog(`[preflight_blocked] ${data.summary || ""}\n`);
          appendGenerateStatus("预检阻止生成", `${data.summary || ""}\n${(data.blockers || []).join("\n")}`);
        } else if (event.type === "template_applied") {
          appendGenerateLog(`[template_applied] ${data.template || ""} · ${data.count || 0} 个文件\n`);
          appendGenerateStatus("模板已应用", `模板：${data.template || "-"}\n文件数：${data.count || 0}`);
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
        } else if (event.type === "project_base_applied") {
          appendGenerateLog(`[project_base_applied] ${data.template || ""} · ${data.toolchain || "-"} · ${data.count || 0} 个文件\n`);
          appendGenerateStatus(
            "CubeMX 工程基座已应用",
            `基座：${data.template || "-"}\n工具链：${data.toolchain || "-"}\n文件数：${data.count || 0}`
          );
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
        } else if (event.type === "generate_start") {
          setProjectWorkStatus("生成 STM32 工程中...", `${data.chip || "-"} · 准备流水线`, "running");
          appendGenerateLog(`[generate_start] 项目: ${data.project || name} · 芯片: ${data.chip || "-"}\n`);
          appendGenerateStatus("生成流水线开始", `项目：${data.project || name}\n目标芯片：${data.chip || "-"}`);
        } else if (event.type === "generate_config") {
          appendGeneratePrompt(`项目配置: ${data.config_path || "-"}\n\n`);
          appendGenerateStatus("项目配置已写入", data.config_path || "-");
        } else if (event.type === "generate_backend") {
          const backend = codeAgentLabel(data.backend);
          setProjectWorkStatus(`使用 ${backend} 生成代码`, data.model || data.agent || "", "running");
          appendGenerateLog(`[generate_backend] ${data.backend || "-"} · ${data.model || "-"} · ${data.command || "-"}\n`);
          appendGenerateStatus(
            "代码生成后端",
            [
              `后端：${backend}`,
              `模型：${data.model || "-"}`,
              `Agent：${data.agent || "-"}`,
              `命令：${data.command || "-"}`,
              `超时：${data.timeout_seconds || "-"}s`,
              `无输出停止：${data.idle_timeout_seconds || "-"}s`,
            ].join("\n")
          );
        } else if (event.type === "stage") {
          setProjectWorkStatus(`生成阶段 ${data.index}/${data.total}: ${data.name}`, "", "running");
          appendGenerateLog(`[stage] ${data.index}/${data.total} ${data.name}\n`);
          appendGenerateStatus("生成阶段", `${data.index}/${data.total} · ${data.name || "-"}`);
        } else if (event.type === "reuse") {
          appendGenerateLog(`[reuse] ${data.message || data.kind || ""}\n`);
        } else if (event.type === "sdk_index_start") {
          appendGenerateLog(`[sdk_index_start] ${data.sdk_path || ""}\n`);
        } else if (event.type === "validation_done") {
          appendGenerateLog(`[validation_done] ${data.report || ""}\n`);
        } else if (event.type === "page_start") {
          appendGenerateLog(`[kimi_page_start] 第 ${data.page}/${data.total} 页: ${data.file || ""}\n`);
        } else if (event.type === "request") {
          closeGenerateTimelineGroup("llm");
          appendGeneratePrompt(
            `--- Kimi 第 ${data.page}/${data.total} 页请求 ---\n` +
            `命令: ${data.command}\n` +
            `模型: ${data.model}\n` +
            `thinking: ${JSON.stringify(data.thinking || {})}\n` +
            `stream: ${Boolean(data.stream)}\n` +
            `max_completion_tokens: ${data.max_completion_tokens ?? "-"}\n\n`
          );
        } else if (event.type === "reasoning") {
          if (data.reasoning_delta) appendGenerateReasoning(data.reasoning_delta);
          if (data.content_delta) appendGenerateContent(data.content_delta);
        } else if (event.type === "page_done") {
          closeGenerateTimelineGroup("llm");
          appendGenerateLog(
            `[kimi_page_done] 第 ${data.page} 页 · ${data.status || (data.error ? "failed" : "ok")} · ` +
            `pins: ${data.pins || 0} · 外设: ${data.peripherals || 0}` +
            (data.parse_error ? ` · JSON解析失败: ${data.parse_error}` : "") +
            (data.error ? ` · 错误: ${data.error}` : "") +
            "\n"
          );
        } else if (event.type === "edit_round_start") {
          setProjectWorkStatus(`${data.stage || "工程生成"} round ${data.round}`, `最多修复 ${data.max_round} 轮`, "running");
          appendGenerateLog(`[edit_round_start] round ${data.round}/${data.max_round} · ${data.stage || ""}\n`);
        } else if (event.type === "llm_batch_start") {
          const backend = codeAgentLabel(data.backend || "deepseek");
          setProjectWorkStatus(`${backend} 按模块里程碑生成工程`, `${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""}`, "running");
          appendGenerateLog(
            `[module_start] round ${data.round} · ${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""}\n`
          );
          appendGenerateStatus(
            "模块生成开始",
            `后端：${backend}\nround ${data.round || "-"} · ${data.batch_index || "-"}/${data.batch_total || "-"}\n模块：${data.batch_title || data.batch || "-"}`
          );
          if (data.file_targets?.length) appendGenerateLog(`目标文件:\n${data.file_targets.join("\n")}\n`);
          if (data.required_logs?.length) appendGenerateLog(`串口验收日志:\n${data.required_logs.join("\n")}\n`);
        } else if (event.type === "opencode_context_ready") {
          setProjectWorkStatus("代码智能体上下文已准备", `${data.phase || ""}${data.batch ? ` · ${data.batch}` : ""}`, "running");
          appendGenerateLog(
            `[代码智能体上下文] round ${data.round} · ${data.phase || ""} · ${data.batch || ""} · ${data.task || ""}\n`
          );
          appendGenerateStatus(
            "代码智能体上下文已准备",
            [
              `任务文件：${data.task || "-"}`,
              `缓存策略：${data.cache_strategy || "-"}`,
              data.context_files?.length ? `上下文文件：\n${data.context_files.join("\n")}` : "",
            ].filter(Boolean).join("\n")
          );
        } else if (event.type === "llm_request") {
          closeGenerateTimelineGroup("llm");
          const backend = codeAgentLabel(data.backend || "deepseek");
          const phase = data.phase ? ` · ${data.phase}` : "";
          const batch = data.batch_index ? ` · batch ${data.batch_index}/${data.batch_total} ${data.title || data.batch || ""}` : "";
          setProjectWorkStatus(`${backend} 正在生成工程文件`, `round ${data.round}${phase}${batch}`, "running");
          appendGenerateStatus(
            `${backend} 已启动`,
            [
              `round ${data.round || "-"}${phase}${batch}`,
              `模型：${data.model || "-"}`,
              data.agent ? `Agent：${data.agent}` : "",
              data.cache_strategy ? `缓存策略：${data.cache_strategy}` : "",
              `命令：${data.command || "-"}`,
            ].filter(Boolean).join("\n")
          );
          appendGeneratePrompt(
            `--- round ${data.round}${phase}${batch} ${backend} 请求 ---\n` +
            `命令: ${data.command}\n` +
            `模型: ${data.model}\n` +
            `thinking: ${JSON.stringify(data.thinking || {})}\n` +
            `reasoning_effort: ${data.reasoning_effort || "-"}\n` +
            `stream: ${Boolean(data.stream)}\n` +
            `max_tokens: ${data.max_tokens ?? "-"}\n` +
            `input_files:\n${JSON.stringify(data.input_files || [], null, 2)}\n` +
            `tools:\n${JSON.stringify(data.tools || [], null, 2)}\n` +
            `messages:\n${JSON.stringify(data.messages || [], null, 2)}\n\n`
          );
        } else if (event.type === "llm_delta") {
          if (data.reasoning_delta) appendGenerateReasoning(data.reasoning_delta);
          if (data.content_delta) appendGenerateContent(data.content_delta);
        } else if (event.type === "opencode_event") {
          appendGenerateLog(
            `[代码智能体${data.kind || "事件"}] ${data.raw_type || ""} · ${data.summary || data.label || ""}\n`
          );
          appendGenerateOpenCodeEvent(data);
          if (data.kind === "tool" && data.status !== "cancelled") {
            setProjectWorkStatus(`调用工具: ${data.tool || "-"}`, data.summary || data.status || "", "running");
          } else if (data.kind === "assistant") {
            setProjectWorkStatus("正在输出结果", data.summary || "", "running");
          } else if (data.kind === "reasoning") {
            setProjectWorkStatus("正在分析", data.summary || "", "running");
          }
        } else if (event.type === "opencode_file_touched") {
          appendGenerateLog(`[代码智能体文件写入] ${data.count || 0} 个文件\n`);
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
          setProjectWorkStatus("已写入文件", `${data.count || 0} 个文件`, "running");
          appendGenerateOpenCodeEvent({
            ...data,
            kind: "file",
            raw_type: "file_touched",
            label: "文件写入",
            summary: summarizeFileChange(data.files, `${data.count || 0} 个文件刚刚发生变化`),
            detail: (data.files || []).join("\n"),
          });
        } else if (event.type === "opencode_files_changed") {
          appendGenerateLog(`[代码智能体文件变更] ${data.count || 0} 个文件\n`);
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
          appendGenerateOpenCodeEvent({
            ...data,
            kind: "file",
            raw_type: "files_changed",
            label: "文件变更",
            summary: summarizeFileChange(data.files, `${data.count || 0} 个文件被修改`),
            detail: (data.files || []).join("\n") || "本轮没有检测到项目文件变更",
          });
        } else if (event.type === "llm_done") {
          closeGenerateTimelineGroup("llm");
          const backend = codeAgentLabel(data.backend || "deepseek");
          const usage = data.usage || {};
          const usageLine = Object.keys(usage).length
            ? ` · tokens prompt=${formatTokenCount(usage.prompt_tokens)} hit=${formatTokenCount(usage.prompt_cache_hit_tokens)} miss=${formatTokenCount(usage.prompt_cache_miss_tokens)} hit_ratio=${formatCacheRatio(usage.prompt_cache_hit_ratio)} completion=${formatTokenCount(usage.completion_tokens)} reasoning=${formatTokenCount(usage.reasoning_tokens)}`
            : "";
          appendGenerateLog(
            `[llm_done] round ${data.round}` +
            (data.phase ? ` · ${data.phase}` : "") +
            (data.batch_index ? ` · batch ${data.batch_index}/${data.batch_total} ${data.title || data.batch || ""}` : "") +
            ` · content ${data.content_chars || 0} chars · ` +
            `reasoning ${data.reasoning_chars || 0} chars · finish_reason=${data.finish_reason || "-"}${usageLine}\n`
          );
          appendGenerateStatus(
            `${backend} 本轮完成`,
            `round ${data.round || "-"}${data.phase ? ` · ${data.phase}` : ""}` +
            `${data.batch_index ? ` · ${data.batch_index}/${data.batch_total} ${data.title || data.batch || ""}` : ""}\n` +
            `输出：${data.content_chars || 0} chars · 思考：${data.reasoning_chars || 0} chars${usageLine}`
          );
          if (usageLine) appendGenerateTerminal(`[LLM] round ${data.round}${data.phase ? ` ${data.phase}` : ""}${usageLine}\n`);
        } else if (event.type === "llm_batch_done") {
          appendGenerateLog(
            `[module_done] round ${data.round} · ${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""} · 写入方式: ${formatWriteModes(data.write_modes)}\n`
          );
          appendGenerateStatus(
            "模块生成完成",
            `round ${data.round || "-"} · ${data.batch_index || "-"}/${data.batch_total || "-"}\n` +
            `模块：${data.batch_title || data.batch || "-"}\n写入方式：${formatWriteModes(data.write_modes)}`
          );
          if (data.files_written?.length) appendGenerateLog(`${data.files_written.join("\n")}\n`);
        } else if (event.type === "llm_batch_repair_start") {
          setProjectWorkStatus("模块未通过，正在原模块内修复", `${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""} · ${data.attempt}/${data.max_attempts}`, "warning");
          appendGenerateLog(
            `[module_repair_start] round ${data.round} · ${data.batch_index}/${data.batch_total} · ` +
            `${data.batch_title || data.batch || ""} · attempt ${data.attempt}/${data.max_attempts} · ${data.repair_context || ""}\n`
          );
          appendGenerateStatus(
            "模块修复开始",
            `模块：${data.batch_title || data.batch || "-"}\n` +
            `尝试：${data.attempt || "-"}/${data.max_attempts || "-"}\n${data.repair_context || ""}`
          );
        } else if (event.type === "module_milestone_repair_needed") {
          setProjectWorkStatus("模块验收失败，准备继续修复", `${data.batch_title || data.batch || ""} · ${data.failed_step || ""}`, "warning");
          appendGenerateLog(
            `[module_repair_needed] round ${data.round} · ${data.batch_index || "-"} · ${data.batch_title || data.batch || ""} · ` +
            `failed_step=${data.failed_step || "-"} · attempt ${data.attempt}/${data.max_attempts} · ${data.repair_context || ""}\n`
          );
          if (data.reports?.length) appendGenerateLog(`${data.reports.join("\n")}\n`);
        } else if (event.type === "module_repair_file_block_rejected") {
          appendGenerateLog(`[module_repair_file_block_rejected] ${data.reason || ""}\n`);
          if (data.files?.length) appendGenerateLog(`${JSON.stringify(data.files, null, 2)}\n`);
        } else if (event.type === "experience_recorded") {
          appendGenerateLog(`[experience_recorded] ${data.stage || ""} · ${data.outcome || ""} · ${data.path || ""}\n`);
        } else if (event.type === "experience_record_failed") {
          appendGenerateLog(`[experience_record_failed] ${data.stage || ""} · ${data.error || ""}\n`);
        } else if (event.type === "local_tool_start") {
          const argsText = data.args ? JSON.stringify(data.args) : "{}";
          appendGenerateLog(`[tool_start] ${data.tool || ""} · round ${data.round}${data.batch ? ` · ${data.batch}` : ""} · ${argsText}\n`);
          appendGenerateTerminal(`\n# local tool: ${data.tool || ""} ${argsText}\n`);
        } else if (event.type === "local_tool_done") {
          appendGenerateLog(
            `[tool_done] ${data.tool || ""} · ${data.elapsed_seconds || 0}s · 写入方式: ${formatWriteModes(data.write_modes)}\n`
          );
          if (data.written?.length) appendGenerateLog(`写入:\n${data.written.join("\n")}\n`);
          const result = data.result || {};
          if (data.tool === "build_project") {
            const excerpt = result.excerpt || {};
            appendGenerateTerminal(`--- tool build ${result.status || ""} ---\n${excerpt.stderr || excerpt.stdout || "无终端输出"}\n`);
          } else if (data.tool === "serial_capture") {
            const excerpt = result.excerpt || {};
            appendGenerateTerminal(`--- tool serial ${result.status || ""} ${result.port || "-"} ---\n${excerpt.stdout || excerpt.stderr || "无串口输出"}\n`);
          } else if (data.tool === "apply_patch") {
            const patchLines = [];
            if (result.error) patchLines.push(`error: ${result.error}`);
            if (result.paths?.length) patchLines.push(`paths:\n${result.paths.join("\n")}`);
            if (result.effective_paths?.length) patchLines.push(`effective:\n${result.effective_paths.join("\n")}`);
            if (result.stderr) patchLines.push(`stderr:\n${result.stderr}`);
            if (result.stdout) patchLines.push(`stdout:\n${result.stdout}`);
            appendGenerateTerminal(`--- tool apply_patch ${result.status || ""} ---\n${patchLines.join("\n") || "无输出"}\n`);
          }
        } else if (event.type === "file_block_retry") {
          appendGenerateLog(`[file_block_retry] ${data.reason || ""}\n`);
          if (data.files?.length) appendGenerateLog(`${JSON.stringify(data.files, null, 2)}\n`);
        } else if (event.type === "repair_file_block_rejected") {
          appendGenerateLog(`[repair_file_block_rejected] ${data.reason || ""}\n`);
          if (data.files?.length) appendGenerateLog(`${JSON.stringify(data.files, null, 2)}\n`);
        } else if (event.type === "stream_retry") {
          appendGenerateLog(
            `[stream_retry] round ${data.round}` +
            (data.phase ? ` · ${data.phase}` : "") +
            (data.batch_index ? ` · batch ${data.batch_index}/${data.batch_total}` : "") +
            ` · 第 ${data.attempt}/${data.max_attempts} 次请求 · ` +
            `${data.reason || "流式响应未完整结束"} · 已保留输出 ${data.prefix_content_chars || 0} chars` +
            (data.prefix_reasoning_chars ? ` · reasoning ${data.prefix_reasoning_chars} chars` : "") +
            "\n"
          );
        } else if (event.type === "files_written") {
          appendGenerateLog(`[files_written] round ${data.round} · ${data.count || 0} 个文件 · 写入方式: ${formatWriteModes(data.write_modes)}\n`);
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
          appendGenerateOpenCodeEvent({
            ...data,
            kind: "file",
            raw_type: "files_written",
            label: "文件写入汇总",
            summary: summarizeFileChange(data.files, `${data.count || 0} 个文件写入或更新`),
            detail: (data.files || []).join("\n"),
            records: data.model_writes || [],
          });
        } else if (event.type === "module_postprocess_done") {
          appendGenerateLog(`[module_postprocess_done] ${data.batch || ""} · ${(data.files || []).length} 个文件\n`);
        } else if (event.type === "module_build_done" || event.type === "module_flash_done") {
          appendGenerateLog(`[${event.type}] ${data.batch || ""} · ${data.status || ""} · ${data.report || ""}\n`);
          const stdout = data.excerpt?.stdout || "";
          const stderr = data.excerpt?.stderr || "";
          if (stdout || stderr) appendGenerateTerminal(`--- ${event.type} ${data.batch || ""} ${data.status || ""} ---\n${stderr || stdout}\n`);
        } else if (event.type === "build_start") {
          setProjectWorkStatus("正在编译生成工程", `round ${data.round}: ${data.command || ""}`, "running");
          appendGenerateLog(`[build_start] round ${data.round} · ${data.command || ""}\n`);
          appendGenerateTerminal(`\n$ ${data.command || "make all"}\n# cwd: ${data.cwd || "-"}\n`);
        } else if (event.type === "build_done") {
          const ok = data.status === "passed";
          setProjectWorkStatus(ok ? "构建通过" : "构建失败，准备自动修复", `round ${data.round} · errors ${data.errors || 0}`, ok ? "done" : "warning");
          appendGenerateLog(
            `[build_done] round ${data.round} · ${data.status} · returncode ${data.returncode} · ` +
            `warnings ${data.warnings} · errors ${data.errors}\n`
          );
          const stderr = data.excerpt?.stderr || "";
          const stdout = data.excerpt?.stdout || "";
          if (stderr || stdout) {
            const command = data.excerpt?.command ? `$ ${data.excerpt.command}\n` : "";
            appendGenerateTerminal(`--- build round ${data.round} ${data.status} ---\n${command}${stderr || stdout}\n`);
            appendGenerateContent(`\n--- build round ${data.round} ${data.status} ---\n${stderr || stdout}\n`);
          }
        } else if (event.type === "static_quality_done") {
          const ok = data.status === "passed";
          setProjectWorkStatus(ok ? "静态质量门通过" : "静态质量门失败，准备自动修复", `${data.findings || 0} 个问题`, ok ? "done" : "warning");
          appendGenerateLog(`[static_quality_done] round ${data.round ?? "-"} · ${data.status || ""} · findings ${data.findings || 0} · ${data.report || ""}\n`);
          const excerpt = data.excerpt?.text || data.excerpt?.stdout || "";
          if (excerpt) appendGenerateTerminal(`--- static quality ${data.status || ""} ---\n${excerpt}\n`);
        } else if (event.type === "repair_context") {
          appendGenerateLog(`[repair_context] round ${data.round} · ${data.path || ""}\n`);
        } else if (event.type === "serial_debug_start") {
          appendGenerateLog(`[serial_debug_start] ${data.port || "auto"} · ${data.baud || "-"} baud · ${data.capture_seconds || "-"}s\n`);
          appendGenerateTerminal(`\n# serial debug: ${data.port || "auto"} @ ${data.baud || "-"} baud, ${data.capture_seconds || "-"}s\n`);
        } else if (event.type === "serial_debug_done") {
          const stdout = data.excerpt?.stdout || "";
          const stderr = data.excerpt?.stderr || "";
          appendGenerateLog(`[serial_debug_done] ${data.status || ""} · ${data.port || "-"} · ${data.bytes || 0} bytes · ${data.report || ""}\n`);
          appendGenerateTerminal(`--- serial ${data.status || ""} ${data.port || "-"} ---\n${stdout || stderr || "无串口输出"}\n`);
        } else if (event.type === "runtime_log_gate_done") {
          const ok = data.status === "passed";
          setProjectWorkStatus(ok ? "串口日志验收通过" : "串口日志验收失败", (data.missing || []).join(" / ") || data.status || "", ok ? "done" : "warning");
          appendGenerateLog(`[runtime_log_gate_done] ${data.status || ""} · missing ${(data.missing || []).join(", ") || "-"} · forbidden ${(data.forbidden || []).join(", ") || "-"} · ${data.report || ""}\n`);
        } else if (event.type === "runtime_repair_skipped") {
          setProjectWorkStatus("运行验收未通过，已停止自动修复", data.reason || "", "warning");
          appendGenerateLog(`[runtime_repair_skipped] ${data.reason || ""}\n`);
          if (data.reports?.length) appendGenerateLog(`${data.reports.join("\n")}\n`);
          appendGenerateStatus(
            "运行修复已跳过",
            [
              data.reason || "",
              `verify：${data.verify_status || "-"}`,
              `log_gate：${data.log_gate_status || "-"}`,
              data.reports?.length ? `报告：\n${data.reports.join("\n")}` : "",
            ].filter(Boolean).join("\n")
          );
        } else if (event.type === "flash_done" || event.type === "verify_done") {
          appendGenerateLog(`[${event.type}] ${data.status || ""} · ${data.report || ""}\n`);
          const stdout = data.excerpt?.stdout || "";
          const stderr = data.excerpt?.stderr || "";
          const command = data.excerpt?.command ? `$ ${data.excerpt.command}\n` : "";
          if (stdout || stderr || command) {
            appendGenerateTerminal(`--- ${event.type} ${data.status || ""} ---\n${command}${stderr || stdout || "无终端输出"}\n`);
          }
        } else if (event.type === "generate_done") {
          appendGenerateLog(`[generate_done] ${data.status || ""} · ${data.generated_project_dir || ""}\n`);
          appendGenerateStatus("流水线完成", `状态：${data.status || "-"}\n工程目录：${data.generated_project_dir || "-"}`);
        } else if (event.type === "generate_result") {
          appendGenerateLog(`[generate_result] ${data.status || ""}\n`);
          appendGenerateStatus("生成结果", `状态：${data.status || "-"}\n工程目录：${data.generated_project_dir || "-"}`);
        } else if (event.type === "done") {
          state.projectState = data.state;
          renderProjectState(data.state);
          const status = data.result?.status || "unknown";
          const ok = status === "passed" || status === "build_passed";
          setGenerateConsoleStatus(ok ? "done" : "failed");
          setProjectWorkStatus(ok ? "生成工程完成" : "生成工程未完成", status, ok ? "done" : "failed");
          appendGenerateStatus(ok ? "工程生成完成" : "工程生成未完成", `状态：${status}\n工程目录：${data.result?.generated_project_dir || "-"}`);
        } else if (event.type === "error") {
          if (data.state) {
            state.projectState = data.state;
            renderProjectState(data.state);
          }
          throw new Error(data.error || "generate stream failed");
        } else if (event.type === "heartbeat") {
          appendGenerateLog("[heartbeat]\n");
        }
      }
    );
  } catch (error) {
    const msg = error?.message || String(error);
    appendGenerateLog(`[error] ${msg}\n`);
    appendGenerateStatus("生成失败", msg);
    setGenerateConsoleStatus("failed");
    setProjectWorkStatus("生成工程失败", msg, "failed");
  } finally {
    generateStreamActive = false;
    $("generateProjectBtn").disabled = false;
    setBoardPreflightButtonsDisabled(false);
    renderProjectProgress(state.projectState);
  }
}

async function resolveChip() {
  const input = $("resolveInput");
  if (!input) return;
  const value = input.value.trim();
  if (!value) return;
  const data = await getJson(`/api/resolve-chip?chip=${encodeURIComponent(value)}`);
  props("resolveOutput", "textContent", JSON.stringify(data, null, 2));
}

async function loadArtifact(path) {
  const data = await getJson(`/api/artifact?path=${encodeURIComponent(path)}`);
  props("artifactViewer", "textContent", data.content);
}

/* ── Event binding ─────────────────────── */

function bindEvents() {
  bindParseConsoleScrollEvents();
  bindGenerateConsoleScrollEvents();
  bindChatScrollEvents();
  initGenerateConsoleSplitter();
  bindUploadDropzone("projectUploadDropzone", "fileInput", "projectUploadSelection");
  bindUploadDropzone("cubemxUploadDropzone", "cubemxFileInput", "cubemxUploadSelection");
  $("cubemxFileInput")?.addEventListener("change", renderCubeMXUploadSelection);
  bindUploadDropzone("manualUploadDropzone", "manualFileInput", "manualUploadSelection");
  $("projectUploadSelection")?.addEventListener("click", (event) => {
    const button = event.target?.closest?.("[data-remove-project-upload]");
    if (!button) return;
    removeProjectUploadFile(Number(button.dataset.removeProjectUpload));
  });
  bind($("refreshBtn"), "click", refresh);
  bind($("themeToggle"), "click", toggleTheme);
  bind($("homeNewProjectBtn"), "click", showNewProjectDialog);
  bind($("homeOpenWorkspaceBtn"), "click", () => switchPage("workspace"));
  bind($("homeOpenManualBtn"), "click", () => switchPage("manual"));
  bind($("homeReloadProjectsBtn"), "click", () => loadProjects(state.activeProject));
  bind($("reloadProjectsBtn"), "click", () => loadProjects(state.activeProject));
  bind($("reloadManualsBtn"), "click", reloadManuals);
  bind($("closeManualParseProgressBtn"), "click", closeManualParseProgress);
  bind($("saveMetadataBtn"), "click", saveProjectMetadata);
  safeBind("uploadForm", "submit", (e) => uploadFiles(e));
  safeBind("cubemxUploadForm", "submit", (e) => uploadCubeMXProject(e));
  safeBind("manualUploadForm", "submit", (e) => uploadManuals(e));
  bind($("saveProjectManualsBtn"), "click", saveProjectManuals);
  bind($("sendChatBtn"), "click", sendChat);
  bind($("closeChatDialogBtn"), "click", closeChatDialog);
  bind($("parseProjectBtn"), "click", parseProject);
  bind($("projectPrimaryActionBtn"), "click", runProjectWorkflowAction);
  bind($("closeParseConsoleBtn"), "click", closeParseConsole);
  bind($("openParsePromptBtn"), "click", () => openPromptViewer("资料解析提示", parseConsoleState.prompt));
  bind($("boardPreflightBtn"), "click", boardPreflight);
  bind($("progressBoardPreflightBtn"), "click", boardPreflight);
  bind($("hardwareStatusHistoryBtn"), "click", openProjectWorkStatusHistory);
  bind($("openGenerateConsoleBtn"), "click", openGenerateConsole);
  bind($("closeGenerateConsoleBtn"), "click", closeGenerateConsole);
  bind($("openGeneratePromptBtn"), "click", () => openPromptViewer("工程生成必要提示", generateConsoleState.prompt));
  bind($("openGenerateLogBtn"), "click", () => openPromptViewer("工程生成事件日志", generateConsoleState.log));
  bind($("generateProjectBtn"), "click", generateProject);
  bind($("openRepairDialogBtn"), "click", openRepairDialog);
  bind($("sendRepairBtn"), "click", sendRepair);
  bind($("closeRepairDialogBtn"), "click", closeRepairDialog);
  bind($("captureRepairSerialBtn"), "click", captureRepairSerial);
  bind($("clearRepairSerialBtn"), "click", clearRepairSerial);
  bind($("rollbackGeneratedProjectBtn"), "click", showRollbackGeneratedProjectDialog);
  bind($("deleteGeneratedProjectBtn"), "click", showDeleteGeneratedProjectDialog);
  bind($("restoreProjectBaseBtn"), "click", restoreProjectBase);
  bind($("closeProjectBtn"), "click", closeProject);
  bind($("projectWorkStatusHistoryBtn"), "click", openProjectWorkStatusHistory);
  bind($("closeProjectWorkStatusHistoryBtn"), "click", closeProjectWorkStatusHistory);
  bind($("clearProjectWorkStatusHistoryBtn"), "click", clearProjectWorkStatusHistory);
  bind($("projectDetailHumanBtn"), "click", () => setProjectDetailMode("human"));
  bind($("projectDetailJsonBtn"), "click", () => setProjectDetailMode("json"));
  bind($("chipSearch"), "input", (e) => {
    state.query = e.target.value.trim();
    renderChips().catch(showError);
  });
  bind($("familySelect"), "change", (e) => {
    state.family = e.target.value;
    renderChips().catch(showError);
  });
  bind($("resolveBtn"), "click", resolveChip);
  document.querySelectorAll("[data-artifact]").forEach((button) => {
    button.addEventListener("click", () => loadArtifact(button.dataset.artifact).catch(showError));
  });

  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => switchPage(tab.dataset.page));
  });

  // Confirm dialog
  bind($("confirmCancel"), "click", () => hideConfirm(false));
  bind($("confirmOk"), "click", () => hideConfirm(true));
  $("confirmDialog").addEventListener("click", (e) => {
    if (e.target === $("confirmDialog")) hideConfirm(false);
  });
  bind($("hardwareVerifyCancel"), "click", () => closeHardwareVerificationDialog(false));
  bind($("hardwareVerifyOk"), "click", confirmHardwareVerificationDialog);
  $("hardwareVerifyDialog")?.addEventListener("click", (e) => {
    if (e.target === $("hardwareVerifyDialog")) closeHardwareVerificationDialog(false);
  });
  $("hardwareVerifyInput")?.addEventListener("input", (e) => {
    $("hardwareVerifyOk").disabled = e.target.value.trim().toLowerCase() !== "yes";
  });
  $("manualParseProgressDialog")?.addEventListener("click", (e) => {
    if (e.target === $("manualParseProgressDialog")) closeManualParseProgress();
  });

  // New project dialog
  bind($("welcomeNewProjectBtn"), "click", showNewProjectDialog);
  bind($("newProjectCancel"), "click", () => $("newProjectDialog").setAttribute("hidden", ""));
  bind($("newProjectCreate"), "click", createProject);
  $("newProjectDialog").addEventListener("click", (e) => {
    if (e.target === $("newProjectDialog")) $("newProjectDialog").setAttribute("hidden", "");
  });
  $("newProjectName").addEventListener("input", updateCreateButton);
  $("newProjectChip").addEventListener("input", () => {
    _selectedChip = null;
    $("newProjectChipSelected").textContent = "";
    updateCreateButton();
    clearTimeout(_chipSearchTimer);
    _chipSearchTimer = setTimeout(() => searchChipsForNewProject(), 300);
  });
  $("newProjectFamily").addEventListener("change", () => {
    _selectedChip = null;
    $("newProjectChipSelected").textContent = "";
    updateCreateButton();
    searchChipsForNewProject();
  });

  // Delete project dialog
  bind($("deleteProjectCancel"), "click", () => $("deleteProjectDialog").setAttribute("hidden", ""));
  bind($("deleteProjectOk"), "click", deleteProject);
  $("deleteProjectDialog").addEventListener("click", (e) => {
    if (e.target === $("deleteProjectDialog")) $("deleteProjectDialog").setAttribute("hidden", "");
  });
  $("deleteProjectInput").addEventListener("input", (e) => {
    $("deleteProjectOk").disabled = e.target.value.trim().toLowerCase() !== "yes";
  });

  bind($("deleteGeneratedProjectCancel"), "click", () => $("deleteGeneratedProjectDialog").setAttribute("hidden", ""));
  bind($("deleteGeneratedProjectOk"), "click", confirmGeneratedProjectDeletion);
  $("deleteGeneratedProjectDialog").addEventListener("click", (e) => {
    if (e.target === $("deleteGeneratedProjectDialog")) $("deleteGeneratedProjectDialog").setAttribute("hidden", "");
  });
  $("deleteGeneratedProjectInput").addEventListener("input", (e) => {
    $("deleteGeneratedProjectOk").disabled = e.target.value.trim().toLowerCase() !== "yes";
  });
  $("projectWorkStatusHistoryDialog").addEventListener("click", (e) => {
    if (e.target === $("projectWorkStatusHistoryDialog")) closeProjectWorkStatusHistory();
  });
  $("chatDialog")?.addEventListener("click", (e) => {
    if (e.target === $("chatDialog")) closeChatDialog();
  });
  $("repairDialog")?.addEventListener("click", (e) => {
    if (e.target === $("repairDialog")) closeRepairDialog();
  });
  $("repairInput")?.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") sendRepair().catch(showError);
  });
  $("repairSerialOutput")?.addEventListener("input", syncRepairSerialFromInput);
  bind($("closePromptViewerBtn"), "click", closePromptViewer);
  $("promptViewerDialog")?.addEventListener("click", (e) => {
    if (e.target === $("promptViewerDialog")) closePromptViewer();
  });
}

function bind(el, event, fn) {
  if (el) el.addEventListener(event, (e) => Promise.resolve(fn(e)).catch(showError));
}

function safeBind(id, event, fn) {
  const el = $(id);
  if (el) el.addEventListener(event, (e) => fn(e).catch(showError));
}

/* ── Init ──────────────────────────────── */

initTheme();
initPage();
bindEvents();
startBoardLiveStatusPolling();

refresh().catch((error) => {
  document.body.innerHTML = `<pre>${escapeHtml(error.stack || error.message)}</pre>`;
});
