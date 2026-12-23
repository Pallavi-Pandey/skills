/**
 * TaskFlow — Utility Helpers
 * Date formatting, unique IDs, HTML escaping, and import/export helpers.
 */

export function generateId(prefix = 'id') {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return `${prefix}_${crypto.randomUUID().slice(0, 8)}`;
  }
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

export function getTodayISO() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function isOverdue(dueDate, completed) {
  if (!dueDate || completed) return false;
  return dueDate < getTodayISO();
}

export function isDueToday(dueDate) {
  if (!dueDate) return false;
  return dueDate === getTodayISO();
}

export function isUpcoming(dueDate, completed) {
  if (!dueDate || completed) return false;
  return dueDate > getTodayISO();
}

export function formatDueDate(dueDate) {
  if (!dueDate) return '';
  const today = getTodayISO();
  if (dueDate === today) return 'Today';

  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const tomISO = `${tomorrow.getFullYear()}-${String(tomorrow.getMonth() + 1).padStart(2, '0')}-${String(tomorrow.getDate()).padStart(2, '0')}`;
  if (dueDate === tomISO) return 'Tomorrow';

  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  const yestISO = `${yesterday.getFullYear()}-${String(yesterday.getMonth() + 1).padStart(2, '0')}-${String(yesterday.getDate()).padStart(2, '0')}`;
  if (dueDate === yestISO) return 'Yesterday';

  const [y, m, d] = dueDate.split('-').map(Number);
  const dateObj = new Date(y, m - 1, d);
  return dateObj.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: y !== new Date().getFullYear() ? 'numeric' : undefined });
}

export function escapeHtml(str = '') {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export const PRIORITY_RANK = {
  urgent: 4,
  high: 3,
  medium: 2,
  low: 1
};

export function triggerDownload(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function tasksToCSV(tasks, categories) {
  const catMap = Object.fromEntries(categories.map((c) => [c.id, c.name]));
  const headers = ['ID', 'Title', 'Notes', 'Category', 'Priority', 'Due Date', 'Important', 'Completed', 'Subtasks Done', 'Subtasks Total', 'Created At'];
  const csvEscape = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;

  const rows = tasks.map((t) => {
    const subs = Array.isArray(t.subtasks) ? t.subtasks : [];
    const doneCount = subs.filter((s) => s.completed).length;
    return [
      t.id,
      t.title,
      t.notes || '',
      catMap[t.categoryId] || 'General',
      t.priority,
      t.dueDate || '',
      t.starred ? 'Yes' : 'No',
      t.completed ? 'Yes' : 'No',
      doneCount,
      subs.length,
      t.createdAt
    ].map(csvEscape).join(',');
  });

  return [headers.join(','), ...rows].join('\n');
}
