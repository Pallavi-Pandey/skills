/**
 * TaskFlow — UI Rendering & Toast Notifications
 */

import {
  escapeHtml,
  formatDueDate,
  isDueToday,
  isOverdue,
  isUpcoming,
  PRIORITY_RANK
} from './utils.js';

export function getFilteredTasks(tasks, filters) {
  const query = filters.search.trim().toLowerCase();

  let list = tasks.filter((task) => {
    if (filters.view === 'today' && (!isDueToday(task.dueDate) && !isOverdue(task.dueDate, task.completed))) {
      return false;
    }
    if (filters.view === 'upcoming' && !isUpcoming(task.dueDate, task.completed)) {
      return false;
    }
    if (filters.view === 'starred' && !task.starred) {
      return false;
    }
    if (filters.view === 'completed' && !task.completed) {
      return false;
    }
    if (filters.categoryId && task.categoryId !== filters.categoryId) {
      return false;
    }
    if (filters.priority !== 'all' && task.priority !== filters.priority) {
      return false;
    }
    if (query) {
      const hay = `${task.title} ${task.notes || ''}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  if (filters.sort === 'dueDate') {
    list.sort((a, b) => {
      if (!a.dueDate && !b.dueDate) return 0;
      if (!a.dueDate) return 1;
      if (!b.dueDate) return -1;
      return a.dueDate.localeCompare(b.dueDate);
    });
  } else if (filters.sort === 'priority') {
    list.sort((a, b) => (PRIORITY_RANK[b.priority] || 0) - (PRIORITY_RANK[a.priority] || 0));
  } else if (filters.sort === 'title') {
    list.sort((a, b) => a.title.localeCompare(b.title));
  } else if (filters.sort === 'createdAt') {
    list.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  }

  return list;
}

export function renderCategoriesNav(categories, tasks, activeCategoryId) {
  const ul = document.getElementById('categoryNavList');
  ul.innerHTML = categories
    .map((cat) => {
      const count = tasks.filter((t) => t.categoryId === cat.id && !t.completed).length;
      const activeClass = activeCategoryId === cat.id ? 'active' : '';
      return `
        <li>
          <button class="nav-item ${activeClass}" data-category-id="${escapeHtml(cat.id)}">
            <span class="cat-dot" style="background: ${escapeHtml(cat.color)}"></span>
            <span>${escapeHtml(cat.name)}</span>
            <span class="nav-badge">${count}</span>
          </button>
        </li>
      `;
    })
    .join('');
}

export function renderCategorySelect(categories, selectedId) {
  const select = document.getElementById('taskCategoryInput');
  select.innerHTML = categories
    .map((cat) => `<option value="${escapeHtml(cat.id)}" ${cat.id === selectedId ? 'selected' : ''}>${escapeHtml(cat.name)}</option>`)
    .join('');
}

export function renderStats(tasks) {
  const total = tasks.length;
  const completed = tasks.filter((t) => t.completed).length;
  const active = total - completed;
  const today = tasks.filter((t) => !t.completed && isDueToday(t.dueDate)).length;
  const upcoming = tasks.filter((t) => isUpcoming(t.dueDate, t.completed)).length;
  const overdue = tasks.filter((t) => isOverdue(t.dueDate, t.completed)).length;
  const starred = tasks.filter((t) => t.starred).length;
  const pct = total === 0 ? 0 : Math.round((completed / total) * 100);

  document.getElementById('count-all').textContent = total;
  document.getElementById('count-today').textContent = today + overdue;
  document.getElementById('count-upcoming').textContent = upcoming;
  document.getElementById('count-starred').textContent = starred;
  document.getElementById('count-completed').textContent = completed;

  document.getElementById('statActive').textContent = active;
  document.getElementById('statToday').textContent = today;
  document.getElementById('statOverdue').textContent = overdue;
  document.getElementById('statCompleted').textContent = completed;

  document.getElementById('sidebarProgressPct').textContent = `${pct}%`;
  document.getElementById('sidebarProgressFill').style.width = `${pct}%`;
}

export function renderTasks(filteredTasks, categories, manualSortEnabled) {
  const listEl = document.getElementById('taskList');
  const emptyEl = document.getElementById('emptyState');

  if (filteredTasks.length === 0) {
    listEl.innerHTML = '';
    emptyEl.classList.remove('hidden');
    return;
  }

  emptyEl.classList.add('hidden');
  const catMap = Object.fromEntries(categories.map((c) => [c.id, c]));

  listEl.innerHTML = filteredTasks
    .map((task) => {
      const cat = catMap[task.categoryId];
      const overdue = isOverdue(task.dueDate, task.completed);
      const dueToday = isDueToday(task.dueDate);
      const dueLabel = formatDueDate(task.dueDate);
      const dueClass = overdue ? 'pill-overdue' : dueToday ? 'pill-today' : '';

      const subs = Array.isArray(task.subtasks) ? task.subtasks : [];
      const doneSubs = subs.filter((s) => s.completed).length;
      const subPct = subs.length ? Math.round((doneSubs / subs.length) * 100) : 0;

      const subtasksHtml = subs.length
        ? `
          <div class="subtasks-box">
            <div class="subtasks-progress">
              <span>${doneSubs}/${subs.length} subtasks</span>
              <div class="subtasks-bar"><div class="subtasks-bar-fill" style="width:${subPct}%"></div></div>
            </div>
            ${subs
              .map(
                (s) => `
                  <label class="subtask-item ${s.completed ? 'done' : ''}">
                    <input type="checkbox" data-action="toggle-subtask" data-subtask-id="${escapeHtml(s.id)}" ${s.completed ? 'checked' : ''} />
                    <span>${escapeHtml(s.title)}</span>
                  </label>
                `
              )
              .join('')}
          </div>
        `
        : '';

      return `
        <li class="task-card ${task.completed ? 'completed' : ''}" data-id="${escapeHtml(task.id)}" data-priority="${escapeHtml(task.priority)}" draggable="${manualSortEnabled}">
          <span class="drag-handle" title="${manualSortEnabled ? 'Drag to reorder' : 'Switch to Manual Order to drag'}" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="6" r="1.7"/><circle cx="15" cy="6" r="1.7"/><circle cx="9" cy="12" r="1.7"/><circle cx="15" cy="12" r="1.7"/><circle cx="9" cy="18" r="1.7"/><circle cx="15" cy="18" r="1.7"/></svg>
          </span>

          <label class="task-check" aria-label="Mark task complete">
            <input type="checkbox" data-action="toggle-complete" ${task.completed ? 'checked' : ''} />
            <span class="checkmark"></span>
          </label>

          <div class="task-body">
            <div class="task-title-row">
              <p class="task-title">${escapeHtml(task.title)}</p>
            </div>
            ${task.notes ? `<p class="task-notes">${escapeHtml(task.notes)}</p>` : ''}
            <div class="task-meta">
              <span class="pill pill-priority-${escapeHtml(task.priority)}">${escapeHtml(task.priority.charAt(0).toUpperCase() + task.priority.slice(1))}</span>
              ${cat ? `<span class="pill"><span class="cat-dot" style="background:${escapeHtml(cat.color)};width:8px;height:8px;"></span>${escapeHtml(cat.name)}</span>` : ''}
              ${dueLabel ? `<span class="pill ${dueClass}">${overdue ? 'Overdue · ' : ''}${escapeHtml(dueLabel)}</span>` : ''}
            </div>
            ${subtasksHtml}
          </div>

          <div class="task-actions">
            <button class="action-btn ${task.starred ? 'starred' : ''}" data-action="toggle-star" title="${task.starred ? 'Remove star' : 'Mark important'}" aria-label="Star task">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="${task.starred ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
            </button>
            <button class="action-btn" data-action="edit" title="Edit task" aria-label="Edit task">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
            </button>
            <button class="action-btn" data-action="duplicate" title="Duplicate task" aria-label="Duplicate task">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            </button>
            <button class="action-btn delete" data-action="delete" title="Delete task" aria-label="Delete task">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
            </button>
          </div>
        </li>
      `;
    })
    .join('');
}

export function showToast(message, actionLabel = null, onAction = null, duration = 3600) {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = 'toast';

  const span = document.createElement('span');
  span.textContent = message;
  toast.appendChild(span);

  if (actionLabel && typeof onAction === 'function') {
    const btn = document.createElement('button');
    btn.className = 'toast-action';
    btn.textContent = actionLabel;
    btn.addEventListener('click', () => {
      onAction();
      toast.remove();
    });
    toast.appendChild(btn);
  }

  container.appendChild(toast);
  setTimeout(() => toast.remove(), duration);
}
