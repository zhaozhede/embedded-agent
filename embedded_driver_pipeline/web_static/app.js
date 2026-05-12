const state = {
  catalog: null,
  family: "",
  query: "",
  projects: [],
  manuals: [],
  activeProject: "",
  projectState: null,
};

const $ = (id) => document.getElementById(id);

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

function showError(error) {
  const message = error?.message || String(error);
  $("projectOutput").textContent = message;
}

function statusText(report) {
  if (!report) return "missing";
  return report.status || "unknown";
}

function pathTail(path) {
  if (!path) return "-";
  const parts = path.split("/");
  return parts.slice(-3).join("/");
}

function activeProjectName() {
  return state.activeProject || $("projectSelect").value || "";
}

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
  select.innerHTML = `<option value="">全部家族 / All families</option>` +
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

async function loadProjects(preferred = "") {
  const data = await getJson("/api/projects");
  state.projects = data.projects || [];
  const select = $("projectSelect");
  const names = state.projects.map((project) => project.project_name);
  select.innerHTML = names.length
    ? names.map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join("")
    : `<option value="">无项目 / No project</option>`;
  const next = preferred && names.includes(preferred) ? preferred : (names[0] || "");
  select.value = next;
  if (next) {
    await selectProject(next);
  } else {
    state.activeProject = "";
    state.projectState = null;
    renderProjectState(null);
  }
}

async function selectProject(name) {
  if (!name) {
    renderProjectState(null);
    return;
  }
  state.activeProject = name;
  state.projectState = await getJson(`/api/projects/${encodeURIComponent(name)}/state`);
  renderProjectState(state.projectState);
}

function renderProjectState(projectState) {
  if (!projectState) {
    $("projectChipInput").value = "";
    $("projectPackageInput").value = "";
    $("projectFiles").innerHTML = "";
    $("chatLog").innerHTML = "";
    $("projectOutput").textContent = "";
    $("cacheStats").textContent = "cache hit: -";
    $("projectManualSelector").innerHTML = "";
    return;
  }
  const metadata = projectState.metadata || {};
  $("projectChipInput").value = metadata.target_chip || "";
  $("projectPackageInput").value = metadata.target_package || "";
  $("pipelineStatus").textContent = projectState.summary?.status || metadata.status || "-";
  $("targetChip").textContent = metadata.target_chip || "-";
  renderReports(projectState.reports || {});
  renderProjectFiles(projectState.files || []);
  renderProjectManualSelector(projectState);
  renderChat(projectState.chat || []);
  $("projectOutput").textContent = JSON.stringify({
    status: metadata.status,
    context: projectState.context,
    generated_project_dir: projectState.generated_project_dir,
    output_dir: projectState.output_dir,
  }, null, 2);
}

function renderManualLibrary() {
  const root = $("manualList");
  if (!state.manuals.length) {
    root.innerHTML = `<div class="empty">暂无手册 / No manuals</div>`;
    return;
  }
  root.innerHTML = state.manuals.map((manual) => `
    <div class="manual-row">
      <div>
        <strong>${escapeHtml(manual.filename || manual.manual_id)}</strong>
        <span>${escapeHtml(manual.status || "-")} · chunks: ${escapeHtml(manual.chunk_count ?? "-")}</span>
        <span class="path">${escapeHtml(manual.manual_id)}</span>
      </div>
      <button data-parse-manual="${escapeHtml(manual.manual_id)}">解析 / Parse</button>
    </div>
  `).join("");
  document.querySelectorAll("[data-parse-manual]").forEach((button) => {
    button.addEventListener("click", () => parseManual(button.dataset.parseManual).catch(showError));
  });
}

function renderProjectManualSelector(projectState) {
  const root = $("projectManualSelector");
  const selected = new Set(projectState?.metadata?.manual_ids || []);
  if (!state.manuals.length) {
    root.innerHTML = `<div class="empty">先在手册库上传并解析手册 / Upload and parse manuals first</div>`;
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
  if (!files.length) {
    root.innerHTML = `<div class="empty">暂无文件 / No files</div>`;
    return;
  }
  root.innerHTML = files.map((file) => `
    <div class="file-row">
      <strong>${escapeHtml(file.path)}</strong>
      <span>${escapeHtml(file.kind)} · ${escapeHtml(file.bytes)} bytes</span>
    </div>
  `).join("");
}

function renderChat(messages) {
  const root = $("chatLog");
  root.innerHTML = "";
  for (const message of messages) {
    appendChatMessage(message.role, message.content, { reasoning: message.reasoning_content || "" });
  }
  root.scrollTop = root.scrollHeight;
}

function appendChatMessage(role, content, options = {}) {
  const root = $("chatLog");
  const item = document.createElement("div");
  item.className = `chat-message ${role}`;
  const label = document.createElement("strong");
  label.textContent = role;
  const contentNode = document.createElement("div");
  contentNode.className = "chat-content";
  contentNode.textContent = content || "";
  item.append(label, contentNode);
  let reasoningNode = null;
  if (role === "assistant") {
    const details = document.createElement("details");
    details.className = "chat-reasoning";
    details.open = Boolean(options.reasoning || options.streaming);
    const summary = document.createElement("summary");
    summary.textContent = "思维链 / Reasoning";
    reasoningNode = document.createElement("div");
    reasoningNode.className = "reasoning-content";
    reasoningNode.textContent = options.reasoning || "";
    details.append(summary, reasoningNode);
    item.append(details);
  }
  root.append(item);
  root.scrollTop = root.scrollHeight;
  return { item, contentNode, reasoningNode };
}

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

async function createProject() {
  const projectName = $("projectNameInput").value.trim();
  if (!projectName) return;
  const data = await postJson("/api/projects", { project_name: projectName });
  $("projectNameInput").value = "";
  await loadProjects(data.project?.project_name || projectName);
}

async function saveProjectMetadata() {
  const name = activeProjectName();
  if (!name) return;
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/metadata`, {
    target_chip: $("projectChipInput").value.trim(),
    target_package: $("projectPackageInput").value.trim(),
    target_vendor: "STMicroelectronics",
  });
  state.projectState = data.state;
  renderProjectState(data.state);
}

async function uploadFiles(event) {
  event.preventDefault();
  const name = activeProjectName();
  const input = $("fileInput");
  if (!name || !input.files.length) return;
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
  $("projectOutput").textContent = JSON.stringify(data.saved, null, 2);
}

async function parseManual(manualId) {
  if (!manualId) return;
  $("projectOutput").textContent = `Parsing manual ${manualId}...`;
  const data = await postJson(`/api/manuals/${encodeURIComponent(manualId)}/parse`, { force: false, use_vision: true });
  state.manuals = data.manuals || [];
  renderManualLibrary();
  renderProjectManualSelector(state.projectState);
  $("projectOutput").textContent = JSON.stringify(data.manual, null, 2);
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
  const manualIds = Array.from($("projectManualSelector").querySelectorAll("input[type=checkbox]:checked"))
    .map((input) => input.value);
  const data = await postJson(`/api/projects/${encodeURIComponent(name)}/manuals`, { manual_ids: manualIds });
  state.projectState = data.state;
  renderProjectState(data.state);
}

async function sendChat() {
  const name = activeProjectName();
  const message = $("chatInput").value.trim();
  if (!name || !message) return;
  $("sendChatBtn").disabled = true;
  $("chatInput").value = "";
  appendChatMessage("user", message);
  const assistant = appendChatMessage("assistant", "", { streaming: true });
  try {
    await postEventStream(`/api/projects/${encodeURIComponent(name)}/chat-stream`, { message }, (event) => {
      const data = event.data;
      if (event.type === "delta") {
        if (data.reasoning_content && assistant.reasoningNode) {
          assistant.reasoningNode.textContent += data.reasoning_content;
        }
        if (data.content) {
          assistant.contentNode.textContent += data.content;
        }
        $("chatLog").scrollTop = $("chatLog").scrollHeight;
      } else if (event.type === "done") {
        state.projectState = data.state;
        renderProjectState(data.state);
        $("cacheStats").textContent =
          `cache hit: ${data.cache?.prompt_cache_hit_tokens ?? 0} / miss: ${data.cache?.prompt_cache_miss_tokens ?? 0}`;
      } else if (event.type === "error") {
        throw new Error(data.error || "chat stream failed");
      }
    });
  } catch (error) {
    const messageText = error?.message || String(error);
    assistant.item.classList.add("error");
    assistant.contentNode.textContent = messageText;
    if (assistant.reasoningNode && !assistant.reasoningNode.textContent) {
      assistant.reasoningNode.textContent = "请求未完成 / Request did not complete.";
    }
    $("projectOutput").textContent = messageText;
  } finally {
    $("sendChatBtn").disabled = false;
  }
}

async function parseProject() {
  const name = activeProjectName();
  if (!name) return;
  $("parseProjectBtn").disabled = true;
  $("projectOutput").textContent = "Kimi parsing...";
  try {
    const data = await postJson(`/api/projects/${encodeURIComponent(name)}/parse`);
    state.projectState = data.state;
    renderProjectState(data.state);
    $("projectOutput").textContent = JSON.stringify(data.result, null, 2);
  } finally {
    $("parseProjectBtn").disabled = false;
  }
}

async function generateProject() {
  const name = activeProjectName();
  if (!name) return;
  $("generateProjectBtn").disabled = true;
  $("projectOutput").textContent = "Generating STM32 project...";
  try {
    const data = await postJson(`/api/projects/${encodeURIComponent(name)}/generate`);
    state.projectState = data.state;
    renderProjectState(data.state);
    $("projectOutput").textContent = JSON.stringify(data.result, null, 2);
  } finally {
    $("generateProjectBtn").disabled = false;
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

$("refreshBtn").addEventListener("click", () => refresh().catch(showError));
$("reloadProjectsBtn").addEventListener("click", () => loadProjects(state.activeProject).catch(showError));
$("reloadManualsBtn").addEventListener("click", () => reloadManuals().catch(showError));
$("createProjectBtn").addEventListener("click", () => createProject().catch(showError));
$("saveMetadataBtn").addEventListener("click", () => saveProjectMetadata().catch(showError));
$("uploadForm").addEventListener("submit", (event) => uploadFiles(event).catch(showError));
$("manualUploadForm").addEventListener("submit", (event) => uploadManuals(event).catch(showError));
$("saveProjectManualsBtn").addEventListener("click", () => saveProjectManuals().catch(showError));
$("sendChatBtn").addEventListener("click", () => sendChat().catch(showError));
$("parseProjectBtn").addEventListener("click", () => parseProject().catch(showError));
$("generateProjectBtn").addEventListener("click", () => generateProject().catch(showError));
$("projectSelect").addEventListener("change", (event) => selectProject(event.target.value).catch(showError));
$("chipSearch").addEventListener("input", (event) => {
  state.query = event.target.value.trim();
  renderChips().catch(showError);
});
$("familySelect").addEventListener("change", (event) => {
  state.family = event.target.value;
  renderChips().catch(showError);
});
$("resolveBtn").addEventListener("click", () => resolveChip().catch(showError));
document.querySelectorAll("[data-artifact]").forEach((button) => {
  button.addEventListener("click", () => loadArtifact(button.dataset.artifact).catch(showError));
});

refresh().catch((error) => {
  document.body.innerHTML = `<pre>${escapeHtml(error.stack || error.message)}</pre>`;
});
