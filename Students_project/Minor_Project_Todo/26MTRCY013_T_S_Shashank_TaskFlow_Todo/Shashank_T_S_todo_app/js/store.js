/**
 * TaskFlow — State Management & LocalStorage Persistence
 */

import { generateId, getTodayISO } from './utils.js';

const STORAGE_KEY = 'taskflow_state_v1';

const DEFAULT_CATEGORIES = [
  { id: 'cat_personal', name: 'Personal', color: '#4f46e5' },
  { id: 'cat_work', name: 'Work', color: '#0ea5e9' },
  { id: 'cat_study', name: 'Study', color: '#8b5cf6' },
  { id: 'cat_health', name: 'Health', color: '#16a34a' },
  { id: 'cat_finance', name: 'Finance', color: '#d97706' }
];

function createStarterTasks() {
  const today = getTodayISO();
  return [
    {
      id: generateId('task'),
      title: 'Welcome to TaskFlow! Try completing or editing me',
      notes: 'Use subtasks, due dates, priority tags, and drag-and-drop to stay organized.',
      categoryId: 'cat_personal',
      priority: 'high',
      dueDate: today,
      starred: true,
      completed: false,
      subtasks: [
        { id: generateId('sub'), title: 'Check off this sample subtask', completed: false },
        { id: generateId('sub'), title: 'Try toggling Dark Mode (press D)', completed: false }
      ],
      createdAt: new Date().toISOString()
    },
    {
      id: generateId('task'),
      title: 'Upload project folder to GitHub',
      notes: 'Commit index.html, css/, js/, assets/, and README.md to your repository.',
      categoryId: 'cat_work',
      priority: 'medium',
      dueDate: today,
      starred: false,
      completed: false,
      subtasks: [],
      createdAt: new Date().toISOString()
    }
  ];
}

class TaskStore {
  constructor() {
    this.state = this.loadState();
    this.lastDeleted = null;
    this.listeners = new Set();
  }

  loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.tasks) && Array.isArray(parsed.categories)) {
          return {
            tasks: parsed.tasks,
            categories: parsed.categories.length ? parsed.categories : [...DEFAULT_CATEGORIES],
            theme: parsed.theme === 'dark' ? 'dark' : 'light'
          };
        }
      }
    } catch (err) {
      console.warn('Could not load saved tasks, starting fresh:', err);
    }

    const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)').matches;
    return {
      tasks: createStarterTasks(),
      categories: [...DEFAULT_CATEGORIES],
      theme: prefersDark ? 'dark' : 'light'
    };
  }

  saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.state));
    } catch (err) {
      console.error('Failed to save to localStorage:', err);
    }
  }

  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  notify() {
    this.saveState();
    this.listeners.forEach((fn) => fn(this.state));
  }

  get tasks() {
    return this.state.tasks;
  }

  get categories() {
    return this.state.categories;
  }

  get theme() {
    return this.state.theme;
  }

  toggleTheme() {
    this.state.theme = this.state.theme === 'dark' ? 'light' : 'dark';
    this.notify();
    return this.state.theme;
  }

  addTask(data) {
    const task = {
      id: generateId('task'),
      title: data.title.trim(),
      notes: (data.notes || '').trim(),
      categoryId: data.categoryId || this.state.categories[0]?.id || 'cat_personal',
      priority: data.priority || 'medium',
      dueDate: data.dueDate || '',
      starred: Boolean(data.starred),
      completed: false,
      subtasks: Array.isArray(data.subtasks) ? data.subtasks : [],
      createdAt: new Date().toISOString()
    };
    this.state.tasks.unshift(task);
    this.notify();
    return task;
  }

  updateTask(id, updates) {
    const idx = this.state.tasks.findIndex((t) => t.id === id);
    if (idx === -1) return null;
    this.state.tasks[idx] = { ...this.state.tasks[idx], ...updates };
    this.notify();
    return this.state.tasks[idx];
  }

  toggleTaskCompleted(id) {
    const task = this.state.tasks.find((t) => t.id === id);
    if (!task) return;
    task.completed = !task.completed;
    this.notify();
  }

  toggleTaskStarred(id) {
    const task = this.state.tasks.find((t) => t.id === id);
    if (!task) return;
    task.starred = !task.starred;
    this.notify();
  }

  toggleSubtask(taskId, subtaskId) {
    const task = this.state.tasks.find((t) => t.id === taskId);
    if (!task || !Array.isArray(task.subtasks)) return;
    const sub = task.subtasks.find((s) => s.id === subtaskId);
    if (!sub) return;
    sub.completed = !sub.completed;
    this.notify();
  }

  duplicateTask(id) {
    const task = this.state.tasks.find((t) => t.id === id);
    if (!task) return null;
    const copy = {
      ...task,
      id: generateId('task'),
      title: `${task.title} (Copy)`,
      completed: false,
      subtasks: (task.subtasks || []).map((s) => ({ ...s, id: generateId('sub'), completed: false })),
      createdAt: new Date().toISOString()
    };
    const idx = this.state.tasks.findIndex((t) => t.id === id);
    this.state.tasks.splice(idx + 1, 0, copy);
    this.notify();
    return copy;
  }

  deleteTask(id) {
    const idx = this.state.tasks.findIndex((t) => t.id === id);
    if (idx === -1) return null;
    const [removed] = this.state.tasks.splice(idx, 1);
    this.lastDeleted = { task: removed, index: idx };
    this.notify();
    return removed;
  }

  undoDelete() {
    if (!this.lastDeleted) return null;
    const { task, index } = this.lastDeleted;
    this.state.tasks.splice(Math.min(index, this.state.tasks.length), 0, task);
    this.lastDeleted = null;
    this.notify();
    return task;
  }

  reorderTasks(draggedId, targetId) {
    if (draggedId === targetId) return;
    const fromIdx = this.state.tasks.findIndex((t) => t.id === draggedId);
    const toIdx = this.state.tasks.findIndex((t) => t.id === targetId);
    if (fromIdx === -1 || toIdx === -1) return;
    const [moved] = this.state.tasks.splice(fromIdx, 1);
    this.state.tasks.splice(toIdx, 0, moved);
    this.notify();
  }

  markAllCompleted(filteredIds) {
    const idSet = new Set(filteredIds);
    let changed = false;
    this.state.tasks.forEach((t) => {
      if (idSet.has(t.id) && !t.completed) {
        t.completed = true;
        changed = true;
      }
    });
    if (changed) this.notify();
    return changed;
  }

  clearCompleted() {
    const before = this.state.tasks.length;
    this.state.tasks = this.state.tasks.filter((t) => !t.completed);
    const removedCount = before - this.state.tasks.length;
    if (removedCount > 0) this.notify();
    return removedCount;
  }

  addCategory(name, color) {
    const trimmed = name.trim();
    if (!trimmed) return null;
    const category = {
      id: generateId('cat'),
      name: trimmed,
      color: color || '#4f46e5'
    };
    this.state.categories.push(category);
    this.notify();
    return category;
  }

  exportJSON() {
    return JSON.stringify(
      {
        app: 'TaskFlow',
        version: 1,
        exportedAt: new Date().toISOString(),
        categories: this.state.categories,
        tasks: this.state.tasks
      },
      null,
      2
    );
  }

  importJSON(rawText) {
    const data = JSON.parse(rawText);
    const importedTasks = Array.isArray(data) ? data : data.tasks;
    if (!Array.isArray(importedTasks)) {
      throw new Error('Invalid JSON structure: expected a tasks array.');
    }

    if (Array.isArray(data.categories)) {
      const existingIds = new Set(this.state.categories.map((c) => c.id));
      data.categories.forEach((cat) => {
        if (cat?.id && cat?.name && !existingIds.has(cat.id)) {
          this.state.categories.push({
            id: cat.id,
            name: String(cat.name),
            color: cat.color || '#4f46e5'
          });
        }
      });
    }

    const existingTaskIds = new Set(this.state.tasks.map((t) => t.id));
    let added = 0;
    importedTasks.forEach((t) => {
      if (!t || !t.title) return;
      const id = t.id && !existingTaskIds.has(t.id) ? t.id : generateId('task');
      existingTaskIds.add(id);
      this.state.tasks.push({
        id,
        title: String(t.title),
        notes: String(t.notes || ''),
        categoryId: t.categoryId || this.state.categories[0]?.id || 'cat_personal',
        priority: ['low', 'medium', 'high', 'urgent'].includes(t.priority) ? t.priority : 'medium',
        dueDate: String(t.dueDate || ''),
        starred: Boolean(t.starred),
        completed: Boolean(t.completed),
        subtasks: Array.isArray(t.subtasks) ? t.subtasks : [],
        createdAt: t.createdAt || new Date().toISOString()
      });
      added++;
    });

    this.notify();
    return added;
  }
}

export const store = new TaskStore();
