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
};

const parseConsoleState = {
  status: "idle",
  prompt: "",
  hardware: "",
  reasoning: "",
  content: "",
  log: "",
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
};

const PARSE_CONSOLE_AUTO_RESUME_MS = 10000;
const PARSE_CONSOLE_PANE_IDS = [
  "parseConsoleHardwareStatus",
  "parseConsoleReasoning",
  "parseConsoleContent",
  "parseConsoleLog",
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
let boardLiveStatusTimer = null;
let boardLiveStatusSignature = "";
let boardLiveStatusRequestId = 0;
let boardLiveStatusPollingStarted = false;
let boardLiveStatusInFlight = false;
let boardLiveStatusRefreshQueued = false;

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

function resetParseConsole() {
  parseConsoleState.status = "ready";
  parseConsoleState.prompt = "";
  parseConsoleState.hardware = "";
  parseConsoleState.reasoning = "";
  parseConsoleState.content = "";
  parseConsoleState.log = "";
  resetParseConsoleScrollState();
  renderParseConsole();
}

function openParseConsole() {
  renderParseConsole();
  $("parseConsoleDialog")?.removeAttribute("hidden");
}

function closeParseConsole() {
  $("parseConsoleDialog")?.setAttribute("hidden", "");
}

function clearParseConsole() {
  resetParseConsole();
  parseConsoleState.status = "idle";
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
  renderParseConsole();
}

function appendParsePrompt(value) {
  parseConsoleState.prompt += value;
  renderPromptViewerIfOpen("硬件准备必要提示", parseConsoleState.prompt);
}

function appendParseReasoning(value) {
  parseConsoleState.reasoning += value;
  renderParseConsole();
}

function appendParseContent(value) {
  parseConsoleState.content += value;
  renderParseConsole();
}

function appendParseLog(value) {
  parseConsoleState.log += value;
  renderParseConsole();
}

function renderParseConsole() {
  props("parseConsoleStatus", "textContent", parseConsoleState.status || "idle");
  props("parseConsoleHardwareStatus", "textContent", parseConsoleState.hardware || hardwareConsoleSummary());
  props(
    "parseConsoleReasoning",
    "textContent",
    parseConsoleState.reasoning ||
      "当前原理图解析默认关闭 Kimi 长思考，避免 reasoning 过长影响 JSON 输出；如果模型仍返回 reasoning，会显示在这里。"
  );
  props("parseConsoleContent", "textContent", parseConsoleState.content || "等待模型输出...");
  props("parseConsoleLog", "textContent", parseConsoleState.log || "暂无事件。");
  PARSE_CONSOLE_PANE_IDS.forEach(maybeAutoScrollParseConsolePane);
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

function resetGenerateConsole() {
  generateConsoleState.status = "ready";
  generateConsoleState.prompt = "";
  generateConsoleState.terminal = "";
  generateConsoleState.reasoning = "";
  generateConsoleState.content = "";
  generateConsoleState.log = "";
  generateConsoleState.timeline = [];
  generateConsoleState.timelineActive = {};
  resetGenerateConsoleScrollState();
  renderGenerateConsole();
}

function openGenerateConsole() {
  renderGenerateConsole();
  $("generateConsoleDialog")?.removeAttribute("hidden");
}

function closeGenerateConsole() {
  $("generateConsoleDialog")?.setAttribute("hidden", "");
}

function clearGenerateConsole() {
  resetGenerateConsole();
  generateConsoleState.status = "idle";
  renderGenerateConsole();
}

function setGenerateConsoleStatus(status) {
  const wasRunning = generateConsoleState.status === "running";
  generateConsoleState.status = status;
  if (status === "running" && !wasRunning) {
    resetGenerateConsoleScrollState();
  } else if (status !== "running") {
    clearGenerateConsoleResumeTimers();
  }
  renderGenerateConsole();
}

function appendGeneratePrompt(value) {
  generateConsoleState.prompt += value;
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
  renderPromptViewerIfOpen("工程生成事件日志", generateConsoleState.log);
  renderGenerateConsole();
}

function appendGenerateTimeline(type, title, value, options = {}) {
  const text = String(value || "");
  if (!text.trim()) return;
  const timeline = generateConsoleState.timeline;
  const activeKey = options.activeKey ? `${type}:${title}:${options.activeKey}` : "";
  if (options.merge && activeKey) {
    const activeIndex = generateConsoleState.timelineActive[activeKey];
    const active = Number.isInteger(activeIndex) ? timeline[activeIndex] : null;
    if (active && active.type === type && active.title === title) {
      active.text += text;
      return;
    }
  }
  const last = timeline[timeline.length - 1];
  if (options.merge && last && last.type === type && last.title === title) {
    last.text += text;
    if (activeKey) generateConsoleState.timelineActive[activeKey] = timeline.length - 1;
    return;
  }
  timeline.push({
    type,
    title,
    text,
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    activeKey,
  });
  if (activeKey) generateConsoleState.timelineActive[activeKey] = timeline.length - 1;
  compactGenerateTimeline();
}

function compactGenerateTimeline() {
  const maxItems = 240;
  const timeline = generateConsoleState.timeline;
  if (timeline.length <= maxItems) return;
  const removed = timeline.length - maxItems;
  generateConsoleState.timeline = timeline.slice(-maxItems);
  for (const [key, index] of Object.entries(generateConsoleState.timelineActive)) {
    const nextIndex = index - removed;
    if (nextIndex < 0) {
      delete generateConsoleState.timelineActive[key];
    } else {
      generateConsoleState.timelineActive[key] = nextIndex;
    }
  }
}

function closeGenerateTimelineGroup(activeKey = "llm") {
  for (const key of Object.keys(generateConsoleState.timelineActive)) {
    if (key.endsWith(`:${activeKey}`)) delete generateConsoleState.timelineActive[key];
  }
}

function renderGenerateConsole() {
  props("generateConsoleStatus", "textContent", generateConsoleState.status || "idle");
  renderGenerateTimeline();
  GENERATE_CONSOLE_PANE_IDS.forEach(scheduleGenerateConsoleAutoScroll);
}

function renderGenerateTimeline() {
  const root = $("generateConsoleTimeline");
  if (!root) return;
  if (!generateConsoleState.timeline.length) {
    root.innerHTML = `<div class="timeline-empty">等待工程生成输出...</div>`;
    return;
  }
  const running = generateConsoleState.status === "running";
  const activeIndexes = new Set(Object.values(generateConsoleState.timelineActive));
  root.innerHTML = generateConsoleState.timeline
    .map((item, index) => renderTimelineItem(item, { running, active: activeIndexes.has(index) }))
    .join("");
}

function renderTimelineItem(item, { running = false, active = false } = {}) {
  const type = item.type || "answer";
  const title = item.title || timelineTitle(type);
  const time = item.time ? `<span>${escapeHtml(item.time)}</span>` : "";
  const body = type === "terminal"
    ? `<pre>${escapeHtml(item.text || "")}</pre>`
    : `<div class="timeline-markdown markdown-body">${renderMarkdown(item.text || "")}</div>`;
  if (type === "reasoning") {
    return `
      <details class="timeline-item timeline-${escapeHtml(type)}" ${running && active ? "open" : ""}>
        <summary><strong>${escapeHtml(title)}</strong>${time}</summary>
        <div class="timeline-body">${body}</div>
      </details>
    `;
  }
  return `
    <article class="timeline-item timeline-${escapeHtml(type)}">
      <div class="timeline-title"><strong>${escapeHtml(title)}</strong>${time}</div>
      <div class="timeline-body">${body}</div>
    </article>
  `;
}

function timelineTitle(type) {
  if (type === "reasoning") return "思考";
  if (type === "terminal") return "工具 / 终端";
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

  $("chipCount").textContent = catalog.summary?.chip_count ?? "-";
  $("familyCount").textContent = catalog.summary?.family_count ?? "-";
  $("pipelineStatus").textContent = state.projectState?.summary?.status || appState.summary?.status || "-";
  $("targetChip").textContent = state.projectState?.metadata?.target_chip || appState.config?.target_chip || "-";

  renderFamilies(catalog);
  renderManualLibrary();
  renderReports(state.projectState?.reports || appState.reports || {});
  await Promise.all([renderChips(), loadProjects(state.activeProject)]);
}

function renderFamilies(catalog) {
  const select = $("familySelect");
  const current = select.value;
  const families = Object.keys(catalog.families || {}).sort();
  select.innerHTML = `<option value="">全部家族</option>` +
    families.map((family) => `<option value="${escapeHtml(family)}">${escapeHtml(family)}</option>`).join("");
  select.value = families.includes(current) ? current : "";
}

async function renderChips() {
  const params = new URLSearchParams();
  if (state.query) params.set("query", state.query);
  if (state.family) params.set("family", state.family);
  params.set("limit", "300");
  const data = await getJson(`/api/chips?${params}`);
  const tbody = $("chipTable");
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
  root.innerHTML = ["build", "flash", "verify"].map((name) => {
    const report = reports[name];
    const status = statusText(report);
    return `
      <div class="report ${escapeHtml(status)}">
        <div><strong>${name}</strong> · ${escapeHtml(status)}</div>
        <div>returncode: ${escapeHtml(report?.returncode ?? "-")}</div>
        <div>warnings: ${escapeHtml(report?.warnings ?? "-")} · errors: ${escapeHtml(report?.errors ?? "-")}</div>
        <div>elapsed: ${escapeHtml(report?.elapsed_seconds ?? "-")}s</div>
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
    btn.addEventListener("click", () => showDeleteProjectDialog(btn.dataset.deleteProject).catch(showError));
  });
}

async function openProject(name) {
  if (!name) return;
  state.activeProject = name;
  loadProjectWorkStatusHistory(name);
  state.projectState = await getJson(`/api/projects/${encodeURIComponent(name)}/state`);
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
    renderProjectDetails(null);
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
  renderProjectDetails(projectState);
}

function projectDetailPayload(projectState = state.projectState) {
  if (!projectState) return {};
  const metadata = projectState.metadata || {};
  return {
    status: projectState.summary?.status || metadata.status || "-",
    metadata,
    context: projectState.context,
    reports: projectState.reports || {},
    board_preflight: projectState.board_preflight || null,
    selected_manuals: projectState.selected_manuals || [],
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
  const routing = context.document_index?.routing || {};
  const reports = payload.reports || {};
  const preflight = payload.board_preflight || null;
  const selectedManuals = payload.selected_manuals || [];
  const files = payload.files || [];
  const parsedArtifacts = context.parsed_artifacts || [];
  const lines = [
    `项目：${metadata.project_name || state.activeProject || "-"}`,
    `当前状态：${payload.status || "-"}`,
    `目标芯片：${metadata.target_chip || "未设置"}`,
    `封装：${metadata.target_package || "未设置"}`,
    `厂商：${metadata.target_vendor || "未设置"}`,
    `模板：${metadata.template_name || "未初始化"}${metadata.template_status ? ` · ${metadata.template_status}` : ""}`,
    "",
    "路径",
    `- 输出目录：${payload.output_dir || "-"}`,
    `- 生成工程：${payload.generated_project_dir || "尚未生成"}`,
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
  lines.push("", "构建/烧录/验证");
  lines.push(`- 开发板预检: ${preflight ? boardPreflightStatusLabel(preflight.status) : "未执行"}`);
  if (preflight) {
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
  for (const name of ["build", "flash", "verify"]) {
    const report = reports[name];
    lines.push(`- ${name}: ${statusText(report)}${report?.returncode !== undefined ? ` · returncode ${report.returncode}` : ""}`);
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
    const isParsed = status === "parsed" || status === "partial";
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
        ${!canReparse ? `<button data-parse-manual="${escapeHtml(manual.manual_id)}" class="text-btn">解析</button>` : ""}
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

function closeChatDialog() {
  $("chatDialog")?.setAttribute("hidden", "");
}

function renderChatDialogStatus() {
  const status = Object.values(chatScrollStates).some((pane) => pane.streaming) ? "streaming" : "ready";
  const count = $("chatDialogLog")?.children.length || 0;
  props("chatDialogStatus", "textContent", `${status} · ${count} 条消息`);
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

function showDeleteGeneratedProjectDialog() {
  const name = activeProjectName();
  if (!name) return;
  $("deleteGeneratedProjectMessage").textContent =
    `确定要删除项目「${name}」的生成工程内容吗？将删除需求对话、requirements、project_config、旧 stm32_project、DeepSeek 响应、修复上下文、构建/烧录/验证报告和日志，然后恢复一份标准 STM32 模板基座。`;
  $("deleteGeneratedProjectInput").value = "";
  $("deleteGeneratedProjectOk").disabled = true;
  $("deleteGeneratedProjectOk").textContent = "删除并恢复标准模板";
  $("deleteGeneratedProjectDialog")._mode = "reset-template";
  $("deleteGeneratedProjectDialog").removeAttribute("hidden");
  $("deleteGeneratedProjectInput").focus();
}

function showRollbackGeneratedProjectDialog() {
  const name = activeProjectName();
  if (!name) return;
  $("deleteGeneratedProjectMessage").textContent =
    `确定要回退项目「${name}」的本次生成工程吗？只会删除 output/stm32_project、DeepSeek 生成响应、修复上下文和构建/烧录/验证报告；不会删除需求对话、requirements、project_config、上传文件、Kimi 解析结果或开发板预检记录。`;
  $("deleteGeneratedProjectInput").value = "";
  $("deleteGeneratedProjectOk").disabled = true;
  $("deleteGeneratedProjectOk").textContent = "回退生成工程";
  $("deleteGeneratedProjectDialog")._mode = "rollback-stm32";
  $("deleteGeneratedProjectDialog").removeAttribute("hidden");
  $("deleteGeneratedProjectInput").focus();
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
  $("deleteGeneratedProjectDialog").setAttribute("hidden", "");
  setProjectWorkStatus("重置生成工程中...", "删除旧生成产物，并恢复标准 STM32 模板基座", "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/generated-project`, { confirm: "yes" });
  state.projectState = data.state;
  renderProjectState(data.state);
  const cleared = data.result?.cleared || {};
  const template = data.result?.template || {};
  if (template.status === "ready") {
    setProjectWorkStatus(
      "已恢复标准模板",
      `删除 ${cleared.removed?.length || 0} 项，模板 ${template.template || "-"} 已就绪`,
      "done"
    );
  } else {
    setProjectWorkStatus(
      "旧生成内容已删除，模板未恢复",
      template.reason || "请检查目标芯片和本地模板配置",
      "warning"
    );
  }
}

async function rollbackGeneratedProject() {
  const name = activeProjectName();
  if (!name) return;
  $("deleteGeneratedProjectDialog").setAttribute("hidden", "");
  setProjectWorkStatus("回退生成工程中...", "只删除 STM32 工程和生成报告，保留需求对话", "running");
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/generated-stm32-project`, { confirm: "yes" });
  state.projectState = data.state;
  renderProjectState(data.state);
  const removed = data.result?.removed || [];
  setProjectWorkStatus("已回退生成工程", `删除 ${removed.length} 项，需求对话和解析结果已保留`, "done");
}

async function boardPreflight() {
  const name = activeProjectName();
  if (!name) return;
  $("boardPreflightBtn").disabled = true;
  openParseConsole();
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
    setProjectWorkStatus("开发板预检失败", msg, "failed");
  } finally {
    $("boardPreflightBtn").disabled = false;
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
  const input = $("fileInput");
  if (!name || !input.files.length) return;
  setProjectWorkStatus("上传项目文件中...", `${input.files.length} 个文件`, "running");
  const form = new FormData();
  for (const file of input.files) form.append("file", file, file.name);
  const res = await fetch(`/api/projects/${encodeURIComponent(name)}/files`, {
    method: "POST",
    body: form,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  input.value = "";
  state.projectState = data.state;
  renderProjectState(data.state);
  setProjectWorkStatus("项目文件已上传", `${data.saved?.length || 0} 个文件`, "done");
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
  state.manuals = data.manuals || [];
  renderManualLibrary();
  renderProjectManualSelector(state.projectState);
  setProjectWorkStatus("手册已上传", `${data.saved?.length || 0} 个文件`, "done");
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
    stopParseProgress();
    await reloadManuals();
    const updated = state.manuals.find((m) => m.manual_id === manualId);
    if (updated?.status === "failed") {
      alert(`解析失败: ${updated.error || "未知错误"}`);
    }
  } catch (err) {
    stopParseProgress();
    await reloadManuals();
    alert(`解析失败: ${err?.message || String(err)}`);
  }
}

let _parseTimer = null;
let _parseStart = 0;
let _progressManualId = null;

async function pollProgress(manualId) {
  try {
    const data = await getJson(`/api/manuals/${encodeURIComponent(manualId)}/progress`);
    const badge = document.querySelector(`[data-parse-progress="${manualId}"]`);
    if (!badge) return;
    const total = data.total_pages || 0;
    const parsed = data.parsed_pages || 0;
    const elapsed = Math.floor((Date.now() - _parseStart) / 1000);
    if (total > 0) {
      badge.textContent = `解析中 ${parsed}/${total} 页 ${elapsed}s`;
    } else {
      badge.textContent = `解析中 ${elapsed}s`;
    }
  } catch (e) {
    // ignore poll errors silently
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
  pollProgress(manualId);
  _parseTimer = setInterval(() => pollProgress(manualId), 2000);
}

function stopParseProgress() {
  if (_parseTimer) {
    clearInterval(_parseTimer);
    _parseTimer = null;
  }
  _progressManualId = null;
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
        setProjectWorkStatus("需求已更新", "点击“生成工程”后才会把需求写入本地代码", "done");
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
  setProjectWorkStatus("Kimi 解析已启动", "详情见硬件准备窗口", "running");
  resetParseConsole();
  openParseConsole();
  setParseConsoleStatus("running");
  appendParseLog(`[start] 项目: ${name}\n`);

  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(name)}/parse-stream`,
      {},
      (event) => {
        const data = event.data;
        if (event.type === "parse_start") {
          const pages = data.pages || 1;
          const chip = data.chip || "";
          setProjectWorkStatus("Kimi 正在解析原理图", `${chip || "-"} · ${pages} 页`, "running");
          appendParseLog(`[parse_start] 目标芯片: ${chip || "-"} · 原理图页数: ${pages}\n`);
          appendParsePrompt(`项目: ${name}\n目标芯片: ${chip || "-"}\n原理图页数: ${pages}\n\n`);
        } else if (event.type === "page_start") {
          setProjectWorkStatus("Kimi 正在解析原理图", `第 ${data.page}/${data.total} 页`, "running");
          appendParseLog(`[page_start] 第 ${data.page}/${data.total} 页: ${data.file || ""}\n`);
        } else if (event.type === "request") {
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
          const status = data.status || (data.error ? "failed" : "ok");
          appendParseLog(
            `[page_done] 第 ${data.page} 页 · ${status} · 芯片: ${data.chip || "?"} · ` +
            `pins: ${data.pins} · 外设: ${data.peripherals}` +
            (data.parse_error ? ` · JSON解析失败: ${data.parse_error}` : "") +
            (data.error ? ` · 错误: ${data.error}` : "") +
            "\n"
          );
        } else if (event.type === "parse_done" || event.type === "done") {
          state.projectState = data.state || data.result?.state;
          if (state.projectState) renderProjectState(state.projectState);
          appendParseLog("[done] 解析完成\n");
          setParseConsoleStatus("done");
          setProjectWorkStatus("Kimi 解析完成", "已更新硬件知识和引脚映射", "done");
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
  $("generateProjectBtn").disabled = true;
  $("boardPreflightBtn").disabled = true;
  setProjectWorkStatus("生成 STM32 工程中...", "详情见工程生成窗口", "running");
  resetGenerateConsole();
  openGenerateConsole();
  setGenerateConsoleStatus("running");
  appendGenerateLog(`[start] 项目: ${name}\n`);
  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(name)}/generate-stream`,
      {},
      (event) => {
        const data = event.data;
        if (event.type === "preflight_start") {
          setProjectWorkStatus("生成前开发板预检中...", `${data.chip || "-"} · 只读检查`, "running");
          appendGenerateLog(`[preflight_start] 项目: ${data.project || name} · 芯片: ${data.chip || "-"}\n`);
          appendGeneratePrompt(
            `--- 生成前开发板预检 ---\n` +
            `目的: 确认具体芯片、烧录工具、调试器连接和调试串口状态；不擦写、不烧录。\n` +
            `硬阻止: 芯片无效、不是具体订货号、SDK 缺失、实测芯片家族明显不匹配。\n\n`
          );
        } else if (event.type === "preflight_tools") {
          appendGenerateLog(`[preflight_tools] 可用工具: ${(data.available || []).join(", ") || "-"}\n`);
        } else if (event.type === "preflight_done") {
          refreshBoardLiveStatus();
          const status = data.status || "unknown";
          const kind = status === "passed" ? "done" : status === "failed" ? "failed" : "warning";
          setProjectWorkStatus(`开发板预检${boardPreflightStatusLabel(status)}`, data.summary || "", kind);
          appendGenerateLog(`[preflight_done] ${status} · ${data.summary || ""}\n`);
          if (data.blockers?.length) appendGenerateLog(`[preflight_blockers] ${data.blockers.join("；")}\n`);
          if (data.warnings?.length) appendGenerateLog(`[preflight_warnings] ${data.warnings.join("；")}\n`);
          if (data.flash_methods?.length) {
            appendGenerateLog(
              `[preflight_flash_methods] ${data.flash_methods.map((item) => `${item.method}:${item.status}`).join(", ")}\n`
            );
          }
        } else if (event.type === "preflight_blocked") {
          appendGenerateLog(`[preflight_blocked] ${data.summary || ""}\n`);
        } else if (event.type === "template_applied") {
          appendGenerateLog(`[template_applied] ${data.template || ""} · ${data.count || 0} 个文件\n`);
          if (data.files?.length) appendGenerateLog(`${data.files.join("\n")}\n`);
        } else if (event.type === "generate_start") {
          setProjectWorkStatus("生成 STM32 工程中...", `${data.chip || "-"} · 准备流水线`, "running");
          appendGenerateLog(`[generate_start] 项目: ${data.project || name} · 芯片: ${data.chip || "-"}\n`);
        } else if (event.type === "generate_config") {
          appendGeneratePrompt(`项目配置: ${data.config_path || "-"}\n\n`);
        } else if (event.type === "stage") {
          setProjectWorkStatus(`生成阶段 ${data.index}/${data.total}: ${data.name}`, "", "running");
          appendGenerateLog(`[stage] ${data.index}/${data.total} ${data.name}\n`);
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
          setProjectWorkStatus("DeepSeek 按模块里程碑生成工程", `${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""}`, "running");
          appendGenerateLog(
            `[module_start] round ${data.round} · ${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""}\n`
          );
          if (data.file_targets?.length) appendGenerateLog(`目标文件:\n${data.file_targets.join("\n")}\n`);
          if (data.required_logs?.length) appendGenerateLog(`串口验收日志:\n${data.required_logs.join("\n")}\n`);
        } else if (event.type === "llm_request") {
          closeGenerateTimelineGroup("llm");
          const phase = data.phase ? ` · ${data.phase}` : "";
          const batch = data.batch_index ? ` · batch ${data.batch_index}/${data.batch_total} ${data.title || data.batch || ""}` : "";
          setProjectWorkStatus("DeepSeek 正在生成工程文件", `round ${data.round}${phase}${batch}`, "running");
          appendGeneratePrompt(
            `--- round ${data.round}${phase}${batch} DeepSeek 请求 ---\n` +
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
        } else if (event.type === "llm_done") {
          closeGenerateTimelineGroup("llm");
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
          if (usageLine) appendGenerateTerminal(`[LLM] round ${data.round}${data.phase ? ` ${data.phase}` : ""}${usageLine}\n`);
        } else if (event.type === "llm_batch_done") {
          appendGenerateLog(
            `[module_done] round ${data.round} · ${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""} · 写入方式: ${formatWriteModes(data.write_modes)}\n`
          );
          if (data.files_written?.length) appendGenerateLog(`${data.files_written.join("\n")}\n`);
        } else if (event.type === "llm_batch_repair_start") {
          setProjectWorkStatus("模块未通过，正在原模块内修复", `${data.batch_index}/${data.batch_total} · ${data.batch_title || data.batch || ""} · ${data.attempt}/${data.max_attempts}`, "warning");
          appendGenerateLog(
            `[module_repair_start] round ${data.round} · ${data.batch_index}/${data.batch_total} · ` +
            `${data.batch_title || data.batch || ""} · attempt ${data.attempt}/${data.max_attempts} · ${data.repair_context || ""}\n`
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
          appendGenerateTerminal(`\n$ ${data.command || "make build"}\n# cwd: ${data.cwd || "-"}\n`);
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
        } else if (event.type === "generate_result") {
          appendGenerateLog(`[generate_result] ${data.status || ""}\n`);
        } else if (event.type === "done") {
          state.projectState = data.state;
          renderProjectState(data.state);
          const status = data.result?.status || "unknown";
          const ok = status === "passed" || status === "build_passed";
          setGenerateConsoleStatus(ok ? "done" : "failed");
          setProjectWorkStatus(ok ? "生成工程完成" : "生成工程未完成", status, ok ? "done" : "failed");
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
    setGenerateConsoleStatus("failed");
    setProjectWorkStatus("生成工程失败", msg, "failed");
  } finally {
    $("generateProjectBtn").disabled = false;
    $("boardPreflightBtn").disabled = false;
  }
}

async function resolveChip() {
  const value = $("resolveInput").value.trim();
  if (!value) return;
  const data = await getJson(`/api/resolve-chip?chip=${encodeURIComponent(value)}`);
  $("resolveOutput").textContent = JSON.stringify(data, null, 2);
}

async function loadArtifact(path) {
  const data = await getJson(`/api/artifact?path=${encodeURIComponent(path)}`);
  $("artifactViewer").textContent = data.content;
}

/* ── Event binding ─────────────────────── */

function bindEvents() {
  bindParseConsoleScrollEvents();
  bindGenerateConsoleScrollEvents();
  bindChatScrollEvents();
  bind($("refreshBtn"), "click", refresh);
  bind($("themeToggle"), "click", toggleTheme);
  bind($("reloadProjectsBtn"), "click", () => loadProjects(state.activeProject));
  bind($("reloadManualsBtn"), "click", reloadManuals);
  bind($("saveMetadataBtn"), "click", saveProjectMetadata);
  safeBind("uploadForm", "submit", (e) => uploadFiles(e));
  safeBind("manualUploadForm", "submit", (e) => uploadManuals(e));
  bind($("saveProjectManualsBtn"), "click", saveProjectManuals);
  bind($("sendChatBtn"), "click", sendChat);
  bind($("openChatDialogBtn"), "click", openChatDialog);
  bind($("closeChatDialogBtn"), "click", closeChatDialog);
  bind($("parseProjectBtn"), "click", parseProject);
  bind($("openHardwarePrepBtn"), "click", openParseConsole);
  bind($("closeParseConsoleBtn"), "click", closeParseConsole);
  bind($("clearParseConsoleBtn"), "click", clearParseConsole);
  bind($("openParsePromptBtn"), "click", () => openPromptViewer("硬件准备必要提示", parseConsoleState.prompt));
  bind($("boardPreflightBtn"), "click", boardPreflight);
  bind($("hardwareStatusHistoryBtn"), "click", openProjectWorkStatusHistory);
  bind($("openGenerateConsoleBtn"), "click", openGenerateConsole);
  bind($("closeGenerateConsoleBtn"), "click", closeGenerateConsole);
  bind($("clearGenerateConsoleBtn"), "click", clearGenerateConsole);
  bind($("openGeneratePromptBtn"), "click", () => openPromptViewer("工程生成必要提示", generateConsoleState.prompt));
  bind($("openGenerateLogBtn"), "click", () => openPromptViewer("工程生成事件日志", generateConsoleState.log));
  bind($("generateProjectBtn"), "click", generateProject);
  bind($("rollbackGeneratedProjectBtn"), "click", showRollbackGeneratedProjectDialog);
  bind($("deleteGeneratedProjectBtn"), "click", showDeleteGeneratedProjectDialog);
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
