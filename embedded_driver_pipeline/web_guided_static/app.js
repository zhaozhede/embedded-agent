const STEPS = [
  {
    id: "NO_PROJECT",
    label: "新建/打开项目",
    title: "先创建一个项目",
    description: "新 WebUI 从项目开始，后续所有资料、需求和代码智能体会话都挂在这个项目下。",
    action: "新建项目",
  },
  {
    id: "BASE_REQUIRED",
    label: "工程基座",
    title: "准备 CubeMX 工程基座",
    description: "默认强推荐上传 CubeMX 生成的 Makefile/CMake 工程压缩包。内置模板只作为没有 CubeMX 工程时的兜底路线。",
    action: "上传 CubeMX 工程",
  },
  {
    id: "MATERIALS_REQUIRED",
    label: "上传资料",
    title: "上传项目资料",
    description: "把原理图、模块手册、通信协议表格、项目说明文档统一交给 embedded-agent，后续解析和需求对话都基于这些资料。",
    action: "上传资料",
  },
  {
    id: "PARSE_REQUIRED",
    label: "解析资料",
    title: "解析硬件与协议资料",
    description: "解析会生成 pin_map.json、hardware_knowledge.md、board_profile.json、协议摘要和资料索引。",
    action: "开始解析",
  },
  {
    id: "HARDWARE_REVIEW_REQUIRED",
    label: "人工核查",
    title: "人工核查解析结果",
    description: "这是硬门禁。必须人工确认解析产物与真实原理图一致，输入 yes 后才能进入需求对话。",
    action: "确认核查",
  },
  {
    id: "REQUIREMENTS_REQUIRED",
    label: "需求对话",
    title: "整理可执行开发计划",
    description: "需求对话只负责澄清功能、整理文件树、模块职责、协议参数和验收标准，不直接生成工程代码。",
    action: "确认需求",
  },
  {
    id: "CODE_AGENT_READY",
    label: "代码智能体",
    title: "打开代码智能体",
    description: "工程代码生成只通过代码智能体完成。页面负责进入工程目录、恢复上下文、提示可运行的 / 命令。",
    action: "打开代码智能体",
  },
  {
    id: "VALIDATION_REQUIRED",
    label: "编译/烧录/调试",
    title: "验证真实工程",
    description: "编译、烧录、串口采集和失败修复由代码智能体在同一会话里完成；这里显示验证结果，并提供辅助终端入口。",
    action: "打开验证终端",
  },
  {
    id: "DONE",
    label: "完成",
    title: "项目流程已完成",
    description: "当前工程已经完成一次从资料准备到代码智能体验证的闭环。可以归档，也可以继续迭代需求。",
    action: "继续迭代需求",
  },
];

const STEP_INDEX = Object.fromEntries(STEPS.map((step, index) => [step.id, index]));
const STORAGE_KEY = "embedded-agent-guided-webui-local-state";
const SELECTED_PROJECT_KEY = "embedded-agent-guided-selected-project";
const BOARD_STATUS_POLL_MS = 8000;
const PREVIEW_TABS = [
  { id: "materials", label: "资料清单", hint: "上传文件" },
  { id: "hardware", label: "硬件摘要", hint: "原理图解析" },
  { id: "pins", label: "引脚映射", hint: "表格视图" },
  { id: "protocol", label: "协议表格", hint: "Excel 摘要" },
  { id: "plan", label: "开发计划", hint: "对话后生成" },
];

const initialState = {
  state: "NO_PROJECT",
  viewState: "NO_PROJECT",
  project: null,
  base: null,
  files: [],
  artifacts: [],
  selectedManualIds: [],
  selectedManuals: [],
  uploadConfirmations: {
    base: { required: false, confirmed: false, items: [], manuals: [] },
    materials: { required: false, confirmed: false, items: [], manuals: [] },
  },
  hardwareVerified: false,
  requirements: null,
  chat: [],
  codeAgent: null,
  validation: null,
  events: [],
  busy: false,
};

let app = loadState();
let activePreviewTab = "hardware";
let selectedProjectName = localStorage.getItem(SELECTED_PROJECT_KEY) || "";
let currentProjects = [];
let currentManuals = [];
let artifactCache = new Map();
let pendingBaseFiles = [];
let pendingMaterialFiles = [];
let pendingManualFiles = [];
let manualProgressTimer = null;
let manualDialogMode = "global";
let uploadConfirmKind = "";
let boardStatusTimer = null;
let requirementsStream = { active: false, assistantIndex: -1 };

const parseProgress = {
  status: "idle",
  title: "资料解析进度",
  subtitle: "等待开始",
  percent: 0,
  events: [],
};

const $ = (id) => document.getElementById(id);

function loadState() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    return saved ? normalizeState({ ...structuredClone(initialState), ...saved, busy: false }) : structuredClone(initialState);
  } catch {
    return structuredClone(initialState);
  }
}

function normalizeState(state) {
  if (!(state.state in STEP_INDEX)) state.state = "NO_PROJECT";
  if (!(state.viewState in STEP_INDEX)) state.viewState = state.state;
  if ((STEP_INDEX[state.viewState] ?? 0) > (STEP_INDEX[state.state] ?? 0)) {
    state.viewState = state.state;
  }
  return state;
}

function saveState() {
  if (!app.backend) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...app, busy: false }));
  }
}

async function loadBackendState() {
  const [projectsPayload, manualsPayload] = await Promise.all([
    getJson("/api/projects"),
    getJson("/api/manuals").catch(() => ({ manuals: [] })),
  ]);
  const projects = Array.isArray(projectsPayload.projects) ? projectsPayload.projects : [];
  currentManuals = Array.isArray(manualsPayload.manuals) ? manualsPayload.manuals : [];
  currentProjects = projects;
  if (!projects.length) {
    app = structuredClone(initialState);
    app.backend = true;
    selectedProjectName = "";
    localStorage.removeItem(SELECTED_PROJECT_KEY);
    return;
  }
  const selected = projects.find((project) => project.project_name === selectedProjectName) || projects[projects.length - 1];
  selectedProjectName = selected.project_name;
  localStorage.setItem(SELECTED_PROJECT_KEY, selectedProjectName);
  const guided = await getJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/guided-state`);
  applyGuidedState(guided);
}

function applyGuidedState(guided) {
  artifactCache = new Map();
  app = normalizeState({
    ...structuredClone(initialState),
    ...guided,
    viewState: guided.viewState || guided.state,
    busy: false,
  });
  app.backend = true;
}

function render() {
  const current = currentStep();
  const index = viewIndex();
  const reachedIndex = progressIndex();
  const percent = Math.round((reachedIndex / (STEPS.length - 1)) * 100);
  const browsingHistory = index < reachedIndex;
  const projectChip = [app.project?.chip, app.project?.package]
    .filter((value) => value && !String(value).startsWith("未设置"))
    .join(" · ");

  $("projectName").textContent = app.project?.name || "未创建项目";
  $("projectChip").textContent = app.project ? (projectChip || "未设置芯片/封装") : "等待选择工程";
  $("projectAvatar").textContent = app.project ? "项" : "未";
  $("progressPercent").textContent = `${percent}%`;
  $("progressBar").style.width = `${percent}%`;
  $("progressBar").parentElement.setAttribute("aria-valuenow", String(percent));

  $("stateEyebrow").textContent = browsingHistory
    ? `查看第 ${index + 1} 步 / ${STEPS.length} · 进度到第 ${reachedIndex + 1} 步`
    : `第 ${index + 1} 步 / ${STEPS.length}`;
  $("stateTitle").textContent = current.title;
  $("stateDescription").textContent = current.description;
  $("stateCode").textContent = browsingHistory ? "历史查看" : app.state === "DONE" ? "流程完成" : "当前步骤";

  const primary = $("primaryActionBtn");
  primary.textContent = primaryActionLabel(current);
  const canRunPrimary = isViewingFrontier() || isCodeAgentReopenAction();
  primary.hidden = !canRunPrimary;
  primary.disabled = app.busy || !canRunPrimary;
  const prevBtn = $("prevStepBtn");
  prevBtn.disabled = app.busy || index === 0;
  prevBtn.title = index === 0 ? "当前已经是第一步" : "查看上一步，不清空产物";
  const nextBtn = $("nextStepBtn");
  nextBtn.hidden = index >= reachedIndex;
  nextBtn.disabled = app.busy || index >= reachedIndex;
  nextBtn.title = index >= reachedIndex ? "后续步骤还未生成" : "查看下一步，不重新执行";
  const resetBtn = $("resetCurrentStepBtn");
  resetBtn.textContent = rollbackActionLabel();
  resetBtn.disabled = app.busy;
  resetBtn.title = resetStepSummary().message;
  const previewBtn = $("openPreviewBtn");
  previewBtn.disabled = !canOpenPreview();
  previewBtn.title = canOpenPreview() ? "打开当前阶段可用预览" : "当前阶段暂无可预览内容";
  $("openManualLibraryBtn").textContent = `手册库 ${currentManuals.length}`;

  renderSteps();
  renderTaskBody();
  renderContext();
  renderEvents();
}

function currentStep() {
  return STEPS[viewIndex()];
}

function viewState() {
  return app.viewState in STEP_INDEX ? app.viewState : app.state;
}

function viewIndex() {
  return STEP_INDEX[viewState()] ?? 0;
}

function progressIndex() {
  return STEP_INDEX[app.state] ?? 0;
}

function isViewingFrontier() {
  return viewState() === app.state;
}

function isViewingCompletedStep() {
  return viewIndex() < progressIndex();
}

function primaryActionLabel(current) {
  if (app.state === "BASE_REQUIRED") {
    if (pendingBaseFiles.length) return "上传工程基座";
    if (needsUploadConfirmation("base")) return "确认工程基座";
  }
  if (app.state === "MATERIALS_REQUIRED") {
    if (pendingMaterialFiles.length) return "上传资料";
    if (needsUploadConfirmation("materials")) return "确认资料齐全";
    if (!app.files.length) return "选择资料";
  }
  if (isCodeAgentReopenAction()) {
    return "重新打开代码智能体";
  }
  return current.action;
}

function isCodeAgentReopenAction() {
  return app.backend && viewState() === "CODE_AGENT_READY" && progressIndex() > STEP_INDEX.CODE_AGENT_READY;
}

function confirmationFor(kind) {
  return app.uploadConfirmations?.[kind] || { required: false, confirmed: false, items: [], manuals: [] };
}

function needsUploadConfirmation(kind) {
  const confirmation = confirmationFor(kind);
  return Boolean(confirmation.required && !confirmation.confirmed && (confirmation.items || []).length);
}

function renderSteps() {
  const currentIndex = progressIndex();
  const selectedIndex = viewIndex();
  $("stepList").innerHTML = STEPS.map((step, index) => {
    const status = index === selectedIndex ? "current" : index < currentIndex ? "done" : "locked";
    const enabled = index <= currentIndex;
    const detail = index === selectedIndex
      ? (index < currentIndex ? "正在查看" : "当前步骤")
      : index < currentIndex
        ? "已完成"
        : "等待前置步骤";
    return `
      <button type="button" class="step-item ${status}" data-step-id="${escapeHtml(step.id)}" ${enabled ? "" : "disabled"}>
        <span class="step-index">${status === "done" ? "✓" : index + 1}</span>
        <div>
          <strong>${escapeHtml(step.label)}</strong>
          <span>${escapeHtml(detail)}</span>
        </div>
      </button>
    `;
  }).join("");
  bindStepNavigation();
}

function bindStepNavigation() {
  $("stepList").querySelectorAll("[data-step-id]").forEach((button) => {
    button.addEventListener("click", () => {
      if (app.busy || button.disabled) return;
      setViewState(button.dataset.stepId);
    });
  });
}

async function setViewState(stepId) {
  if (app.backend) {
    try {
      const payload = await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/guided-view`, { view_state: stepId });
      applyGuidedState(payload.guided);
      render();
    } catch (error) {
      toast(error.message);
    }
    return;
  }
  app.viewState = stepId;
  saveState();
  render();
}

function renderTaskBody() {
  const body = $("taskBody");
  switch (viewState()) {
    case "NO_PROJECT":
      body.innerHTML = renderNoProject();
      bindProjectManagerActions();
      break;
    case "BASE_REQUIRED":
      body.innerHTML = renderBaseRequired();
      bindUploadPickerActions();
      break;
    case "MATERIALS_REQUIRED":
      body.innerHTML = renderMaterialsRequired();
      bindMaterialsActions();
      bindManualActions();
      break;
    case "PARSE_REQUIRED":
      body.innerHTML = renderParseRequired();
      bindParseProgressActions();
      break;
    case "HARDWARE_REVIEW_REQUIRED":
      body.innerHTML = renderHardwareReview();
      bindClickablePreview();
      break;
    case "REQUIREMENTS_REQUIRED":
      body.innerHTML = renderRequirements();
      bindRequirementsActions();
      break;
    case "CODE_AGENT_READY":
      body.innerHTML = renderCodeAgent();
      break;
    case "VALIDATION_REQUIRED":
      body.innerHTML = renderValidation();
      bindValidationActions();
      break;
    case "DONE":
      body.innerHTML = renderDone();
      break;
    default:
      body.innerHTML = "";
  }
}

function renderNoProject() {
  const options = currentProjects.length
    ? currentProjects.map((project) => {
        const name = String(project.project_name || "");
        const selected = name === selectedProjectName ? "selected" : "";
        return `<option value="${escapeHtml(name)}" ${selected}>${escapeHtml(projectLabel(project))}</option>`;
      }).join("")
    : '<option value="">暂无项目</option>';
  const projectRows = currentProjects.length
    ? currentProjects.map((project) => {
        const name = String(project.project_name || "");
        const status = name === selectedProjectName ? "当前打开" : "可打开";
        return `
          <button type="button" class="project-list-item" data-open-project="${escapeHtml(name)}">
            <span>
              <strong>${escapeHtml(name)}</strong>
              <small>${escapeHtml(projectMeta(project))}</small>
            </span>
            <em>${escapeHtml(status)}</em>
          </button>
        `;
      }).join("")
    : emptyState("当前还没有项目。先点击“新建项目”。");
  return `
    <div class="project-manager">
      <div class="project-manager-head">
        <div>
          <strong>新建 / 打开项目</strong>
          <span>工程切换、创建和删除都在这里完成。切换项目后，页面会读取该工程自己的状态机、资料和预览产物。</span>
        </div>
      </div>
      <div class="project-manager-controls">
        <select id="projectManagerSelect" ${currentProjects.length ? "" : "disabled"}>
          ${options}
        </select>
        <button id="projectOpenBtn" type="button" class="primary-action" ${currentProjects.length ? "" : "disabled"}>打开项目</button>
        <button id="projectCreateBtn" type="button" class="small-action">新建项目</button>
        <button id="projectDeleteBtn" type="button" class="danger-action" ${currentProjects.length ? "" : "disabled"}>删除项目</button>
      </div>
      <div class="project-list">
        ${projectRows}
      </div>
    </div>
    <div class="task-grid">
      <article class="info-card">
        <strong>打开项目后按步骤走</strong>
        <span>选择工程后，左侧状态机会显示它当前走到哪一步；已完成步骤可以回看，当前步骤可以继续执行。</span>
      </article>
      <article class="info-card">
        <strong>默认路线</strong>
        <span>CubeMX 工程优先，内置模板兜底；人工核查是硬门禁；代码生成只通过代码智能体。</span>
      </article>
    </div>
  `;
}

function projectLabel(project) {
  const name = String(project.project_name || "");
  const chip = String(project.target_chip || project.chip || "");
  return chip ? `${name} · ${chip}` : name;
}

function projectMeta(project) {
  const fileCount = Number(project.file_count);
  const parts = [
    project.target_chip || project.chip || "",
    project.target_package || project.package || "",
    project.template_status ? `模板：${project.template_status}` : "",
    Number.isFinite(fileCount) ? `资料：${fileCount}` : "",
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "未设置芯片/封装";
}

function bindProjectManagerActions() {
  const select = $("projectManagerSelect");
  $("projectOpenBtn")?.addEventListener("click", () => {
    openBackendProject(select?.value || "").catch((error) => toast(error.message));
  });
  $("projectCreateBtn")?.addEventListener("click", () => {
    createBackendProject().catch((error) => toast(error.message));
  });
  $("projectDeleteBtn")?.addEventListener("click", () => {
    deleteBackendProject(select?.value || "").catch((error) => toast(error.message));
  });
  document.querySelectorAll("[data-open-project]").forEach((button) => {
    button.addEventListener("click", () => {
      openBackendProject(button.dataset.openProject || "").catch((error) => toast(error.message));
    });
  });
}

function renderBaseRequired() {
  const baseConfirmation = confirmationFor("base");
  const baseRows = (baseConfirmation.items || []).map((item) => [
    item.path || "-",
    baseConfirmation.confirmed ? "已确认" : "待人工确认",
  ]);
  return `
    <div class="upload-card">
      <strong>推荐上传内容</strong>
      <span>CubeMX 中选择 Makefile 或 CMake 生成工程，然后把整个工程文件夹压缩上传。压缩包应包含 .ioc、Makefile/CMakeLists.txt、Core、Drivers、启动文件和链接脚本。</span>
      ${isViewingFrontier() ? renderPendingUploadPicker("base", pendingBaseFiles, {
        button: "选择工程包",
        empty: "未选择 CubeMX 工程压缩包",
        accept: ".zip,.7z,.tar,.gz,.tgz,.bz2,.xz",
      }) : ""}
    </div>
    ${app.base ? `
      <div class="file-list">
        ${baseRows.length ? fileRows(baseRows) : `<div class="file-row"><code>${escapeHtml(baseSummary())}</code><span>${baseConfirmation.confirmed ? "已确认" : "待人工确认"}</span></div>`}
      </div>
    ` : ""}
    <div class="task-grid">
      <article class="info-card">
        <strong>为什么先要工程基座</strong>
        <span>CubeMX 负责芯片、时钟、外设、DMA、NVIC 和链接脚本基线，代码智能体只做 overlay 增量开发，后续重新生成 CubeMX 工程时冲突更少。</span>
      </article>
      <article class="info-card">
        <strong>兜底路线</strong>
        <span>如果没有 CubeMX 工程，可以走内置模板，但页面会标记为兜底模式，并提示真实开发建议补上传 CubeMX 工程。</span>
      </article>
    </div>
  `;
}

function renderMaterialsRequired() {
  const materialsConfirmation = confirmationFor("materials");
  const suffix = materialsConfirmation.confirmed || isViewingCompletedStep() ? "已确认" : "待人工确认";
  const rows = app.files.map((path) => [path, suffix]);
  return `
    <div class="manual-section compact">
      <div class="manual-section-head">
        <div>
          <strong>项目资料</strong>
          <span>上传当前项目自己的资料，例如原理图、Excel 通信协议、接线说明或项目说明。</span>
        </div>
        ${isViewingFrontier() ? '<button id="openProjectMaterialsPickerBtn" type="button" class="small-action">选择资料</button>' : ""}
      </div>
      <div class="file-list">
        ${rows.length ? fileRows(rows) : emptyState("当前工程还没有上传项目资料。")}
      </div>
    </div>
    ${renderProjectManualPicker()}
  `;
}

function bindMaterialsActions() {
  $("openProjectMaterialsPickerBtn")?.addEventListener("click", openMaterialsDialog);
}

function renderMaterialsDialog() {
  $("materialsDialogUpload").innerHTML = renderPendingUploadPicker("materials", pendingMaterialFiles, {
    button: "添加资料",
    empty: "未选择待上传资料",
    accept: "",
  });
  $("materialsDialogUploadBtn").disabled = !pendingMaterialFiles.length;
  $("materialsDialogList").innerHTML = app.files.length
    ? app.files.map((path) => `
      <div class="manual-row">
        <label class="manual-choice material-choice">
          <span>
            <strong>${escapeHtml(path)}</strong>
            <small>当前项目资料</small>
          </span>
        </label>
        <div class="manual-row-actions">
          <button type="button" class="small-action danger-text" data-delete-material="${escapeHtml(path)}">删除</button>
        </div>
      </div>
    `).join("")
    : emptyState("当前项目还没有上传资料。只能上传本地资料，不能从其他项目选择。");
  bindUploadPickerActions();
  bindMaterialDialogActions();
}

function bindMaterialDialogActions() {
  document.querySelectorAll("[data-delete-material]").forEach((button) => {
    button.addEventListener("click", () => {
      deleteBackendMaterial(button.dataset.deleteMaterial || "").catch((error) => toast(error.message));
    });
  });
}

function openMaterialsDialog() {
  renderMaterialsDialog();
  const dialog = $("materialsDialog");
  if (dialog && !dialog.open) dialog.showModal();
}

function closeMaterialsDialog() {
  $("materialsDialog")?.close();
}

function renderProjectManualPicker() {
  const selectedManuals = currentManuals.filter((manual) => (app.selectedManualIds || []).includes(manual.manual_id));
  return `
    <div class="manual-section compact">
      <div class="manual-section-head">
        <div>
          <strong>项目引用手册</strong>
          <span>手册用于补充模块知识；未上传当前项目资料时，只选择手册不会进入下一步。</span>
        </div>
        ${isViewingFrontier() ? '<button id="openProjectManualPickerBtn" type="button" class="small-action">选择手册</button>' : ""}
      </div>
      ${selectedManuals.length ? `
        <div class="selected-manual-list">
          ${selectedManuals.map((manual) => `
            <span class="selected-manual-chip">${escapeHtml(manual.filename || manual.manual_id)} · ${escapeHtml(manualStatusLabel(manual.status || "uploaded"))}</span>
          `).join("")}
        </div>
      ` : emptyState("当前工程还没有选择项目手册。")}
    </div>
  `;
}

function renderManualDialog() {
  const selected = new Set(app.selectedManualIds || []);
  const manualRows = currentManuals.length
    ? currentManuals.map((manual) => {
        const status = manual.status || "uploaded";
        const isParsed = status === "parsed" || status === "partial";
        const canParse = status === "uploaded" || status === "failed";
        const checked = selected.has(manual.manual_id) ? "checked" : "";
        const chunks = manual.chunk_count ?? "-";
        const bytes = manual.bytes ? formatBytes(manual.bytes) : "-";
        return `
          <div class="manual-row">
            <label class="manual-choice">
              ${manualDialogMode === "project" ? `<input type="checkbox" value="${escapeHtml(manual.manual_id)}" ${checked} />` : ""}
              <span>
                <strong>${escapeHtml(manual.filename || manual.manual_id)}</strong>
                <small>${escapeHtml(manualStatusLabel(status))} · chunks: ${escapeHtml(chunks)} · ${escapeHtml(bytes)}</small>
              </span>
            </label>
            <div class="manual-row-actions">
              ${canParse ? `<button type="button" class="small-action" data-parse-manual="${escapeHtml(manual.manual_id)}">${status === "failed" ? "重新解析" : "解析"}</button>` : ""}
              ${isParsed ? `<button type="button" class="small-action" data-view-manual="${escapeHtml(manual.manual_id)}">查看</button>` : ""}
              <button type="button" class="small-action danger-text" data-delete-manual="${escapeHtml(manual.manual_id)}">删除</button>
            </div>
          </div>
        `;
      }).join("")
    : emptyState("手册库暂无 PDF。可以在上方上传手册；保存到当前工程后，解析资料时会自动解析未解析手册。");
  $("manualDialogTitle").textContent = manualDialogMode === "project" ? "选择项目手册" : "全局手册库";
  $("manualDialogSubtitle").textContent = manualDialogMode === "project"
    ? "从已有手册库勾选，也可以上传新 PDF；未解析手册会在项目解析时自动解析。"
    : "无论从顶部还是项目内上传，都会进入同一个全局手册库。";
  $("manualDialogUpload").innerHTML = renderPendingUploadPicker("manuals", pendingManualFiles, {
    button: "选择手册",
    empty: "未选择手册 PDF",
    accept: ".pdf",
  });
  $("manualDialogSaveBtn").hidden = manualDialogMode !== "project";
  $("manualDialogList").innerHTML = manualRows;
  bindUploadPickerActions();
  bindManualActions();
}

function renderPendingUploadPicker(kind, files, options) {
  const total = files.reduce((sum, file) => sum + Number(file.size || 0), 0);
  const accept = options.accept ? `accept="${escapeHtml(options.accept)}"` : "";
  return `
    <div class="compact-file-upload" data-upload-kind="${escapeHtml(kind)}">
      <input id="${escapeHtml(kind)}UploadInput" class="hidden-file-input" type="file" multiple ${accept} />
      <label class="compact-upload-button" for="${escapeHtml(kind)}UploadInput">
        <span class="upload-icon">＋</span>
        <strong>${escapeHtml(options.button)}</strong>
      </label>
      <div class="upload-selection" id="${escapeHtml(kind)}UploadSelection">
        ${files.length ? `
          <div class="pending-upload-summary">${files.length} 个待上传文件 · ${escapeHtml(formatBytes(total))}</div>
          <div class="pending-upload-list">
            ${files.map((file, index) => `
              <div class="pending-upload-card" title="${escapeHtml(file.name)}">
                <strong>${escapeHtml(file.name)}</strong>
                <small>${escapeHtml(formatBytes(file.size || 0))}</small>
                <button
                  class="pending-upload-remove"
                  type="button"
                  data-remove-upload-kind="${escapeHtml(kind)}"
                  data-remove-upload-index="${index}"
                  aria-label="移除 ${escapeHtml(file.name)}"
                >×</button>
              </div>
            `).join("")}
          </div>
        ` : `<span class="upload-empty">${escapeHtml(options.empty)}</span>`}
      </div>
    </div>
  `;
}

function bindUploadPickerActions() {
  document.querySelectorAll("[data-upload-kind]").forEach((node) => {
    const kind = node.dataset.uploadKind || "";
    const input = node.querySelector("input[type='file']");
    input?.addEventListener("change", () => {
      addPendingUploadFiles(kind, input.files);
      input.value = "";
    });
  });
  document.querySelectorAll("[data-remove-upload-kind]").forEach((button) => {
    button.addEventListener("click", () => {
      removePendingUploadFile(button.dataset.removeUploadKind || "", Number(button.dataset.removeUploadIndex));
    });
  });
}

function addPendingUploadFiles(kind, fileList) {
  const target = pendingUploadList(kind);
  if (!target) return;
  const seen = new Set(target.map(uploadFileKey));
  for (const file of Array.from(fileList || [])) {
    const key = uploadFileKey(file);
    if (seen.has(key)) continue;
    target.push(file);
    seen.add(key);
  }
  if (kind === "manuals" && $("manualLibraryDialog")?.open) {
    renderManualDialog();
  } else if (kind === "materials" && $("materialsDialog")?.open) {
    renderMaterialsDialog();
  } else {
    render();
  }
}

function removePendingUploadFile(kind, index) {
  const target = pendingUploadList(kind);
  if (!target || !Number.isInteger(index) || index < 0) return;
  target.splice(index, 1);
  if (kind === "manuals" && $("manualLibraryDialog")?.open) {
    renderManualDialog();
  } else if (kind === "materials" && $("materialsDialog")?.open) {
    renderMaterialsDialog();
  } else {
    render();
  }
}

function pendingUploadList(kind) {
  if (kind === "base") return pendingBaseFiles;
  if (kind === "materials") return pendingMaterialFiles;
  if (kind === "manuals") return pendingManualFiles;
  return null;
}

function uploadFileKey(file) {
  return [file.name, file.size, file.lastModified].join(":");
}

function bindManualActions() {
  $("openProjectManualPickerBtn")?.addEventListener("click", () => {
    openManualLibraryDialog("project");
  });
  $("manualDialogUploadBtn")?.addEventListener("click", () => {
    uploadBackendManuals(pendingManualFiles).catch((error) => toast(error.message));
  });
  $("manualDialogSaveBtn")?.addEventListener("click", () => {
    saveProjectManualSelection().catch((error) => toast(error.message));
  });
  document.querySelectorAll("[data-parse-manual]").forEach((button) => {
    button.addEventListener("click", () => {
      parseManual(button.dataset.parseManual || "").catch((error) => toast(error.message));
    });
  });
  document.querySelectorAll("[data-view-manual]").forEach((button) => {
    button.addEventListener("click", () => {
      window.open(`/api/manuals/${encodeURIComponent(button.dataset.viewManual || "")}/html`, "_blank");
    });
  });
  document.querySelectorAll("[data-delete-manual]").forEach((button) => {
    button.addEventListener("click", () => {
      deleteManual(button.dataset.deleteManual || "").catch((error) => toast(error.message));
    });
  });
}

function openManualLibraryDialog(mode = "global") {
  manualDialogMode = mode;
  renderManualDialog();
  const dialog = $("manualLibraryDialog");
  if (dialog && !dialog.open) dialog.showModal();
}

function closeManualLibraryDialog() {
  $("manualLibraryDialog")?.close();
}

function renderParseRequired() {
  const rows = app.artifacts.map((path) => [path, artifactNote(path)]);
  const hasParseEvents = parseProgress.events.length > 0;
  return `
    <div class="preview-card">
      <strong>解析会生成这些上下文</strong>
      <span>这些文件是代码智能体的事实来源，用户后续只需要确认它们是否和真实硬件一致。</span>
      <div class="inline-actions">
        ${isViewingFrontier() ? `<button id="startParseInlineBtn" type="button" class="primary-action compact-primary" ${app.busy ? "disabled" : ""}>开始解析</button>` : ""}
        <button id="openParseProgressBtn" type="button" class="small-action">${hasParseEvents ? "查看解析进度" : "打开解析窗口"}</button>
      </div>
    </div>
    ${hasParseEvents ? `
      <div class="parse-inline-status">
        <strong>${escapeHtml(parseProgress.title)}</strong>
        <span>${escapeHtml(parseProgress.subtitle)}</span>
        <em>${escapeHtml(parseProgress.status)}</em>
      </div>
    ` : ""}
    <div class="artifact-list">
      ${rows.length ? fileRows(rows) : emptyState("当前工程还没有解析产物。点击“开始解析”后会读取当前工程资料并生成。")}
    </div>
  `;
}

function bindParseProgressActions() {
  $("startParseInlineBtn")?.addEventListener("click", primaryAction);
  $("openParseProgressBtn")?.addEventListener("click", openParseProgressDialog);
}

function renderHardwareReview() {
  return `
    <div class="preview-card clickable-preview" data-open-preview="hardware" role="button" tabindex="0">
      <strong>人工核查是硬门禁</strong>
      <span>请人工核对原理图和以下解析产物。未输入 yes 之前，需求对话入口不可用。</span>
      <span class="clickable-preview-hint">点击这里打开大预览</span>
    </div>
    <div class="task-grid">
      <article class="info-card">
        <strong>需要确认</strong>
        <span>芯片型号、封装、供电、复位、BOOT、SWD、调试串口、业务串口、I2C/SPI、DMA/NVIC、模块电平和引脚极性。</span>
      </article>
      <article class="info-card clickable-preview" data-open-preview="pins" role="button" tabindex="0">
        <strong>建议先看大预览</strong>
        <span>核查引脚、协议、CubeMX 外设和解析产物后，再点击下方“确认核查”。</span>
        <span class="clickable-preview-hint">打开引脚表</span>
      </article>
    </div>
    <div class="artifact-list clickable-preview" data-open-preview="hardware" role="button" tabindex="0">
      ${app.artifacts.length ? fileRows(app.artifacts.map((path) => [path, "点击整块区域可预览"])) : emptyState("当前工程没有可核查的解析产物。")}
    </div>
  `;
}

function renderRequirements() {
  const ready = Boolean(app.requirements?.ready);
  const confirmed = Boolean(app.requirements?.confirmed);
  const missing = app.requirements?.missing || [];
  const chatRows = renderRequirementChatMessages();
  return `
    <div class="chat-card">
      <strong>需求对话</strong>
      <div id="requirementsChatLog" class="requirements-chat-log">
        ${chatRows || emptyState("还没有需求对话。先在下面输入本项目要实现的功能。")}
      </div>
      <textarea id="requirementsInput" class="chat-input" ${isViewingFrontier() ? "" : "readonly"} placeholder="描述这个工程需要实现的功能、输入输出、通信协议、验收标准。可以多轮补充，确认前不会进入代码智能体。"></textarea>
      <div class="requirements-actions">
        ${isViewingFrontier() ? `<button id="sendRequirementsMessageBtn" type="button" class="primary-action compact-primary" ${app.busy ? "disabled" : ""}>发送消息</button>` : ""}
        <span>${ready ? "开发计划草稿已生成；确认无误后点击底部“确认需求”。" : "AI 会根据对话整理 requirements.md 草稿，不会直接生成代码。"}</span>
      </div>
      ${ready ? `
        <div class="requirements-status ${confirmed ? "confirmed" : "ready"}">
          <strong>${confirmed ? "需求已确认" : "等待确认需求"}</strong>
          <span>${confirmed ? "可以进入代码智能体。" : "请打开预览核对 requirements.md，确认无误后再进入下一步。"}</span>
        </div>
      ` : missing.length ? `
        <div class="requirements-status missing">
          <strong>需求还不完整</strong>
          <span>${escapeHtml(missing.join("；"))}</span>
        </div>
      ` : ""}
    </div>
    <div class="preview-card">
      <strong>即将生成的开发计划包含</strong>
      <span>项目目标、硬件事实、接口协议参数、生成文件树、模块职责、验收标准、待确认问题。</span>
    </div>
  `;
}

function renderRequirementChatMessages() {
  const messages = Array.isArray(app.chat) ? app.chat : [];
  return messages.map((message) => {
    const role = message.role === "assistant" ? "assistant" : "user";
    const title = role === "assistant" ? "AI" : "我";
    const content = String(message.content || "");
    const reasoning = String(message.reasoning_content || "");
    const isPending = Boolean(message.pending || message.streaming);
    const isError = Boolean(message.error);
    return `
      <div class="requirements-message ${role} ${isPending ? "streaming" : ""} ${isError ? "error" : ""}">
        <div class="requirements-message-head">
          <strong>${escapeHtml(title)}</strong>
          <span>${escapeHtml(message.time || (isPending ? "进行中" : ""))}</span>
        </div>
        ${content ? `<div class="requirements-message-content">${formatChatText(content)}</div>` : ""}
        ${reasoning ? `<div class="requirements-message-reasoning">${formatChatText(reasoning)}</div>` : ""}
        ${!content && !reasoning && isPending ? `<div class="requirements-message-content muted">正在读取项目资料并整理需求...</div>` : ""}
      </div>
    `;
  }).join("");
}

function bindRequirementsActions() {
  $("sendRequirementsMessageBtn")?.addEventListener("click", sendRequirementsFromCard);
}

function renderCodeAgent() {
  const projectDir = app.codeAgent?.generated_project_dir || `user_file/${selectedProjectName || "<工程名>"}/output/stm32_project`;
  return `
    <div class="terminal-card">
      <strong>代码智能体启动信息</strong>
      <span>会打开系统默认终端，进入 STM32 工程目录并恢复本工程代码智能体会话。即使后续步骤已完成，也可以回到这里重新打开。</span>
      <pre class="terminal">$ cd ${escapeHtml(projectDir)}

进入 TUI 后运行：
/embedded-stm32-generate</pre>
    </div>
    <div class="info-card">
      <strong>生成、烧录、串口验证在同一会话里闭环</strong>
      <span>代码智能体会调用 embedded-agent 工具完成构建、质量检查、make flash、复位后串口采集和失败后的最小修复。</span>
    </div>
  `;
}

function renderValidation() {
  const validationRows = validationStatusRows(app.validation);
  return `
    <div class="terminal-card">
      <strong>验证终端</strong>
      <span>自动验证优先在代码智能体里完成。这里保留辅助终端，用于手动查看 make help、make flash、make monitor。</span>
      <pre class="terminal">$ cd ${escapeHtml(`user_file/${selectedProjectName || "<工程名>"}/output/stm32_project`)}
$ make help</pre>
      <div class="inline-actions">
        <button id="openValidationTerminalBtn" type="button" class="primary-action compact-primary" ${app.busy || !selectedProjectName ? "disabled" : ""}>打开验证终端</button>
      </div>
    </div>
    <div class="info-card">
      <strong>当前验证状态</strong>
      <span>${validationRows.length ? validationRows.map((row) => `${escapeHtml(row.label)}：${escapeHtml(row.status)}`).join("；") : "当前工程还没有验证报告。"}</span>
    </div>
  `;
}

function bindValidationActions() {
  $("openValidationTerminalBtn")?.addEventListener("click", openValidationTerminal);
}

function validationStatusRows(validation) {
  if (!validation) return [];
  const labels = {
    build: "编译",
    static_quality: "质量检查",
    flash: "烧录",
    serial_debug: "串口采集",
    runtime_log_gate: "运行日志",
    verify: "验证脚本",
  };
  return ["build", "static_quality", "flash", "serial_debug", "runtime_log_gate", "verify"]
    .filter((key) => Object.prototype.hasOwnProperty.call(validation, key))
    .map((key) => ({
      key,
      label: labels[key] || key,
      status: validation[key] ? "通过或已有报告" : "未通过/未验证",
    }));
}

function renderDone() {
  return `
    <div class="task-grid">
      <article class="info-card">
        <strong>流程闭环完成</strong>
        <span>资料、人工核查、开发计划、代码智能体、编译烧录验证都已走通。</span>
      </article>
      <article class="info-card">
        <strong>下一轮迭代</strong>
        <span>用户可以继续补充需求，或替换 CubeMX 基座后保留 overlay 模块继续开发。</span>
      </article>
    </div>
  `;
}

function fileRows(rows) {
  return rows.map(([name, note]) => `
    <div class="file-row">
      <code>${escapeHtml(name)}</code>
      <span>${escapeHtml(note)}</span>
    </div>
  `).join("");
}

function emptyState(message) {
  return `<div class="empty-state">${escapeHtml(message)}</div>`;
}

function artifactNote(path) {
  if (path.includes("pin_map")) return "引脚、外设和信号映射";
  if (path.includes("hardware_knowledge")) return "硬件连接和风险摘要";
  if (path.includes("board_profile")) return "板级画像和人工核查基线";
  if (path.includes("cubemx_ioc")) return "CubeMX 外设、DMA、NVIC 摘要";
  if (path.includes("manifest")) return "CubeMX 工程文件清单";
  if (path.includes("module_knowledge")) return "模块手册和资料索引";
  if (path.includes("protocol")) return "Excel 协议表格解析摘要";
  return "解析产物";
}

function renderContext() {
  const rows = [
    ["项目", app.project?.name || "未创建"],
    ["工程基座", app.base ? `${app.base.type} · ${app.base.toolchain}` : "未准备"],
    ["资料", `${app.files.length} 个`],
    ["引用手册", `${(app.selectedManualIds || []).length} 本`],
    ["解析产物", `${app.artifacts.length} 个`],
    ["人工核查", app.hardwareVerified ? "已确认" : "未确认"],
    ["代码智能体", app.codeAgent ? "已准备" : "未打开"],
  ];
  if (app.requirements) rows.splice(5, 0, ["开发计划", "已生成"]);
  $("contextList").innerHTML = rows.map(([key, value]) => `
    <div class="context-row">
      <span>${escapeHtml(key)}</span>
      <code>${escapeHtml(value)}</code>
    </div>
  `).join("");
}

function renderEvents() {
  $("eventCount").textContent = `${app.events.length} 条`;
  $("eventLog").innerHTML = app.events.slice().reverse().map((event) => `
    <div class="event-item">
      <time>${escapeHtml(event.time)}</time>
      <strong>${escapeHtml(event.title)}</strong>
      <span>${escapeHtml(event.detail)}</span>
    </div>
  `).join("") || `<div class="event-item"><span>暂无事件</span></div>`;
}

function resetParseProgress(title, subtitle) {
  parseProgress.status = "running";
  parseProgress.title = title;
  parseProgress.subtitle = subtitle;
  parseProgress.percent = 3;
  parseProgress.events = [];
  renderParseProgressDialog();
}

function clearParseProgress() {
  parseProgress.status = "idle";
  parseProgress.title = "资料解析进度";
  parseProgress.subtitle = "等待开始";
  parseProgress.percent = 0;
  parseProgress.events = [];
  renderParseProgressDialog();
}

function openParseProgressDialog() {
  renderParseProgressDialog();
  const dialog = $("parseProgressDialog");
  if (dialog && !dialog.open) dialog.showModal();
}

function closeParseProgressDialog() {
  $("parseProgressDialog")?.close();
}

function appendParseProgress(type, title, detail = "") {
  if (type === "heartbeat") return;
  parseProgress.events.push({
    type,
    title,
    detail,
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
  });
  parseProgress.events = parseProgress.events.slice(-160);
  renderParseProgressDialog();
  renderParseProgressInline();
}

function renderParseProgressInline() {
  if (viewState() !== "PARSE_REQUIRED") return;
  const body = $("taskBody");
  if (!body) return;
  body.innerHTML = renderParseRequired();
  bindParseProgressActions();
}

function renderParseProgressDialog() {
  const subtitle = $("parseProgressSubtitle");
  const summary = $("parseProgressSummary");
  const log = $("parseProgressLog");
  const bar = $("parseProgressBar");
  if (!subtitle || !summary || !log || !bar) return;
  subtitle.textContent = parseProgress.subtitle;
  summary.innerHTML = `
    <div><strong>${escapeHtml(parseProgress.status)}</strong><span>状态</span></div>
    <div><strong>${escapeHtml(`${Math.round(parseProgress.percent)}%`)}</strong><span>进度</span></div>
    <div><strong>${escapeHtml(String(parseProgress.events.length))}</strong><span>事件</span></div>
  `;
  bar.style.width = `${Math.max(0, Math.min(100, parseProgress.percent))}%`;
  bar.className = `parse-progress-bar status-${escapeHtml(parseProgress.status)}`;
  const shouldStickToBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 80;
  log.innerHTML = parseProgress.events.length
    ? parseProgress.events.map((event) => `
      <div class="parse-progress-line type-${escapeHtml(event.type)}">
        <time>${escapeHtml(event.time)}</time>
        <span class="parse-progress-line-title">${escapeHtml(event.title)}</span>
        <span class="parse-progress-line-detail">${escapeHtml(event.detail || event.type)}</span>
      </div>
    `).join("")
    : emptyState("暂无解析事件。");
  if (shouldStickToBottom) {
    log.scrollTop = log.scrollHeight;
  }
}

async function primaryAction() {
  if (app.busy) return;
  if (isCodeAgentReopenAction()) {
    app.busy = true;
    render();
    try {
      await openBackendCodeAgentTerminal();
    } catch (error) {
      toast(error.message || String(error));
    } finally {
      app.busy = false;
      render();
    }
    return;
  }
  if (!isViewingFrontier()) return;
  if (app.state === "DONE") {
    openIterationConfirmDialog();
    return;
  }
  if (app.state === "HARDWARE_REVIEW_REQUIRED") {
    openReviewConfirmDialog();
    return;
  }
  if (app.backend && app.state === "BASE_REQUIRED" && needsUploadConfirmation("base")) {
    openUploadConfirmDialog("base");
    return;
  }
  if (app.backend && app.state === "MATERIALS_REQUIRED" && needsUploadConfirmation("materials")) {
    openUploadConfirmDialog("materials");
    return;
  }
  if (app.backend && app.state === "MATERIALS_REQUIRED" && !pendingMaterialFiles.length && !app.files.length) {
    openMaterialsDialog();
    return;
  }
  const actionData = app.backend ? collectBackendActionData() : {};
  app.busy = true;
  render();
  try {
    if (app.backend) {
      await runBackendPrimaryAction(actionData);
    } else {
      toast("后端不可用，不能执行工程流程");
    }
  } catch (error) {
    if (app.state === "PARSE_REQUIRED") {
      parseProgress.status = "failed";
      parseProgress.subtitle = "解析失败";
      appendParseProgress("error", "解析失败", error.message || String(error));
    }
    toast(error.message || String(error));
  } finally {
    app.busy = false;
    if (!app.backend) saveState();
    render();
  }
}

function collectBackendActionData() {
  return {
    baseFiles: pendingBaseFiles.slice(),
    materialFiles: pendingMaterialFiles.slice(),
    requirementsMessage: $("requirementsInput")?.value?.trim() || "",
  };
}

async function runBackendPrimaryAction(actionData) {
  switch (app.state) {
    case "NO_PROJECT":
      await createBackendProject();
      return;
    case "BASE_REQUIRED":
      await uploadBackendBase(actionData.baseFiles);
      return;
    case "MATERIALS_REQUIRED":
      await uploadBackendMaterials(actionData.materialFiles);
      return;
    case "PARSE_REQUIRED":
      await runBackendParseStream();
      return;
    case "REQUIREMENTS_REQUIRED":
      await confirmBackendRequirements();
      return;
    case "CODE_AGENT_READY":
      await openBackendCodeAgentTerminal();
      return;
    case "VALIDATION_REQUIRED":
      await openValidationTerminal(false);
      return;
    default:
      await loadBackendState();
  }
}

async function openValidationTerminal(manageBusy = true) {
  if (manageBusy && app.busy) return;
  if (!selectedProjectName) {
    toast("请先打开一个项目");
    return;
  }
  if (manageBusy) {
    app.busy = true;
    render();
  }
  try {
    const payload = await postJsonWithTimeout(`/api/projects/${encodeURIComponent(selectedProjectName)}/validation-terminal`, {}, 6000);
    handleTerminalLaunchResult(payload.result, "验证终端");
    await loadBackendState();
  } finally {
    if (manageBusy) {
      app.busy = false;
      render();
    }
  }
}

async function openBackendCodeAgentTerminal() {
  const payload = await postJsonWithTimeout(`/api/projects/${encodeURIComponent(selectedProjectName)}/opencode-terminal`, {}, 6000);
  handleTerminalLaunchResult(payload.result, "代码智能体终端");
  await loadBackendState();
}

function handleTerminalLaunchResult(result, title) {
  if (!result) return;
  const status = result.status || "";
  if (status === "opened" || status === "requested") {
    const fallback = result.manual_command ? `；若没有弹出窗口，手动执行：${result.manual_command}` : "";
    toast(`${title}已请求打开${fallback}`, fallback ? 9000 : 2200);
    return;
  }
  const manual = result.manual_command ? ` 手动执行：${result.manual_command}` : "";
  const message = result.message || `${title}未能自动打开。`;
  toast(`${message}${manual}`, 9000);
}

async function confirmBackendRequirements() {
  if (!app.requirements?.ready) {
    toast("需求草稿还不完整，请先在需求对话中发送消息并整理 requirements.md");
    return;
  }
  await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/requirements-confirm`, { confirm: "yes" });
  await loadBackendState();
}

async function createBackendProject() {
  const fallback = `stm32_project_${new Date().toISOString().slice(0, 19).replaceAll(/[-:T]/g, "")}`;
  const name = window.prompt("请输入项目名称", fallback);
  if (!name || !name.trim()) {
    toast("已取消创建项目");
    return;
  }
  const payload = await postJson("/api/projects", { project_name: name.trim() });
  selectedProjectName = payload.project?.project_name || name.trim();
  localStorage.setItem(SELECTED_PROJECT_KEY, selectedProjectName);
  await loadBackendState();
}

async function openBackendProject(name) {
  const projectName = String(name || "").trim();
  if (!projectName) {
    toast("请先选择要打开的项目");
    return;
  }
  selectedProjectName = projectName;
  localStorage.setItem(SELECTED_PROJECT_KEY, selectedProjectName);
  clearPendingUploads();
  await loadBackendState();
  render();
}

async function deleteBackendProject(name) {
  const projectName = String(name || "").trim();
  if (!projectName) {
    toast("请先选择要删除的项目");
    return;
  }
  const confirmText = window.prompt(`确定删除项目「${projectName}」吗？这会删除该项目目录下的资料、解析产物、需求对话和工程文件。请输入 yes 确认。`);
  if (confirmText?.trim().toLowerCase() !== "yes") {
    toast("已取消删除项目");
    return;
  }
  const payload = await deleteJson(`/api/projects/${encodeURIComponent(projectName)}`);
  const projects = Array.isArray(payload.projects) ? payload.projects : [];
  if (selectedProjectName === projectName) {
    selectedProjectName = projects.at(-1)?.project_name || "";
    if (selectedProjectName) {
      localStorage.setItem(SELECTED_PROJECT_KEY, selectedProjectName);
    } else {
      localStorage.removeItem(SELECTED_PROJECT_KEY);
    }
  }
  await loadBackendState();
  render();
  toast(`已删除项目：${projectName}`);
}

function clearPendingUploads() {
  pendingBaseFiles = [];
  pendingMaterialFiles = [];
  pendingManualFiles = [];
}

async function uploadBackendBase(files) {
  if (!files.length) {
    toast("请先选择 CubeMX 工程压缩包");
    return;
  }
  const form = new FormData();
  files.forEach((file) => form.append("file", file, file.name));
  await postForm(`/api/projects/${encodeURIComponent(selectedProjectName)}/cubemx-project`, form);
  pendingBaseFiles = [];
  await loadBackendState();
}

async function uploadBackendMaterials(files) {
  if (!files.length) {
    toast("请先选择项目资料");
    return;
  }
  const form = new FormData();
  files.forEach((file) => form.append("file", file, file.name));
  await postForm(`/api/projects/${encodeURIComponent(selectedProjectName)}/files`, form);
  pendingMaterialFiles = [];
  await loadBackendState();
  render();
  if ($("materialsDialog")?.open) renderMaterialsDialog();
  toast(`已上传 ${files.length} 个项目资料`);
}

async function deleteBackendMaterial(path) {
  if (!path) return;
  const confirmText = window.prompt(`确定删除项目资料「${path}」吗？这只会删除当前项目 uploads/ 下的资料文件。请输入 yes 确认。`);
  if (confirmText?.trim().toLowerCase() !== "yes") {
    toast("已取消删除资料");
    return;
  }
  const payload = await deleteJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/files?path=${encodeURIComponent(path)}`);
  if (payload.guided) {
    applyGuidedState(payload.guided);
  } else {
    await loadBackendState();
  }
  if ($("materialsDialog")?.open) renderMaterialsDialog();
  render();
  toast(`已删除资料：${path}`);
}

function openUploadConfirmDialog(kind) {
  uploadConfirmKind = kind;
  const confirmation = confirmationFor(kind);
  const title = confirmation.title || (kind === "base" ? "确认工程基座" : "确认项目资料");
  const subtitle = kind === "base" ? "确认后进入上传资料步骤" : "确认后进入解析资料步骤";
  $("uploadConfirmTitle").textContent = title;
  $("uploadConfirmSubtitle").textContent = subtitle;
  $("uploadConfirmMessage").textContent = confirmation.message || "请确认当前已上传文件齐全，然后再次点击确认。";
  $("uploadConfirmFiles").innerHTML = uploadConfirmFileList(confirmation);
  $("acceptUploadConfirmBtn").disabled = false;
  $("confirmUploadDialog").showModal();
}

function closeUploadConfirmDialog() {
  $("confirmUploadDialog")?.close();
  uploadConfirmKind = "";
}

function uploadConfirmFileList(confirmation) {
  const items = confirmation.items || [];
  const manuals = confirmation.manuals || [];
  const fileRows = items.map((item) => `
    <div class="upload-confirm-item">
      <span>
        <strong>${escapeHtml(item.path || "-")}</strong>
        <small>${escapeHtml(item.kind || "上传文件")} · ${escapeHtml(formatBytes(item.bytes || 0))}</small>
      </span>
      <em>已上传</em>
    </div>
  `).join("");
  const manualRows = manuals.map((manual) => `
    <div class="upload-confirm-item manual">
      <span>
        <strong>${escapeHtml(manual.filename || manual.manual_id || "-")}</strong>
        <small>引用手册 · ${escapeHtml(manualStatusLabel(manual.status || ""))}</small>
      </span>
      <em>已选择</em>
    </div>
  `).join("");
  return `
    <div class="upload-confirm-count">上传文件 ${items.length} 个${manuals.length ? ` · 引用手册 ${manuals.length} 本` : ""}</div>
    <div class="upload-confirm-list">
      ${fileRows || emptyState("当前没有可确认的上传文件。")}
      ${manualRows}
    </div>
  `;
}

async function acceptUploadConfirm() {
  if (!uploadConfirmKind) return;
  const kind = uploadConfirmKind;
  const stepId = kind === "base" ? "BASE_REQUIRED" : "MATERIALS_REQUIRED";
  closeUploadConfirmDialog();
  app.busy = true;
  render();
  try {
    const payload = await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/guided-confirm-upload`, {
      step_id: stepId,
      confirm: "yes",
    });
    if (payload.guided) {
      applyGuidedState(payload.guided);
    } else {
      await loadBackendState();
    }
  } catch (error) {
    toast(error.message || String(error));
  } finally {
    app.busy = false;
    render();
  }
}

async function uploadBackendManuals(files) {
  if (!files.length) {
    toast("请先选择手册 PDF");
    return;
  }
  const form = new FormData();
  files.forEach((file) => form.append("file", file, file.name));
  const payload = await postForm("/api/manuals", form);
  currentManuals = Array.isArray(payload.manuals) ? payload.manuals : currentManuals;
  pendingManualFiles = [];
  toast(`已上传 ${files.length} 本手册。已解析手册会复用缓存，未解析手册会在项目解析时自动解析。`);
  if ($("manualLibraryDialog")?.open) renderManualDialog();
  render();
}

async function saveProjectManualSelection() {
  if (!selectedProjectName) {
    toast("请先打开项目");
    return;
  }
  if (pendingManualFiles.length) {
    toast("请先点击“上传到手册库”，再勾选并保存到当前工程");
    return;
  }
  const manualIds = Array.from($("manualDialogList")?.querySelectorAll(".manual-choice input[type='checkbox']:checked") || [])
    .map((input) => input.value);
  const payload = await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/manuals`, { manual_ids: manualIds });
  if (payload.guided) {
    applyGuidedState(payload.guided);
  } else {
    await loadBackendState();
  }
  toast(`已绑定 ${manualIds.length} 本手册到当前工程`);
  closeManualLibraryDialog();
  render();
}

async function refreshManuals() {
  const payload = await getJson("/api/manuals");
  currentManuals = Array.isArray(payload.manuals) ? payload.manuals : [];
  if ($("manualLibraryDialog")?.open) renderManualDialog();
  render();
}

async function parseManual(manualId, force = false) {
  if (!manualId) return;
  const manual = currentManuals.find((item) => item.manual_id === manualId);
  resetParseProgress("手册解析中", manual?.filename || manualId);
  openParseProgressDialog();
  const poll = startManualProgressPolling(manualId);
  appendParseProgress("手册解析", "启动解析", manual?.filename || manualId);
  try {
    await postJson(`/api/manuals/${encodeURIComponent(manualId)}/parse`, { force, use_vision: true });
    await pollManualProgressOnce(manualId);
    appendParseProgress("手册解析", "解析完成", "手册缓存已更新，可勾选绑定到当前工程");
    parseProgress.status = "done";
    parseProgress.percent = 100;
    await refreshManuals();
    if ($("manualLibraryDialog")?.open) renderManualDialog();
  } catch (error) {
    parseProgress.status = "failed";
    appendParseProgress("手册解析", "解析失败", error.message || String(error));
    throw error;
  } finally {
    clearInterval(poll);
    if (manualProgressTimer === poll) manualProgressTimer = null;
    renderParseProgressDialog();
  }
}

function startManualProgressPolling(manualId) {
  if (manualProgressTimer) clearInterval(manualProgressTimer);
  manualProgressTimer = setInterval(() => {
    pollManualProgressOnce(manualId).catch(() => {});
  }, 1200);
  pollManualProgressOnce(manualId).catch(() => {});
  return manualProgressTimer;
}

async function pollManualProgressOnce(manualId) {
  const data = await getJson(`/api/manuals/${encodeURIComponent(manualId)}/progress`);
  const total = Number(data.total_pages || 0);
  const parsed = Number(data.parsed_pages || 0);
  parseProgress.status = data.status || parseProgress.status;
  parseProgress.percent = total > 0 ? Math.max(3, Math.min(99, Math.round((parsed / total) * 100))) : parseProgress.percent;
  parseProgress.subtitle = total > 0
    ? `${manualParsePhaseLabel(data.phase || data.status)} · ${parsed}/${total} 页`
    : manualParsePhaseLabel(data.phase || data.status);
  renderParseProgressDialog();
}

async function deleteManual(manualId) {
  if (!manualId) return;
  const manual = currentManuals.find((item) => item.manual_id === manualId);
  const confirmText = window.prompt(`确定删除手册「${manual?.filename || manualId}」吗？请输入 yes 确认。`);
  if (confirmText?.trim().toLowerCase() !== "yes") {
    toast("已取消删除手册");
    return;
  }
  const payload = await deleteJson(`/api/manuals/${encodeURIComponent(manualId)}`);
  currentManuals = Array.isArray(payload.manuals) ? payload.manuals : [];
  await loadBackendState();
  if ($("manualLibraryDialog")?.open) renderManualDialog();
  render();
}

async function sendBackendRequirements(message) {
  if (!message) {
    toast("请先填写需求描述");
    return;
  }
  await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/chat`, { message });
  await loadBackendState();
}

async function sendRequirementsFromCard() {
  if (app.busy || !isViewingFrontier()) return;
  const message = $("requirementsInput")?.value?.trim() || "";
  if (!message) {
    toast("请先填写需求描述");
    return;
  }
  appendRequirementMessage("user", message);
  const assistantIndex = appendRequirementMessage("assistant", "", {
    pending: true,
    streaming: true,
    reasoning_content: "已发送，正在连接模型...",
  });
  requirementsStream = { active: true, assistantIndex };
  app.busy = true;
  render();
  try {
    await postEventStream(
      `/api/projects/${encodeURIComponent(selectedProjectName)}/chat-stream`,
      { message },
      handleRequirementChatEvent
    );
    if (requirementsStream.active) {
      await loadBackendState();
    }
  } catch (error) {
    updateRequirementAssistant((assistant) => ({
      ...assistant,
      pending: false,
      streaming: false,
      error: true,
      content: assistant.content || `需求对话失败：${error.message || String(error)}`,
    }));
    toast(error.message || String(error));
  } finally {
    requirementsStream.active = false;
    app.busy = false;
    render();
  }
}

function handleRequirementChatEvent(event) {
  const data = event.data || {};
  if (event.type === "start") {
    updateRequirementAssistant((assistant) => ({
      ...assistant,
      reasoning_content: "已连接模型，正在读取硬件资料、手册片段和已有需求上下文...",
    }));
    return;
  }
  if (event.type === "delta") {
    const content = String(data.content || data.content_delta || data.text || "");
    const reasoning = String(data.reasoning_content || data.reasoning_delta || "");
    if (!content && !reasoning) return;
    updateRequirementAssistant((assistant) => ({
      ...assistant,
      content: `${assistant.content || ""}${content}`,
      reasoning_content: `${assistant.reasoning_content || ""}${reasoning}`,
    }));
    return;
  }
  if (event.type === "done") {
    requirementsStream.active = false;
    if (data.guided) {
      applyGuidedState(data.guided);
    } else {
      updateRequirementAssistant((assistant) => ({
        ...assistant,
        pending: false,
        streaming: false,
        content: String(data.reply || assistant.content || "需求草稿已更新。"),
      }));
    }
    render();
    return;
  }
  if (event.type === "error") {
    throw new Error(data.error || "需求对话失败");
  }
}

function appendRequirementMessage(role, content, extra = {}) {
  const messages = Array.isArray(app.chat) ? app.chat.slice() : [];
  messages.push({
    role,
    content,
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    ...extra,
  });
  app.chat = messages;
  return messages.length - 1;
}

function updateRequirementAssistant(mutator) {
  const messages = Array.isArray(app.chat) ? app.chat.slice() : [];
  let index = requirementsStream.assistantIndex;
  if (!messages[index] || messages[index].role !== "assistant") {
    index = -1;
    for (let cursor = messages.length - 1; cursor >= 0; cursor -= 1) {
      if (messages[cursor]?.role === "assistant" && (messages[cursor].pending || messages[cursor].streaming)) {
        index = cursor;
        break;
      }
    }
  }
  if (index < 0) return;
  messages[index] = mutator({ ...messages[index] });
  app.chat = messages;
  renderRequirementChatInline();
}

function renderRequirementChatInline() {
  if (viewState() !== "REQUIREMENTS_REQUIRED") return;
  const log = $("requirementsChatLog");
  if (!log) return;
  const shouldStickToBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 80;
  log.innerHTML = renderRequirementChatMessages() || emptyState("还没有需求对话。先在下面输入本项目要实现的功能。");
  if (shouldStickToBottom) log.scrollTop = log.scrollHeight;
}

async function runBackendParseStream() {
  resetParseProgress("项目资料解析中", selectedProjectName || "当前工程");
  openParseProgressDialog();
  appendParseProgress("start", "建立解析事件流", selectedProjectName || "当前工程");
  await postEventStream(
    `/api/projects/${encodeURIComponent(selectedProjectName)}/parse-stream`,
    {},
    (event) => handleProjectParseEvent(event)
  );
}

function handleProjectParseEvent(event) {
  const data = event.data || {};
  if (event.type === "parse_start") {
    parseProgress.subtitle = `${data.chip || "-"} · ${data.pages || 0} 页原理图/视觉资料`;
    parseProgress.percent = 8;
    appendParseProgress("parse_start", "开始解析硬件资料", parseProgress.subtitle);
    return;
  }
  if (event.type === "manual_parse_skip") {
    parseProgress.percent = Math.max(parseProgress.percent, 10);
    appendParseProgress("manual_parse_skip", "复用已解析手册", `${data.filename || data.manual_id || "-"} · ${data.message || ""}`);
    return;
  }
  if (event.type === "manual_parse_start") {
    parseProgress.percent = Math.max(parseProgress.percent, 10);
    parseProgress.subtitle = `自动解析手册：${data.filename || data.manual_id || "-"}`;
    appendParseProgress("manual_parse_start", "自动解析未解析手册", `${data.filename || data.manual_id || "-"} · ${data.message || ""}`);
    return;
  }
  if (event.type === "manual_parse_done") {
    parseProgress.percent = Math.max(parseProgress.percent, 16);
    appendParseProgress("manual_parse_done", "手册解析完成", `${data.filename || data.manual_id || "-"} · chunks=${data.chunk_count ?? "-"}`);
    return;
  }
  if (event.type === "document_index") {
    const routing = data.routing || {};
    const detail = [
      `文档 ${routing.document_count ?? data.documents?.length ?? 0} 个`,
      `文本块 ${routing.text_chunk_count ?? 0}`,
      `视觉页 ${routing.kimi_visual_page_count ?? 0}`,
      data.module_knowledge_path ? `模块知识：${data.module_knowledge_path}` : "",
    ].filter(Boolean).join(" · ");
    parseProgress.percent = Math.max(parseProgress.percent, 18);
    parseProgress.subtitle = "资料索引已生成";
    appendParseProgress("document_index", "资料索引", detail);
    return;
  }
  if (event.type === "reuse") {
    parseProgress.percent = Math.max(parseProgress.percent, 35);
    parseProgress.subtitle = "复用已有解析缓存";
    appendParseProgress("reuse", "复用缓存", data.message || "复用已有解析产物");
    return;
  }
  if (event.type === "page_start") {
    const total = Number(data.total || 0);
    const page = Number(data.page || 0);
    parseProgress.percent = total > 0 ? Math.max(parseProgress.percent, Math.round((page / total) * 70)) : parseProgress.percent;
    parseProgress.subtitle = `解析第 ${data.page || "-"} / ${data.total || "-"} 页`;
    appendParseProgress("page_start", "解析页面", `${data.file || ""} · ${parseProgress.subtitle}`);
    return;
  }
  if (event.type === "request") {
    appendParseProgress("request", "调用视觉模型", `第 ${data.page || "-"} 页 · ${data.model || "-"}`);
    return;
  }
  if (event.type === "stream_retry") {
    appendParseProgress("stream_retry", "流式响应重试", `第 ${data.page || "-"} 页 · ${data.reason || "响应未完整结束"}`);
    return;
  }
  if (event.type === "page_done") {
    const total = Number(data.total || 0);
    const page = Number(data.page || 0);
    parseProgress.percent = total > 0 ? Math.max(parseProgress.percent, Math.round((page / total) * 86)) : Math.max(parseProgress.percent, 70);
    appendParseProgress("page_done", "页面解析完成", `第 ${data.page || "-"} 页 · pins=${data.pins ?? "-"} · peripherals=${data.peripherals ?? "-"}`);
    return;
  }
  if (event.type === "heartbeat") {
    return;
  }
  if (event.type === "parse_done" || event.type === "done") {
    parseProgress.status = "done";
    parseProgress.percent = 100;
    parseProgress.subtitle = "解析完成，等待人工核查";
    appendParseProgress("done", "解析完成", "已更新硬件知识、引脚映射、模块资料索引和协议摘要");
    if (data.guided) {
      applyGuidedState(data.guided);
    }
    refreshManuals().catch(() => {});
    return;
  }
  if (event.type === "error") {
    parseProgress.status = "failed";
    parseProgress.subtitle = "解析失败";
    appendParseProgress("error", "解析失败", data.error || "未知错误");
    throw new Error(data.error || "parse stream failed");
  }
  if (event.type === "reasoning" || event.type === "delta") {
    const detail = summarizeModelDelta(data);
    if (!detail) return;
    appendParseProgress(event.type, "模型输出", detail);
    return;
  }
  appendParseProgress(event.type, parseEventTitle(event.type), summarizeEventData(data));
}

function parseEventTitle(type) {
  const labels = {
    reasoning: "模型输出",
    delta: "输出片段",
  };
  return labels[type] || type;
}

function summarizeModelDelta(data) {
  if (!data || typeof data !== "object") return "";
  const text = [data.content_delta, data.reasoning_delta, data.delta, data.text, data.content]
    .filter((value) => typeof value === "string")
    .join("");
  return text.replace(/\s+/g, " ").trim();
}

function summarizeEventData(data) {
  if (!data || typeof data !== "object") return "";
  const entries = Object.entries(data)
    .filter(([, value]) => value !== undefined && value !== null && typeof value !== "object")
    .slice(0, 5)
    .map(([key, value]) => `${key}=${value}`);
  return entries.join(" · ");
}

function goPreviousStep() {
  const currentIndex = viewIndex();
  if (app.busy || currentIndex <= 0) return;
  setViewState(STEPS[currentIndex - 1].id);
}

function goNextStep() {
  const currentIndex = viewIndex();
  if (app.busy || currentIndex >= progressIndex()) return;
  setViewState(STEPS[currentIndex + 1].id);
}

function bindClickablePreview() {
  document.querySelectorAll("[data-open-preview]").forEach((node) => {
    node.addEventListener("click", () => openPreview(node.dataset.openPreview || "hardware"));
    node.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openPreview(node.dataset.openPreview || "hardware");
      }
    });
  });
}

function openReviewConfirmDialog() {
  const input = $("reviewConfirmInput");
  input.value = "";
  $("acceptReviewConfirmBtn").disabled = true;
  $("confirmReviewDialog").showModal();
  setTimeout(() => input.focus(), 50);
}

function closeReviewConfirmDialog() {
  $("confirmReviewDialog").close();
}

function updateReviewConfirmState() {
  $("acceptReviewConfirmBtn").disabled = $("reviewConfirmInput").value.trim().toLowerCase() !== "yes";
}

async function acceptReviewConfirm() {
  if ($("acceptReviewConfirmBtn").disabled) return;
  closeReviewConfirmDialog();
  app.busy = true;
  render();
  try {
    if (app.backend) {
      await postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/hardware-verification`, { confirm: "yes" });
      await loadBackendState();
    } else {
      toast("后端不可用，不能确认人工核查");
    }
  } finally {
    app.busy = false;
    if (!app.backend) saveState();
    render();
  }
}

function openIterationConfirmDialog() {
  const input = $("iterationConfirmInput");
  input.value = "";
  $("acceptIterationConfirmBtn").disabled = true;
  $("confirmIterationDialog").showModal();
  setTimeout(() => input.focus(), 50);
}

function closeIterationConfirmDialog() {
  $("confirmIterationDialog").close();
}

function updateIterationConfirmState() {
  $("acceptIterationConfirmBtn").disabled = $("iterationConfirmInput").value.trim().toLowerCase() !== "yes";
}

function acceptIterationConfirm() {
  if ($("acceptIterationConfirmBtn").disabled) return;
  closeIterationConfirmDialog();
  if (app.backend) {
    app.busy = true;
    render();
    postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/guided-iterate`, { confirm: "yes" })
      .then(() => loadBackendState())
      .catch((error) => toast(error.message))
      .finally(() => {
        app.busy = false;
        render();
      });
    return;
  }
  app.requirements = null;
  app.codeAgent = null;
  app.validation = null;
  app.state = "REQUIREMENTS_REQUIRED";
  app.viewState = app.state;
  logEvent("继续迭代需求", "已回到需求对话阶段，当前版本应在真实接入时先归档");
  saveState();
  render();
}

function rollbackActionLabel() {
  if (viewState() === "NO_PROJECT") return "清空界面状态";
  if (viewState() === "DONE") return "回到验证阶段";
  return isViewingCompletedStep() ? "回退到此步骤" : "清空本步骤重做";
}

function resetStepSummary() {
  const step = currentStep();
  const common = {
    title: `回退：${step.label}`,
    message: "将保留前置步骤，清空当前步骤和后续步骤产生的内容，流程进度回到当前查看的步骤。",
  };
  switch (viewState()) {
    case "NO_PROJECT":
      return {
        ...common,
        impact: ["清空本地界面状态。"],
      };
    case "BASE_REQUIRED":
      return {
        ...common,
        impact: ["保留项目配置。", "清空 CubeMX 工程基座。", "清空资料、解析产物、人工核查、开发计划、代码智能体和验证状态。"],
      };
    case "MATERIALS_REQUIRED":
      return {
        ...common,
        impact: ["保留项目配置和 CubeMX 工程基座。", "清空本步骤上传资料。", "清空解析产物、人工核查、开发计划、代码智能体和验证状态。"],
      };
    case "PARSE_REQUIRED":
      return {
        ...common,
        impact: ["保留项目配置、CubeMX 工程基座和上传资料。", "清空本步骤解析产物。", "清空人工核查、开发计划、代码智能体和验证状态。"],
      };
    case "HARDWARE_REVIEW_REQUIRED":
      return {
        ...common,
        impact: ["保留项目配置、CubeMX 工程基座、上传资料和解析产物。", "取消本步骤人工核查确认。", "清空开发计划、代码智能体和验证状态。"],
      };
    case "REQUIREMENTS_REQUIRED":
      return {
        ...common,
        impact: ["保留已确认的硬件上下文。", "清空本步骤开发计划。", "清空代码智能体和验证状态。"],
      };
    case "CODE_AGENT_READY":
      return {
        ...common,
        impact: ["保留开发计划。", "清空代码智能体会话准备状态。", "清空验证状态。"],
      };
    case "VALIDATION_REQUIRED":
      return {
        ...common,
        impact: ["保留代码智能体状态。", "清空本步骤构建、烧录和串口验证状态。"],
      };
    case "DONE":
      return {
        title: "回退：完成状态",
        message: "将撤销完成状态并回到验证阶段，便于重新验证。",
        impact: ["保留项目、资料、解析产物、开发计划和代码智能体状态。", "清空验证通过状态，回到编译/烧录/调试步骤。"],
      };
    default:
      return { ...common, impact: ["恢复当前步骤初始状态。"] };
  }
}

function openResetStepDialog() {
  const summary = resetStepSummary();
  const input = $("resetConfirmInput");
  input.value = "";
  $("acceptResetStepBtn").disabled = true;
  $("resetStepTitle").textContent = summary.title;
  $("resetStepMessage").textContent = summary.message;
  $("resetStepImpact").innerHTML = summary.impact.map((item) => `
    <div class="reset-impact-item">${escapeHtml(item)}</div>
  `).join("");
  $("confirmResetStepDialog").showModal();
  setTimeout(() => input.focus(), 50);
}

function closeResetStepDialog() {
  $("confirmResetStepDialog").close();
}

function updateResetConfirmState() {
  $("acceptResetStepBtn").disabled = $("resetConfirmInput").value.trim().toLowerCase() !== "yes";
}

function acceptResetStep() {
  if ($("acceptResetStepBtn").disabled) return;
  const target = viewState();
  closeResetStepDialog();
  if (app.backend) {
    app.busy = true;
    render();
    postJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/guided-rollback`, {
      step_id: target,
      confirm: "yes",
    })
      .then(() => {
        if ((STEP_INDEX[target] ?? 0) <= STEP_INDEX.PARSE_REQUIRED) {
          clearParseProgress();
        }
        return loadBackendState();
      })
      .catch((error) => toast(error.message))
      .finally(() => {
        app.busy = false;
        render();
      });
    return;
  }
  resetCurrentStep();
  saveState();
  render();
}

function resetCurrentStep() {
  const target = viewState();
  const before = app.state;
  if (target === "BASE_REQUIRED") pendingBaseFiles = [];
  if (target === "MATERIALS_REQUIRED") pendingMaterialFiles = [];
  if ((STEP_INDEX[target] ?? 0) <= STEP_INDEX.PARSE_REQUIRED) clearParseProgress();
  switch (target) {
    case "NO_PROJECT":
      app = structuredClone(initialState);
      break;
    case "BASE_REQUIRED":
      app.base = null;
      app.files = [];
      app.artifacts = [];
      app.hardwareVerified = false;
      app.requirements = null;
      app.codeAgent = null;
      app.validation = null;
      break;
    case "MATERIALS_REQUIRED":
      app.files = [];
      app.artifacts = [];
      app.hardwareVerified = false;
      app.requirements = null;
      app.codeAgent = null;
      app.validation = null;
      break;
    case "PARSE_REQUIRED":
      app.artifacts = [];
      app.hardwareVerified = false;
      app.requirements = null;
      app.codeAgent = null;
      app.validation = null;
      break;
    case "HARDWARE_REVIEW_REQUIRED":
      app.hardwareVerified = false;
      app.requirements = null;
      app.codeAgent = null;
      app.validation = null;
      break;
    case "REQUIREMENTS_REQUIRED":
      app.requirements = null;
      app.codeAgent = null;
      app.validation = null;
      break;
    case "CODE_AGENT_READY":
      app.codeAgent = null;
      app.validation = null;
      break;
    case "VALIDATION_REQUIRED":
      app.validation = null;
      break;
    case "DONE":
      app.validation = null;
      app.state = "VALIDATION_REQUIRED";
      app.viewState = "VALIDATION_REQUIRED";
      break;
    default:
      app.state = "NO_PROJECT";
      app.viewState = "NO_PROJECT";
  }
  if (target !== "NO_PROJECT" && target !== "DONE") {
    app.state = target;
    app.viewState = target;
  }
  app.busy = false;
  if (!app.events) app.events = [];
  logEvent("已回退到当前步骤", `${before} -> ${app.state}，后续产物已清空`);
}

function logEvent(title, detail) {
  app.events.push({
    title,
    detail,
    time: new Date().toLocaleString("zh-CN", { hour12: false }),
  });
  app.events = app.events.slice(-80);
}

function resetLocalState() {
  app = structuredClone(initialState);
  logEvent("本地界面状态已重置", "不会删除当前工程文件。");
  saveState();
  render();
}

function showJson() {
  $("jsonOutput").textContent = JSON.stringify(app, null, 2);
  $("jsonDialog").showModal();
}

function availablePreviewTabs() {
  const tabs = [];
  if (app.files.length) {
    tabs.push("materials");
  }
  if (app.artifacts.length) {
    tabs.push("hardware", "pins");
    if (hasProtocolSpreadsheet()) tabs.push("protocol");
  }
  if (app.requirements) {
    tabs.push("plan");
  }
  return PREVIEW_TABS.filter((tab) => tabs.includes(tab.id));
}

function canOpenPreview() {
  return availablePreviewTabs().length > 0;
}

function openPreview(tab = activePreviewTab) {
  const tabs = availablePreviewTabs();
  if (!tabs.length) {
    toast("当前阶段暂无可预览内容");
    return;
  }
  if (!tabs.some((item) => item.id === tab)) tab = tabs[0]?.id || "hardware";
  activePreviewTab = tab;
  renderPreview();
  $("previewDialog").showModal();
}

function renderPreview() {
  const tabs = availablePreviewTabs();
  $("previewTabs").innerHTML = tabs.map((tab) => `
    <button type="button" class="preview-tab ${tab.id === activePreviewTab ? "active" : ""}" data-preview-tab="${escapeHtml(tab.id)}">
      <strong>${escapeHtml(tab.label)}</strong>
      <span>${escapeHtml(tab.hint)}</span>
    </button>
  `).join("");
  $("previewTabs").querySelectorAll("[data-preview-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      activePreviewTab = button.dataset.previewTab;
      renderPreview();
    });
  });
  $("previewContent").innerHTML = previewContent(activePreviewTab);
  loadPreviewArtifacts(activePreviewTab).catch((error) => {
    $("previewContent").innerHTML = errorState(error.message);
  });
}

function previewContent(tab) {
  if (tab === "materials") return previewMaterials();
  if (tab === "pins") return previewPins();
  if (tab === "protocol") return previewProtocol();
  if (tab === "plan") return previewPlan();
  return previewHardware();
}

function previewMaterials() {
  const rows = app.files.map((path) => [path, "当前工程资料"]);
  return `
    <article class="preview-page">
      <div>
        <h2>项目资料清单</h2>
        <p>资料未解析前只显示上传清单。解析完成后才显示硬件、引脚和协议视图。</p>
      </div>
      <section class="preview-table-card">
        ${rows.length ? previewTable(["文件", "来源"], rows) : emptyState("当前工程还没有上传项目资料。")}
      </section>
    </article>
  `;
}

function previewHardware() {
  const hardware = cachedArtifact(["hardware_knowledge.md"]);
  const hardwareError = cachedArtifactError(["hardware_knowledge.md"]);
  const boardProfile = cachedJsonArtifact(["board_profile.json"]);
  return `
    <article class="preview-page">
      <div>
        <h2>硬件解析摘要</h2>
        <p>以下内容来自当前工程的解析产物。</p>
      </div>
      <div class="preview-card-grid">
        <section class="preview-summary-card">
          <strong>目标控制器</strong>
          <span>${escapeHtml(app.project?.chip || "未设置芯片")} · ${escapeHtml(app.project?.package || "未设置封装")}</span>
        </section>
        <section class="preview-summary-card">
          <strong>工程基座</strong>
          <span>${escapeHtml(baseSummary())}</span>
        </section>
        <section class="preview-summary-card">
          <strong>解析产物</strong>
          <span>${escapeHtml(app.artifacts.length ? `${app.artifacts.length} 个` : "当前工程还没有解析产物")}</span>
        </section>
        <section class="preview-summary-card">
          <strong>人工核查</strong>
          <span>${app.hardwareVerified ? "已确认" : "未确认"}</span>
        </section>
      </div>
      ${boardProfile ? jsonSummarySection("板级画像摘要", boardProfile) : ""}
      ${hardwareError ? emptyState(`读取 hardware_knowledge.md 失败：${hardwareError}`) : hardware ? textExcerptSection("硬件知识摘要", hardware.content) : loadingOrMissing("hardware_knowledge.md")}
    </article>
  `;
}

function previewPins() {
  const pinMap = cachedJsonArtifact(["pin_map.json"]);
  const pinError = cachedArtifactError(["pin_map.json"]);
  const rows = pinRowsFromPinMap(pinMap);
  return `
    <article class="preview-page">
      <div>
        <h2>引脚映射预览</h2>
        <p>以下表格来自当前工程的 pin_map.json。</p>
      </div>
      <section class="preview-table-card">
        ${pinError ? emptyState(`读取 pin_map.json 失败：${pinError}`) : rows.length ? previewTable(["引脚/对象", "功能/角色", "连接/说明", "核查点"], rows) : loadingOrMissing("pin_map.json")}
      </section>
    </article>
  `;
}

function previewProtocol() {
  const protocol = cachedArtifact(["derived/protocol_spreadsheets", ".protocol.md"]);
  const protocolError = cachedArtifactError(["derived/protocol_spreadsheets", ".protocol.md"]);
  return `
    <article class="preview-page">
      <div>
        <h2>通信协议表格预览</h2>
        <p>以下内容来自当前工程上传资料解析后的协议摘要。</p>
      </div>
      <section class="preview-table-card">
        ${protocolError ? emptyState(`读取协议解析产物失败：${protocolError}`) : protocol ? textExcerptBlock(protocol.path, protocol.content) : loadingOrMissing("协议解析产物")}
      </section>
    </article>
  `;
}

function previewPlan() {
  const requirements = cachedArtifact(["requirements.md"]);
  const requirementsError = cachedArtifactError(["requirements.md"]);
  if (!app.requirements) return emptyPreviewPage("开发计划还没有生成。");
  return `
    <article class="preview-page">
      <div>
        <h2>开发计划预览</h2>
        <p>以下内容来自当前工程的 requirements.md。</p>
      </div>
      ${requirementsError ? emptyState(`读取 requirements.md 失败：${requirementsError}`) : requirements ? textExcerptBlock("requirements.md", requirements.content) : loadingOrMissing("requirements.md")}
    </article>
  `;
}

async function loadPreviewArtifacts(tab) {
  if (!app.backend || !selectedProjectName) return;
  const paths = previewArtifactPaths(tab);
  const missing = paths.filter((path) => !artifactCache.has(path));
  if (!missing.length) return;
  await Promise.all(missing.map((path) => fetchArtifact(path).catch((error) => {
    artifactCache.set(path, { path, error: error.message, content: "" });
  })));
  if ($("previewDialog").open) renderPreview();
}

function previewArtifactPaths(tab) {
  if (tab === "hardware") {
    return artifactPathsMatching(["hardware_knowledge.md", "board_profile.json"]);
  }
  if (tab === "pins") {
    return artifactPathsMatching(["pin_map.json"]);
  }
  if (tab === "protocol") {
    return artifactPathsMatching(["derived/protocol_spreadsheets", ".protocol.md"]);
  }
  if (tab === "plan") {
    return app.requirements ? ["requirements.md"] : [];
  }
  return [];
}

function artifactPathsMatching(patterns) {
  const pool = [...app.artifacts];
  if (app.requirements) pool.push("requirements.md");
  return pool.filter((path) => patterns.some((pattern) => path.toLowerCase().includes(pattern.toLowerCase())));
}

function hasProtocolSpreadsheet() {
  return app.files.some((path) => isSpreadsheetPath(path)) || app.artifacts.some((path) => path.includes("derived/protocol_spreadsheets/"));
}

function isSpreadsheetPath(path) {
  return /\.(xlsx|xlsm|xls|csv)$/i.test(String(path || ""));
}

async function fetchArtifact(path) {
  const payload = await getJson(`/api/projects/${encodeURIComponent(selectedProjectName)}/artifact?path=${encodeURIComponent(path)}`);
  artifactCache.set(path, { path: payload.path || path, content: payload.content || "" });
}

function cachedArtifact(patterns) {
  const path = artifactPathsMatching(patterns)[0];
  return path ? artifactCache.get(path) : null;
}

function cachedArtifactError(patterns) {
  const artifact = cachedArtifact(patterns);
  return artifact?.error || "";
}

function cachedJsonArtifact(patterns) {
  const artifact = cachedArtifact(patterns);
  if (!artifact || artifact.error || !artifact.content) return null;
  try {
    return JSON.parse(artifact.content);
  } catch {
    return null;
  }
}

function baseSummary() {
  if (!app.base) return "未准备";
  const type = app.base.type || "工程基座";
  const toolchain = app.base.toolchain || app.base.build_system || "";
  return toolchain ? `${type} · ${toolchain}` : type;
}

function previewTable(headers, rows) {
  return `
    <table class="preview-table">
      <thead><tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${escapeHtml(formatCell(cell))}</td>`).join("")}</tr>`).join("")}</tbody>
    </table>
  `;
}

function pinRowsFromPinMap(pinMap) {
  if (!pinMap || typeof pinMap !== "object") return [];
  const rows = [];
  for (const item of arrayFrom(pinMap.pins)) {
    if (!item || typeof item !== "object") continue;
    rows.push([
      item.pin || item.name || item.signal || "-",
      item.function || item.role || item.mode || item.peripheral || "-",
      item.net || item.connection || item.module || item.note || "-",
      item.risk || item.verify || item.check || item.warning || "-",
    ]);
  }
  for (const item of arrayFrom(pinMap.peripherals)) {
    if (!item || typeof item !== "object") continue;
    rows.push([
      item.name || item.peripheral || "-",
      item.type || item.function || "-",
      item.pins || item.connection || item.module || "-",
      item.note || item.risk || "-",
    ]);
  }
  return rows.slice(0, 120);
}

function arrayFrom(value) {
  return Array.isArray(value) ? value : [];
}

function jsonSummarySection(title, value) {
  const rows = Object.entries(value || {})
    .filter(([, item]) => item === null || ["string", "number", "boolean"].includes(typeof item))
    .slice(0, 16)
    .map(([key, item]) => [key, String(item)]);
  if (!rows.length) return "";
  return `
    <section class="preview-table-card">
      <h3>${escapeHtml(title)}</h3>
      ${previewTable(["字段", "值"], rows)}
    </section>
  `;
}

function textExcerptSection(title, text) {
  return `
    <section class="preview-tree-card">
      <strong>${escapeHtml(title)}</strong>
      <pre class="preview-tree">${escapeHtml(excerpt(text))}</pre>
    </section>
  `;
}

function textExcerptBlock(path, text) {
  return `
    <div class="preview-tree-card">
      <strong>${escapeHtml(path)}</strong>
      <pre class="preview-tree">${escapeHtml(excerpt(text))}</pre>
    </div>
  `;
}

function loadingOrMissing(name) {
  const paths = previewArtifactPaths(activePreviewTab);
  if (paths.length && paths.some((path) => !artifactCache.has(path))) {
    return emptyState(`正在读取当前工程产物：${name}`);
  }
  return emptyState(`当前工程没有可展示的 ${name}。`);
}

function emptyPreviewPage(message) {
  return `<article class="preview-page">${emptyState(message)}</article>`;
}

function errorState(message) {
  return `<article class="preview-page">${emptyState(`读取当前工程预览失败：${message}`)}</article>`;
}

function excerpt(text, limit = 6000) {
  const value = String(text || "").trim();
  return value.length > limit ? `${value.slice(0, limit)}\n...` : value;
}

function formatCell(value) {
  if (Array.isArray(value)) return value.join(", ");
  if (value && typeof value === "object") return JSON.stringify(value);
  return value ?? "";
}

function toast(message, timeoutMs = 2200) {
  const node = $("toast");
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => {
    node.hidden = true;
  }, timeoutMs);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function formatBytes(value) {
  const bytes = Number(value || 0);
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function manualStatusLabel(status) {
  const labels = {
    uploaded: "未解析",
    parsing: "解析中",
    parsed: "已解析",
    partial: "部分完成",
    failed: "解析失败",
  };
  return labels[status] || status || "-";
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
  };
  return labels[phase] || phase || "-";
}

function startBoardStatusPolling() {
  if (boardStatusTimer) clearInterval(boardStatusTimer);
  pollBoardStatus().catch(renderBoardStatusFailure);
  boardStatusTimer = setInterval(() => {
    pollBoardStatus().catch(renderBoardStatusFailure);
  }, BOARD_STATUS_POLL_MS);
}

async function pollBoardStatus() {
  const payload = await getJson("/api/board-live-status");
  renderBoardStatus(payload);
}

function renderBoardStatus(payload) {
  const serial = payload?.serial || {};
  const flashMethods = Array.isArray(payload?.flash_methods) ? payload.flash_methods : [];
  const summary = payload?.summary || {};
  const serialLabel = summary.serial || serialStatusLabel(serial.status || "");
  const flashLabel = summary.flash || flashStatusLabel(flashMethods);
  setDevicePill(
    "topSerialStatus",
    `串口：${serialLabel}`,
    serialPillClass(serial.status || ""),
    serialTooltip(serial),
  );
  setDevicePill(
    "topFlashStatus",
    `烧录：${flashLabel}`,
    flashPillClass(flashMethods),
    flashTooltip(flashMethods, payload?.usb || {}),
  );
}

function renderBoardStatusFailure(error) {
  const message = error?.message || "检测失败";
  setDevicePill("topSerialStatus", "串口：检测失败", "bad", message);
  setDevicePill("topFlashStatus", "烧录：检测失败", "bad", message);
}

function setDevicePill(id, text, statusClass, title) {
  const node = $(id);
  if (!node) return;
  node.textContent = text;
  node.className = `device-pill ${statusClass || "pending"}`;
  node.title = title || text;
}

function serialPillClass(status) {
  if (status === "usable") return "ok";
  if (status === "present_but_unusable") return "warn";
  if (status === "missing") return "bad";
  return "pending";
}

function flashPillClass(methods) {
  if (methods.some((item) => item.status === "available")) return "ok";
  if (methods.some((item) => ["possible", "tool_ready", "needs_permission"].includes(item.status))) return "warn";
  return "bad";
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

function flashStatusLabel(methods) {
  if (!methods.length) return "未检测到";
  return methods.map((item) => item.method || "未知方式").join(", ");
}

function serialTooltip(serial) {
  const ports = Array.isArray(serial.ports) ? serial.ports : [];
  if (!ports.length) return serialStatusLabel(serial.status || "");
  return ports.map((port) => {
    const suffix = port.openable ? "可打开" : `不可打开${port.error ? `：${port.error}` : ""}`;
    return `${port.device || "-"} ${suffix}`;
  }).join("\n");
}

function flashTooltip(methods, usb) {
  const rows = methods.map((item) => `${item.method || "-"}：${flashMethodStatusLabel(item.status || "")}${item.note ? `；${item.note}` : ""}`);
  if (usb?.stlink_detected) rows.unshift("USB：检测到 ST-Link");
  if (usb?.dfu_detected) rows.unshift("USB：检测到 DFU");
  return rows.join("\n") || "未检测到可用烧录方式";
}

function flashMethodStatusLabel(status) {
  const labels = {
    available: "可用",
    possible: "可能可用",
    tool_ready: "工具已安装，未检测到目标",
    needs_permission: "需要权限或端口处理",
  };
  return labels[status] || status || "未知";
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatChatText(value) {
  return escapeHtml(value).replace(/\n/g, "<br>");
}

function initTheme() {
  const saved = localStorage.getItem("embedded-agent-guided-theme");
  if (saved === "dark" || (!saved && window.matchMedia?.("(prefers-color-scheme: dark)").matches)) {
    document.documentElement.classList.add("dark");
  }
}

function toggleTheme() {
  document.documentElement.classList.toggle("dark");
  localStorage.setItem("embedded-agent-guided-theme", document.documentElement.classList.contains("dark") ? "dark" : "light");
}

async function getJson(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  return readJsonResponse(response);
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(payload || {}),
  });
  return readJsonResponse(response);
}

async function postJsonWithTimeout(url, payload, timeoutMs = 6000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload || {}),
      signal: controller.signal,
    });
    return readJsonResponse(response);
  } catch (error) {
    if (error?.name === "AbortError") {
      throw new Error("打开终端请求超时。WebUI 已恢复，可以直接在系统终端执行页面提示的手动命令。");
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

async function postForm(url, form) {
  const response = await fetch(url, {
    method: "POST",
    headers: { Accept: "application/json" },
    body: form,
  });
  return readJsonResponse(response);
}

async function postEventStream(url, payload, onEvent) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(payload || {}),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `请求失败：${response.status}`);
  }
  const reader = response.body.getReader();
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

async function deleteJson(url) {
  const response = await fetch(url, {
    method: "DELETE",
    headers: { Accept: "application/json" },
  });
  return readJsonResponse(response);
}

async function readJsonResponse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `请求失败：${response.status}`);
  }
  return payload;
}

function bindEvents() {
  $("primaryActionBtn").addEventListener("click", primaryAction);
  $("prevStepBtn").addEventListener("click", goPreviousStep);
  $("nextStepBtn").addEventListener("click", goNextStep);
  $("resetCurrentStepBtn").addEventListener("click", openResetStepDialog);
  $("resetLocalStateBtn").addEventListener("click", resetLocalState);
  $("showJsonBtn").addEventListener("click", showJson);
  $("closeJsonBtn").addEventListener("click", () => $("jsonDialog").close());
  $("openPreviewBtn").addEventListener("click", () => openPreview());
  $("closePreviewBtn").addEventListener("click", () => $("previewDialog").close());
  $("closeParseProgressBtn").addEventListener("click", closeParseProgressDialog);
  $("openManualLibraryBtn").addEventListener("click", () => openManualLibraryDialog("global"));
  $("closeManualLibraryBtn").addEventListener("click", closeManualLibraryDialog);
  $("closeMaterialsDialogBtn").addEventListener("click", closeMaterialsDialog);
  $("materialsDialogUploadBtn").addEventListener("click", () => {
    uploadBackendMaterials(pendingMaterialFiles).catch((error) => toast(error.message));
  });
  $("closeReviewConfirmBtn").addEventListener("click", closeReviewConfirmDialog);
  $("cancelReviewConfirmBtn").addEventListener("click", closeReviewConfirmDialog);
  $("reviewConfirmInput").addEventListener("input", updateReviewConfirmState);
  $("reviewConfirmInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !$("acceptReviewConfirmBtn").disabled) acceptReviewConfirm();
  });
  $("acceptReviewConfirmBtn").addEventListener("click", acceptReviewConfirm);
  $("closeUploadConfirmBtn").addEventListener("click", closeUploadConfirmDialog);
  $("cancelUploadConfirmBtn").addEventListener("click", closeUploadConfirmDialog);
  $("acceptUploadConfirmBtn").addEventListener("click", acceptUploadConfirm);
  $("closeIterationConfirmBtn").addEventListener("click", closeIterationConfirmDialog);
  $("cancelIterationConfirmBtn").addEventListener("click", closeIterationConfirmDialog);
  $("iterationConfirmInput").addEventListener("input", updateIterationConfirmState);
  $("iterationConfirmInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !$("acceptIterationConfirmBtn").disabled) acceptIterationConfirm();
  });
  $("acceptIterationConfirmBtn").addEventListener("click", acceptIterationConfirm);
  $("closeResetStepBtn").addEventListener("click", closeResetStepDialog);
  $("cancelResetStepBtn").addEventListener("click", closeResetStepDialog);
  $("resetConfirmInput").addEventListener("input", updateResetConfirmState);
  $("resetConfirmInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !$("acceptResetStepBtn").disabled) acceptResetStep();
  });
  $("acceptResetStepBtn").addEventListener("click", acceptResetStep);
  $("themeToggle").addEventListener("click", toggleTheme);
}

initTheme();
bindEvents();
startBoardStatusPolling();
loadBackendState()
  .catch((error) => {
    app.backend = false;
    if (!app.events.length) {
      logEvent("后端状态读取失败", `当前界面不能推进工程流程：${error.message}`);
    }
  })
  .finally(() => render());
