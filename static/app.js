const $ = (id) => document.getElementById(id);
const pages = ["dashboard", "tables", "history"];

function toast(message, isError = false) {
  const el = $("toast");
  el.textContent = message;
  el.className = `toast show${isError ? " error" : ""}`;
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => el.className = "toast", 3500);
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
  return data;
}

function showPage(page) {
  pages.forEach(name => $(`${name}Page`).classList.toggle("hidden", name !== page));
  document.querySelectorAll(".nav-item").forEach(item => item.classList.toggle("active", item.dataset.page === page));
  $("breadcrumbCurrent").textContent = page === "dashboard" ? "Create Table" : page === "tables" ? "My Tables" : "Import History";
  if (page === "tables") loadTables();
  if (page === "history") loadHistory();
}

document.querySelectorAll(".nav-item").forEach(item => item.addEventListener("click", e => {
  e.preventDefault(); showPage(item.dataset.page);
}));

async function checkHealth() {
  try {
    await api("/api/health");
    $("connectionText").textContent = "Database connected";
    $("sidebarStatus").textContent = "System ready";
    $("connectionDot").classList.remove("offline");
  } catch {
    $("connectionText").textContent = "Database unavailable";
    $("sidebarStatus").textContent = "Database offline";
    $("connectionDot").classList.add("offline");
  }
}

function renderTable(headers, rows, maxRows = 8) {
  const head = `<thead><tr>${headers.map(h => `<th>${escapeHtml(h)}</th>`).join("")}</tr></thead>`;
  const body = rows.slice(0, maxRows).map(row => `<tr>${headers.map((_, i) => `<td>${escapeHtml(row[i] ?? "")}</td>`).join("")}</tr>`).join("");
  return `<div class="data-table-wrap"><table>${head}<tbody>${body}</tbody></table></div>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

async function previewData() {
  try {
    const result = await api("/api/preview", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({data: $("excelData").value})
    });
    $("previewArea").classList.remove("hidden");
    $("previewArea").innerHTML = `<h3>Data preview</h3><p>${escapeHtml(result.message)} Showing up to 100 rows.</p>${renderTable(result.headers, result.rows, 10)}`;
    toast(result.message);
  } catch (err) { toast(err.message, true); }
}

async function createTable() {
  const tableName = $("tableName").value.trim();
  const data = $("excelData").value;
  if (!tableName || !data.trim()) { toast("Enter a table name and paste your Excel data.", true); return; }
  const button = $("createButton");
  button.disabled = true;
  button.textContent = "Creating...";
  try {
    const result = await api("/api/tables", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({table_name: tableName, data})
    });
    toast(`${result.message} ${result.rows_inserted} row(s) inserted.`);
    $("tableName").value = "";
    $("excelData").value = "";
    $("previewArea").classList.add("hidden");
    $("dataStats").textContent = "Excel / TSV format";
    showPage("tables");
  } catch (err) { toast(err.message, true); }
  finally {
    button.disabled = false;
    button.innerHTML = "<span>＋</span>Create Table<span class='button-arrow'>→</span>";
  }
}

async function loadTables() {
  const target = $("tablesList");
  target.innerHTML = '<div class="empty-state">Loading tables...</div>';
  $("tableDetails").classList.add("hidden");
  try {
    const result = await api("/api/tables");
    if (!result.tables.length) {
      target.innerHTML = '<div class="empty-state">No tables yet. Go to Dashboard to create your first table.</div>';
      return;
    }
    target.innerHTML = result.tables.map(t => `
      <div class="table-item">
        <div><h3>▤ ${escapeHtml(t.name)}</h3><p>${t.rows} record(s) · ${t.columns.length} column(s): ${t.columns.map(escapeHtml).join(", ")}</p></div>
        <div class="table-actions">
          <button class="secondary-button" data-view="${escapeHtml(t.name)}">View</button>
          <button class="secondary-button" data-export="${escapeHtml(t.name)}">Export Excel</button>
          <button class="secondary-button" data-reimport="${escapeHtml(t.name)}">Re-import</button>
          <button class="danger-button" data-delete="${escapeHtml(t.name)}">Delete</button>
        </div>
      </div>`).join("");
    target.querySelectorAll("[data-view]").forEach(b => b.onclick = () => viewTable(b.dataset.view));
    target.querySelectorAll("[data-export]").forEach(b => b.onclick = () => exportTable(b.dataset.export));
    target.querySelectorAll("[data-reimport]").forEach(b => b.onclick = () => chooseReimport(b.dataset.reimport));
    target.querySelectorAll("[data-delete]").forEach(b => b.onclick = () => deleteTable(b.dataset.delete));
  } catch (err) { target.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`; }
}

async function viewTable(name) {
  try {
    const result = await api(`/api/tables/${encodeURIComponent(name)}`);
    const rows = result.rows.map(row => result.columns.map(c => row[c] ?? ""));
    $("tableDetails").classList.remove("hidden");
    $("tableDetails").innerHTML = `<div class="section-title"><div><h2>${escapeHtml(name)}</h2><p>Showing up to 500 records.</p></div><button class="secondary-button" id="closeDetails">Close</button></div>${renderTable(result.columns, rows, 500)}`;
    $("closeDetails").onclick = () => $("tableDetails").classList.add("hidden");
    $("tableDetails").scrollIntoView({behavior:"smooth"});
  } catch (err) { toast(err.message, true); }
}

async function exportTable(name) {
  try {
    const response = await fetch(`/api/export/${encodeURIComponent(name)}`);
    if (!response.ok) {
      const data = await response.json(); throw new Error(data.error || "Export failed");
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `${name}.xlsx`; a.click();
    URL.revokeObjectURL(url);
    toast(`Exported ${name}.xlsx`);
    loadHistory();
  } catch (err) { toast(err.message, true); }
}

function chooseReimport(name) {
  const input = document.createElement("input");
  input.type = "file"; input.accept = ".xlsx";
  input.onchange = async () => {
    if (!input.files.length) return;
    const form = new FormData(); form.append("file", input.files[0]);
    try {
      const result = await api(`/api/reimport/${encodeURIComponent(name)}`, {method:"POST", body:form});
      toast(result.message); loadTables(); loadHistory();
    } catch (err) { toast(err.message, true); }
  };
  input.click();
}

async function deleteTable(name) {
  if (!confirm(`Delete table '${name}' permanently? This cannot be undone.`)) return;
  try {
    const result = await api(`/api/tables/${encodeURIComponent(name)}`, {method:"DELETE"});
    toast(result.message); loadTables();
  } catch (err) { toast(err.message, true); }
}

async function loadHistory() {
  const target = $("historyList");
  target.innerHTML = '<div class="empty-state">Loading history...</div>';
  try {
    const result = await api("/api/history");
    if (!result.history.length) { target.innerHTML = '<div class="empty-state">No activity recorded yet.</div>'; return; }
    target.innerHTML = `<div class="history-row history-head"><span>TABLE</span><span>ACTION</span><span>ROWS</span><span>DATE</span></div>` +
      result.history.map(h => `<div class="history-row"><span>${escapeHtml(h.table_name)}</span><span>${escapeHtml(h.action)}</span><span>${h.rows_affected}</span><span>${escapeHtml(h.created_at)}</span></div>`).join("");
  } catch (err) { target.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`; }
}

function openGuide() {
  $("modalContent").innerHTML = `<h2>How to use DataForge</h2><p>Create a database table from spreadsheet data in a few steps:</p><ul><li>Open Excel and copy the entire range, including the header row.</li><li>In DataForge, enter a table name such as Student_Records.</li><li>Paste the copied cells into the spreadsheet data area.</li><li>Click Preview Data to check the rows and column names.</li><li>Click Create Table. DataForge creates the table and inserts the records.</li><li>Use My Tables to view or export it. For updating, export the table, edit values without changing the Record_ID or headers, and use Re-import.</li></ul><p style="margin-top:12px">Re-import updates matching rows only. It does not add or delete records.</p>`;
  $("modal").classList.remove("hidden");
}

$("previewButton").addEventListener("click", previewData);
$("createButton").addEventListener("click", createTable);
$("refreshTables").addEventListener("click", loadTables);
$("refreshHistory").addEventListener("click", loadHistory);
$("guideLink").addEventListener("click", e => {e.preventDefault(); openGuide();});
$("modalClose").addEventListener("click", () => $("modal").classList.add("hidden"));
$("modal").addEventListener("click", e => {if (e.target === $("modal")) $("modal").classList.add("hidden");});
$("excelData").addEventListener("input", () => {
  const lines = $("excelData").value.trim() ? $("excelData").value.trim().split(/\r?\n/).length : 0;
  $("dataStats").textContent = lines ? `${Math.max(0, lines - 1)} data row(s) detected` : "Excel / TSV format";
});

checkHealth();
setInterval(checkHealth, 15000);
