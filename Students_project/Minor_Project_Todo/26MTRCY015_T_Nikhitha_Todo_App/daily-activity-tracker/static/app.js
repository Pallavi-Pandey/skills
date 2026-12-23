const dateInput = document.getElementById("taskDate");
const form = document.getElementById("activityForm");
const list = document.getElementById("activityList");
const emptyState = document.getElementById("emptyState");
const message = document.getElementById("formMessage");

const today = new Date();
const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
dateInput.value = localToday;

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[ch]);
}

async function loadActivities() {
  const date = dateInput.value;
  document.getElementById("dayLabel").textContent = date;
  const [activities, summary] = await Promise.all([
    api(`/api/activities?date=${encodeURIComponent(date)}`),
    api(`/api/summary?date=${encodeURIComponent(date)}`)
  ]);
  document.getElementById("totalCount").textContent = summary.total;
  document.getElementById("completedCount").textContent = summary.completed;
  document.getElementById("pendingCount").textContent = summary.pending;
  list.innerHTML = activities.map(task => `
    <article class="task ${task.completed ? "done" : ""}">
      <input class="check" type="checkbox" ${task.completed ? "checked" : ""}
        aria-label="Mark ${escapeHtml(task.title)} complete" onchange="toggleTask(${task.id}, this.checked)">
      <div class="task-main">
        <div class="task-title">${escapeHtml(task.title)}</div>
        <div class="task-meta"><span class="tag">${escapeHtml(task.category)}</span>${escapeHtml(task.notes)}</div>
      </div>
      <div class="actions">
        <button class="small-btn" onclick="editTask(${task.id}, '${escapeHtml(task.title).replace(/'/g, "\\'")}', '${escapeHtml(task.category).replace(/'/g, "\\'")}', '${escapeHtml(task.notes).replace(/'/g, "\\'")}')">Edit</button>
        <button class="small-btn" onclick="deleteTask(${task.id})">Delete</button>
      </div>
    </article>`).join("");
  emptyState.classList.toggle("hidden", activities.length > 0);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  message.textContent = "";
  try {
    await api("/api/activities", {
      method: "POST",
      body: JSON.stringify({
        title: document.getElementById("title").value,
        category: document.getElementById("category").value,
        notes: document.getElementById("notes").value,
        activity_date: dateInput.value
      })
    });
    form.reset();
    document.getElementById("category").value = "Study";
    await loadActivities();
    document.getElementById("title").focus();
  } catch (error) { message.textContent = error.message; }
});

async function toggleTask(id, completed) {
  try { await api(`/api/activities/${id}`, {method:"PATCH", body:JSON.stringify({completed})}); await loadActivities(); }
  catch (error) { alert(error.message); }
}

async function editTask(id, oldTitle, oldCategory, oldNotes) {
  const title = prompt("Edit activity:", oldTitle);
  if (title === null) return;
  const category = prompt("Edit category:", oldCategory);
  if (category === null) return;
  const notes = prompt("Edit notes:", oldNotes);
  if (notes === null) return;
  try {
    await api(`/api/activities/${id}`, {method:"PATCH", body:JSON.stringify({title, category, notes})});
    await loadActivities();
  } catch (error) { alert(error.message); }
}

async function deleteTask(id) {
  if (!confirm("Delete this activity?")) return;
  try { await api(`/api/activities/${id}`, {method:"DELETE"}); await loadActivities(); }
  catch (error) { alert(error.message); }
}

dateInput.addEventListener("change", loadActivities);
loadActivities().catch(error => { message.textContent = error.message; });
