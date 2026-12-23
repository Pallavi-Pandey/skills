/**
 * TaskFlow — Main Application Controller
 */

import { store } from './store.js';
import {
  getFilteredTasks,
  renderCategoriesNav,
  renderCategorySelect,
  renderStats,
  renderTasks,
  showToast
} from './ui.js';
import { escapeHtml, generateId, getTodayISO, tasksToCSV, triggerDownload } from './utils.js';

const VIEW_TITLES = {
  all: ['All Tasks', 'Stay organized and get things done'],
  today: ['Today', 'Focus on tasks due today and any overdue items'],
  upcoming: ['Upcoming', 'Plan ahead for scheduled tasks'],
  starred: ['Important', 'High-attention tasks you starred'],
  completed: ['Completed', 'Review what you have accomplished']
};

const filters = {
  view: 'all',
  categoryId: null,
  priority: 'all',
  sort: 'manual',
  search: ''
};

let draftSubtasks = [];
let draggedTaskId = null;

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
}

function renderAll() {
  applyTheme(store.theme);
  renderStats(store.tasks);
  renderCategoriesNav(store.categories, store.tasks, filters.categoryId);

  const pageTitleEl = document.getElementById('pageTitle');
  const pageSubtitleEl = document.getElementById('pageSubtitle');

  if (filters.categoryId) {
    const cat = store.categories.find((c) => c.id === filters.categoryId);
    pageTitleEl.textContent = cat ? cat.name : 'Category';
    pageSubtitleEl.textContent = `Filtered by ${cat ? cat.name : 'category'}`;
  } else {
    const [title, subtitle] = VIEW_TITLES[filters.view] || VIEW_TITLES.all;
    pageTitleEl.textContent = title;
    pageSubtitleEl.textContent = subtitle;
  }

  document.querySelectorAll('#viewNavList .nav-item').forEach((btn) => {
    btn.classList.toggle('active', !filters.categoryId && btn.dataset.view === filters.view);
  });

  const filtered = getFilteredTasks(store.tasks, filters);
  renderTasks(filtered, store.categories, filters.sort === 'manual');
}

function renderSubtaskDrafts() {
  const list = document.getElementById('subtaskDraftList');
  list.innerHTML = draftSubtasks
    .map(
      (s, idx) => `
        <li class="subtask-draft-item">
          <span>${escapeHtml(s.title)}</span>
          <button type="button" class="action-btn delete" data-remove-sub="${idx}" aria-label="Remove subtask">&times;</button>
        </li>
      `
    )
    .join('');
}

function openTaskModal(task = null) {
  const modal = document.getElementById('taskModal');
  const isEdit = Boolean(task);

  document.getElementById('taskModalTitle').textContent = isEdit ? 'Edit Task' : 'New Task';
  document.getElementById('saveTaskBtn').textContent = isEdit ? 'Update Task' : 'Save Task';
  document.getElementById('taskIdInput').value = isEdit ? task.id : '';
  document.getElementById('taskTitleInput').value = isEdit ? task.title : '';
  document.getElementById('taskNotesInput').value = isEdit ? task.notes || '' : '';
  document.getElementById('taskPriorityInput').value = isEdit ? task.priority : 'medium';
  document.getElementById('taskDueDateInput').value = isEdit
    ? task.dueDate || ''
    : filters.view === 'today'
      ? getTodayISO()
      : '';
  document.getElementById('taskStarredInput').checked = isEdit ? Boolean(task.starred) : filters.view === 'starred';

  renderCategorySelect(store.categories, isEdit ? task.categoryId : filters.categoryId || store.categories[0]?.id);
  draftSubtasks = isEdit && Array.isArray(task.subtasks) ? task.subtasks.map((s) => ({ ...s })) : [];
  renderSubtaskDrafts();

  modal.classList.remove('hidden');
  document.getElementById('taskTitleInput').focus();
}

function closeTaskModal() {
  document.getElementById('taskModal').classList.add('hidden');
  document.getElementById('newSubtaskInput').value = '';
}

function openCategoryModal() {
  document.getElementById('categoryNameInput').value = '';
  document.getElementById('categoryModal').classList.remove('hidden');
  document.getElementById('categoryNameInput').focus();
}

function closeCategoryModal() {
  document.getElementById('categoryModal').classList.add('hidden');
}

function setSidebarOpen(isOpen) {
  document.getElementById('sidebar').classList.toggle('open', isOpen);
  document.getElementById('sidebarBackdrop').classList.toggle('active', isOpen);
}

function bindEvents() {
  store.subscribe(renderAll);

  // Mobile sidebar
  document.getElementById('openSidebarBtn').addEventListener('click', () => setSidebarOpen(true));
  document.getElementById('closeSidebarBtn').addEventListener('click', () => setSidebarOpen(false));
  document.getElementById('sidebarBackdrop').addEventListener('click', () => setSidebarOpen(false));

  // Smart views navigation
  document.getElementById('viewNavList').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-view]');
    if (!btn) return;
    filters.view = btn.dataset.view;
    filters.categoryId = null;
    setSidebarOpen(false);
    renderAll();
  });

  // Categories navigation
  document.getElementById('categoryNavList').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-category-id]');
    if (!btn) return;
    filters.categoryId = btn.dataset.categoryId;
    setSidebarOpen(false);
    renderAll();
  });

  // Modals open/close
  document.getElementById('openNewTaskBtn').addEventListener('click', () => openTaskModal());
  document.getElementById('emptyAddBtn').addEventListener('click', () => openTaskModal());
  document.getElementById('closeTaskModalBtn').addEventListener('click', closeTaskModal);
  document.getElementById('cancelTaskModalBtn').addEventListener('click', closeTaskModal);
  document.getElementById('taskModal').addEventListener('click', (e) => {
    if (e.target.id === 'taskModal') closeTaskModal();
  });

  document.getElementById('addCategoryBtn').addEventListener('click', openCategoryModal);
  document.getElementById('closeCategoryModalBtn').addEventListener('click', closeCategoryModal);
  document.getElementById('cancelCategoryModalBtn').addEventListener('click', closeCategoryModal);
  document.getElementById('categoryModal').addEventListener('click', (e) => {
    if (e.target.id === 'categoryModal') closeCategoryModal();
  });

  // Theme toggle
  document.getElementById('themeToggleBtn').addEventListener('click', () => {
    const next = store.toggleTheme();
    showToast(`Switched to ${next} mode`);
  });

  // Search, Filter & Sort
  document.getElementById('searchInput').addEventListener('input', (e) => {
    filters.search = e.target.value;
    renderAll();
  });

  document.getElementById('priorityFilter').addEventListener('change', (e) => {
    filters.priority = e.target.value;
    renderAll();
  });

  document.getElementById('sortSelect').addEventListener('change', (e) => {
    filters.sort = e.target.value;
    renderAll();
  });

  // Bulk actions
  document.getElementById('markAllDoneBtn').addEventListener('click', () => {
    const ids = getFilteredTasks(store.tasks, filters).map((t) => t.id);
    if (store.markAllCompleted(ids)) {
      showToast('Marked visible tasks as completed');
    } else {
      showToast('No pending tasks to complete');
    }
  });

  document.getElementById('clearCompletedBtn').addEventListener('click', () => {
    const removed = store.clearCompleted();
    if (removed > 0) {
      showToast(`Cleared ${removed} completed task${removed === 1 ? '' : 's'}`);
    } else {
      showToast('No completed tasks to clear');
    }
  });

  // Quick Add
  document.getElementById('quickAddForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const input = document.getElementById('quickAddInput');
    const title = input.value.trim();
    if (!title) return;

    store.addTask({
      title,
      priority: document.getElementById('quickPrioritySelect').value,
      dueDate: document.getElementById('quickDateInput').value || (filters.view === 'today' ? getTodayISO() : ''),
      categoryId: filters.categoryId || store.categories[0]?.id,
      starred: filters.view === 'starred'
    });

    input.value = '';
    showToast('Task added');
  });

  // Task Modal Form Submit
  document.getElementById('taskForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const id = document.getElementById('taskIdInput').value;
    const payload = {
      title: document.getElementById('taskTitleInput').value.trim(),
      notes: document.getElementById('taskNotesInput').value.trim(),
      priority: document.getElementById('taskPriorityInput').value,
      categoryId: document.getElementById('taskCategoryInput').value,
      dueDate: document.getElementById('taskDueDateInput').value,
      starred: document.getElementById('taskStarredInput').checked,
      subtasks: draftSubtasks
    };

    if (!payload.title) return;

    if (id) {
      store.updateTask(id, payload);
      showToast('Task updated');
    } else {
      store.addTask(payload);
      showToast('Task created');
    }
    closeTaskModal();
  });

  // Subtask Drafts inside modal
  const addSubtask = () => {
    const input = document.getElementById('newSubtaskInput');
    const title = input.value.trim();
    if (!title) return;
    draftSubtasks.push({ id: generateId('sub'), title, completed: false });
    input.value = '';
    renderSubtaskDrafts();
    input.focus();
  };

  document.getElementById('addSubtaskBtn').addEventListener('click', addSubtask);
  document.getElementById('newSubtaskInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      addSubtask();
    }
  });

  document.getElementById('subtaskDraftList').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-remove-sub]');
    if (!btn) return;
    draftSubtasks.splice(Number(btn.dataset.removeSub), 1);
    renderSubtaskDrafts();
  });

  // Category Form Submit
  document.getElementById('categoryForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const name = document.getElementById('categoryNameInput').value.trim();
    const color = document.getElementById('categoryColorInput').value;
    if (!name) return;
    store.addCategory(name, color);
    closeCategoryModal();
    showToast(`Category "${name}" added`);
  });

  // Task List Event Delegation
  const taskList = document.getElementById('taskList');

  taskList.addEventListener('click', (e) => {
    const card = e.target.closest('.task-card');
    if (!card) return;
    const id = card.dataset.id;
    const actionEl = e.target.closest('[data-action]');
    if (!actionEl) return;

    const action = actionEl.dataset.action;
    if (action === 'toggle-star') {
      store.toggleTaskStarred(id);
    } else if (action === 'edit') {
      const task = store.tasks.find((t) => t.id === id);
      if (task) openTaskModal(task);
    } else if (action === 'duplicate') {
      store.duplicateTask(id);
      showToast('Task duplicated');
    } else if (action === 'delete') {
      const removed = store.deleteTask(id);
      if (removed) {
        showToast('Task deleted', 'Undo', () => {
          store.undoDelete();
          showToast('Task restored');
        });
      }
    }
  });

  taskList.addEventListener('change', (e) => {
    const card = e.target.closest('.task-card');
    if (!card) return;
    const id = card.dataset.id;
    const action = e.target.dataset.action;

    if (action === 'toggle-complete') {
      store.toggleTaskCompleted(id);
    } else if (action === 'toggle-subtask') {
      store.toggleSubtask(id, e.target.dataset.subtaskId);
    }
  });

  // Drag & Drop Reordering
  taskList.addEventListener('dragstart', (e) => {
    if (filters.sort !== 'manual') return;
    const card = e.target.closest('.task-card');
    if (!card) return;
    draggedTaskId = card.dataset.id;
    card.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
  });

  taskList.addEventListener('dragend', (e) => {
    const card = e.target.closest('.task-card');
    if (card) card.classList.remove('dragging');
    document.querySelectorAll('.drag-over').forEach((el) => el.classList.remove('drag-over'));
    draggedTaskId = null;
  });

  taskList.addEventListener('dragover', (e) => {
    if (filters.sort !== 'manual' || !draggedTaskId) return;
    e.preventDefault();
    const card = e.target.closest('.task-card');
    if (!card || card.dataset.id === draggedTaskId) return;
    document.querySelectorAll('.drag-over').forEach((el) => el.classList.remove('drag-over'));
    card.classList.add('drag-over');
  });

  taskList.addEventListener('drop', (e) => {
    if (filters.sort !== 'manual' || !draggedTaskId) return;
    e.preventDefault();
    const card = e.target.closest('.task-card');
    if (!card || card.dataset.id === draggedTaskId) return;
    store.reorderTasks(draggedTaskId, card.dataset.id);
    card.classList.remove('drag-over');
  });

  // Export / Import
  document.getElementById('exportJsonBtn').addEventListener('click', () => {
    triggerDownload(`taskflow-backup-${getTodayISO()}.json`, store.exportJSON(), 'application/json');
    showToast('Exported JSON backup');
  });

  document.getElementById('exportCsvBtn').addEventListener('click', () => {
    triggerDownload(`taskflow-tasks-${getTodayISO()}.csv`, tasksToCSV(store.tasks, store.categories), 'text/csv;charset=utf-8;');
    showToast('Exported CSV spreadsheet');
  });

  document.getElementById('importFileInput').addEventListener('change', async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const count = store.importJSON(text);
      showToast(`Imported ${count} task${count === 1 ? '' : 's'}`);
    } catch (err) {
      showToast('Import failed: invalid JSON file');
      console.error(err);
    } finally {
      e.target.value = '';
    }
  });

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {
    const tag = document.activeElement?.tagName?.toLowerCase();
    const isTyping = ['input', 'textarea', 'select'].includes(tag);

    if (e.key === 'Escape') {
      closeTaskModal();
      closeCategoryModal();
      setSidebarOpen(false);
      return;
    }

    if (isTyping) return;

    if (e.key.toLowerCase() === 'n') {
      e.preventDefault();
      openTaskModal();
    } else if (e.key === '/') {
      e.preventDefault();
      document.getElementById('searchInput').focus();
    } else if (e.key.toLowerCase() === 'd') {
      const next = store.toggleTheme();
      showToast(`Switched to ${next} mode`);
    }
  });
}

// Bootstrap app
document.addEventListener('DOMContentLoaded', () => {
  bindEvents();
  renderAll();
});
