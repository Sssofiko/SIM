const labels = {
  category: { access: "Доступ", availability: "Доступность", configuration: "Конфигурация", other: "Другое" },
  severity: { low: "Низкая", medium: "Средняя", high: "Высокая", critical: "Критичная" },
  status: { new: "Новый", in_progress: "В работе", resolved: "Решён" },
  event: { "incident.created": "Создан", "incident.updated": "Изменён", "incident.deleted": "Удалён" }
};

const elements = {
  status: document.getElementById("api-status"),
  notice: document.getElementById("notice"),
  incidentsView: document.getElementById("incidents-view"),
  auditView: document.getElementById("audit-view"),
  incidentsTab: document.getElementById("incidents-tab"),
  auditTab: document.getElementById("audit-tab"),
  incidentsBody: document.getElementById("incidents-body"),
  auditBody: document.getElementById("audit-body"),
  empty: document.getElementById("empty-state"),
  auditEmpty: document.getElementById("audit-empty"),
  search: document.getElementById("search-input"),
  filter: document.getElementById("status-filter"),
  formDialog: document.getElementById("form-dialog"),
  detailDialog: document.getElementById("detail-dialog"),
  deleteDialog: document.getElementById("delete-dialog"),
  form: document.getElementById("incident-form")
};

let incidents = [];
let selectedIncident = null;
let editingId = null;

function showNotice(message, isError) {
  elements.notice.textContent = message;
  elements.notice.className = isError ? "notice error" : "notice success";
  elements.notice.hidden = false;
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Ошибка HTTP " + response.status;
    throw new Error(detail);
  }
  return data;
}

function dateLabel(value) {
  return new Intl.DateTimeFormat("ru-RU", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}

function cell(row, value, label) {
  const item = document.createElement("td");
  item.textContent = String(value);
  if (label) item.dataset.label = label;
  row.append(item);
  return item;
}

function badgeCell(row, value, label, className) {
  const item = cell(row, "", label);
  const badge = document.createElement("span");
  badge.className = "badge " + className;
  badge.textContent = value;
  item.append(badge);
}

function renderIncidents() {
  const query = elements.search.value.trim().toLocaleLowerCase("ru");
  const status = elements.filter.value;
  const filtered = incidents.filter((item) => {
    const matchesText = !query || String(item.id).includes(query) || item.title.toLocaleLowerCase("ru").includes(query);
    return matchesText && (!status || item.status === status);
  });

  elements.incidentsBody.replaceChildren();
  filtered.forEach((item) => {
    const row = document.createElement("tr");
    cell(row, "#" + item.id, "ID");
    const titleCell = document.createElement("td");
    titleCell.dataset.label = "Название";
    const link = document.createElement("button");
    link.type = "button";
    link.className = "text-link";
    link.textContent = item.title;
    link.addEventListener("click", () => openDetail(item.id));
    titleCell.append(link);
    row.append(titleCell);
    cell(row, labels.category[item.category] || item.category, "Категория");
    badgeCell(row, labels.severity[item.severity] || item.severity, "Критичность", "severity-" + item.severity);
    badgeCell(row, labels.status[item.status] || item.status, "Статус", "status-" + item.status);
    cell(row, dateLabel(item.updated_at), "Изменён");
    elements.incidentsBody.append(row);
  });
  elements.empty.hidden = filtered.length !== 0;
  document.getElementById("total-count").textContent = String(incidents.length);
  document.getElementById("active-count").textContent = String(incidents.filter((item) => item.status !== "resolved").length);
  document.getElementById("critical-count").textContent = String(incidents.filter((item) => item.severity === "critical").length);
}

async function loadIncidents() {
  try {
    incidents = await api("/api/incidents");
    renderIncidents();
  } catch (error) {
    showNotice("Не удалось загрузить инциденты: " + error.message, true);
  }
}

async function loadAudit() {
  try {
    const events = await api("/api/audit");
    elements.auditBody.replaceChildren();
    events.forEach((event) => {
      const row = document.createElement("tr");
      cell(row, dateLabel(event.processed_at), "Время обработки");
      cell(row, "#" + event.incident_id, "Инцидент");
      cell(row, labels.event[event.event_type] || event.event_type, "Событие");
      let change = "—";
      if (event.event_type === "incident.updated") {
        const before = event.payload.previous_status;
        const after = event.payload.incident && event.payload.incident.status;
        if (before && after && before !== after) {
          change = (labels.status[before] || before) + " → " + (labels.status[after] || after);
        }
      }
      cell(row, change, "Изменение");
      elements.auditBody.append(row);
    });
    elements.auditEmpty.hidden = events.length !== 0;
  } catch (error) {
    showNotice("Не удалось загрузить журнал: " + error.message, true);
  }
}

function showTab(tab) {
  const audit = tab === "audit";
  elements.incidentsView.hidden = audit;
  elements.auditView.hidden = !audit;
  elements.incidentsTab.classList.toggle("active", !audit);
  elements.auditTab.classList.toggle("active", audit);
  elements.incidentsTab.toggleAttribute("aria-current", !audit);
  elements.auditTab.toggleAttribute("aria-current", audit);
  if (audit) loadAudit();
}

function openForm(item) {
  editingId = item ? item.id : null;
  document.getElementById("form-title").textContent = item ? "Изменить инцидент #" + item.id : "Новый инцидент";
  document.getElementById("title-field").value = item ? item.title : "";
  document.getElementById("description-field").value = item ? item.description : "";
  document.getElementById("category-field").value = item ? item.category : "access";
  document.getElementById("severity-field").value = item ? item.severity : "medium";
  document.getElementById("status-field").value = item ? item.status : "new";
  document.getElementById("status-field-wrap").hidden = !item;
  elements.formDialog.showModal();
}

async function openDetail(id) {
  try {
    selectedIncident = await api("/api/incidents/" + id);
    const item = selectedIncident;
    document.getElementById("detail-title").textContent = item.title;
    document.getElementById("detail-description").textContent = item.description;
    document.getElementById("detail-id").textContent = "#" + item.id;
    document.getElementById("detail-category").textContent = labels.category[item.category];
    document.getElementById("detail-severity").textContent = labels.severity[item.severity];
    document.getElementById("detail-status").textContent = labels.status[item.status];
    document.getElementById("detail-created").textContent = dateLabel(item.created_at);
    document.getElementById("detail-updated").textContent = dateLabel(item.updated_at);
    elements.detailDialog.showModal();
  } catch (error) {
    showNotice("Не удалось открыть карточку: " + error.message, true);
  }
}

elements.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const save = document.getElementById("save-button");
  save.disabled = true;
  const data = {
    title: document.getElementById("title-field").value.trim(),
    description: document.getElementById("description-field").value.trim(),
    category: document.getElementById("category-field").value,
    severity: document.getElementById("severity-field").value
  };
  if (editingId !== null) data.status = document.getElementById("status-field").value;
  try {
    const path = editingId === null ? "/api/incidents" : "/api/incidents/" + editingId;
    const method = editingId === null ? "POST" : "PATCH";
    await api(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
    elements.formDialog.close();
    showNotice(editingId === null ? "Инцидент создан. Событие сохранено для обработки." : "Инцидент изменён. Событие сохранено для обработки.", false);
    await loadIncidents();
    setTimeout(loadAudit, 1500);
  } catch (error) {
    showNotice("Не удалось сохранить инцидент: " + error.message, true);
  } finally {
    save.disabled = false;
  }
});

document.getElementById("delete-button").addEventListener("click", () => {
  if (!selectedIncident) return;
  document.getElementById("delete-message").textContent = "Удалить инцидент #" + selectedIncident.id + "? Запись останется в журнале событий.";
  elements.deleteDialog.showModal();
});

document.getElementById("confirm-delete").addEventListener("click", async () => {
  if (!selectedIncident) return;
  const button = document.getElementById("confirm-delete");
  button.disabled = true;
  try {
    await api("/api/incidents/" + selectedIncident.id, { method: "DELETE" });
    elements.deleteDialog.close();
    elements.detailDialog.close();
    showNotice("Инцидент удалён. Запись в журнале сохранится.", false);
    await loadIncidents();
    setTimeout(loadAudit, 1500);
  } catch (error) {
    showNotice("Не удалось удалить инцидент: " + error.message, true);
  } finally {
    button.disabled = false;
  }
});

document.getElementById("edit-button").addEventListener("click", () => {
  if (!selectedIncident) return;
  elements.detailDialog.close();
  openForm(selectedIncident);
});
document.getElementById("new-button").addEventListener("click", () => openForm(null));
document.getElementById("refresh-incidents").addEventListener("click", loadIncidents);
document.getElementById("refresh-audit").addEventListener("click", loadAudit);
elements.search.addEventListener("input", renderIncidents);
elements.filter.addEventListener("change", renderIncidents);
elements.incidentsTab.addEventListener("click", () => showTab("incidents"));
elements.auditTab.addEventListener("click", () => showTab("audit"));
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => document.getElementById(button.dataset.close).close());
});

api("/api/health").then(() => {
  elements.status.textContent = "API работает";
  elements.status.classList.add("ok");
}).catch(() => {
  elements.status.textContent = "API недоступен";
  elements.status.classList.add("error");
});
loadIncidents();
