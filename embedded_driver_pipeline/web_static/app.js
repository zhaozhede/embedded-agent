const state = {
  catalog: null,
  family: "",
  query: "",
};

const $ = (id) => document.getElementById(id);

async function getJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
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

async function refresh() {
  const [appState, catalog] = await Promise.all([
    getJson("/api/state"),
    getJson("/api/st-catalog"),
  ]);
  state.catalog = catalog;

  $("chipCount").textContent = catalog.summary?.chip_count ?? "-";
  $("familyCount").textContent = catalog.summary?.family_count ?? "-";
  $("pipelineStatus").textContent = appState.summary?.status ?? "-";
  $("targetChip").textContent = appState.config?.target_chip ?? "-";

  renderFamilies(catalog);
  renderReports(appState.reports || {});
  await renderChips();
}

function renderFamilies(catalog) {
  const select = $("familySelect");
  const current = select.value;
  const families = Object.keys(catalog.families || {}).sort();
  select.innerHTML = `<option value="">全部家族 / All families</option>` +
    families.map((family) => `<option value="${family}">${family}</option>`).join("");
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
      <td><strong>${chip.chip_id}</strong></td>
      <td>${chip.define_symbol}</td>
      <td>${chip.family}</td>
      <td>${chip.sdk_name || "-"}</td>
      <td class="path" title="${chip.startup_path || ""}">${pathTail(chip.startup_path)}</td>
      <td class="path" title="${chip.linker_path || ""}">${pathTail(chip.linker_path)}</td>
    </tr>
  `).join("");
}

function renderReports(reports) {
  const root = $("reports");
  root.innerHTML = ["build", "flash", "verify"].map((name) => {
    const report = reports[name];
    const status = statusText(report);
    return `
      <div class="report ${status}">
        <div><strong>${name}</strong> · ${status}</div>
        <div>returncode: ${report?.returncode ?? "-"}</div>
        <div>warnings: ${report?.warnings ?? "-"} · errors: ${report?.errors ?? "-"}</div>
        <div>elapsed: ${report?.elapsed_seconds ?? "-"}s</div>
      </div>
    `;
  }).join("");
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

$("refreshBtn").addEventListener("click", refresh);
$("chipSearch").addEventListener("input", (event) => {
  state.query = event.target.value.trim();
  renderChips();
});
$("familySelect").addEventListener("change", (event) => {
  state.family = event.target.value;
  renderChips();
});
$("resolveBtn").addEventListener("click", resolveChip);
document.querySelectorAll("[data-artifact]").forEach((button) => {
  button.addEventListener("click", () => loadArtifact(button.dataset.artifact));
});

refresh().catch((error) => {
  document.body.innerHTML = `<pre>${error.stack || error.message}</pre>`;
});
