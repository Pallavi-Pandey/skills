const taskForm = document.querySelector('#task-form');
const taskInput = document.querySelector('#task-input');
const taskList = document.querySelector('#task-list');
const message = document.querySelector('#message');
const remainingCount = document.querySelector('#remaining-count');
const totalCount = document.querySelector('#total-count');
const serverStatus = document.querySelector('#server-status');
const serverStatusText = document.querySelector('#server-status-text');
const filterButtons = document.querySelectorAll('[data-filter]');

let tasks = [];
let currentFilter = 'all';

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) }
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(result.error || `Request failed with status ${response.status}.`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function showMessage(text = '') {
  message.textContent = text;
}

function setServerStatus(isOnline) {
  serverStatus.classList.toggle('online', isOnline);
  serverStatus.classList.toggle('offline', !isOnline);
  serverStatusText.textContent = isOnline ? 'Server connected' : 'Server unavailable';
}

function getVisibleTasks() {
  if (currentFilter === 'active') return tasks.filter((task) => !task.completed);
  if (currentFilter === 'completed') return tasks.filter((task) => task.completed);
  return tasks;
}

function createTaskElement(task) {
  const item = document.createElement('li');
  item.className = `task-item${task.completed ? ' is-completed' : ''}`;

  const completeButton = document.createElement('button');
  completeButton.className = 'complete-button';
  completeButton.type = 'button';
  completeButton.setAttribute('aria-label', task.completed ? 'Mark task active' : 'Mark task completed');
  completeButton.textContent = task.completed ? '✓' : '';
  completeButton.addEventListener('click', () => updateTask(task.id, !task.completed));

  const title = document.createElement('span');
  title.className = 'task-title';
  title.textContent = task.title;

  const deleteButton = document.createElement('button');
  deleteButton.className = 'delete-button';
  deleteButton.type = 'button';
  deleteButton.setAttribute('aria-label', `Delete ${task.title}`);
  deleteButton.textContent = '×';
  deleteButton.addEventListener('click', () => deleteTask(task.id));

  item.append(completeButton, title, deleteButton);
  return item;
}

function renderTasks() {
  const visibleTasks = getVisibleTasks();
  taskList.replaceChildren();
  remainingCount.textContent = String(tasks.filter((task) => !task.completed).length);
  totalCount.textContent = `${tasks.length} ${tasks.length === 1 ? 'task' : 'tasks'}`;

  if (visibleTasks.length === 0) {
    const empty = document.createElement('li');
    empty.className = 'empty-state';
    const content = document.createElement('div');
    const heading = document.createElement('strong');
    heading.textContent = tasks.length === 0 ? 'Your list is clear.' : 'Nothing in this view.';
    const supporting = document.createElement('span');
    supporting.textContent = tasks.length === 0 ? 'Add a task above to get started.' : 'Try another filter to see your tasks.';
    content.append(heading, supporting);
    empty.append(content);
    taskList.append(empty);
    return;
  }

  visibleTasks.forEach((task) => taskList.append(createTaskElement(task)));
}

async function loadTasks() {
  try {
    tasks = await apiRequest('/api/tasks');
    setServerStatus(true);
    renderTasks();
  } catch (error) {
    setServerStatus(false);
    showMessage(`Could not load tasks: ${error.message}`);
    taskList.innerHTML = '<li class="empty-state">Start the server and refresh this page.</li>';
  }
}

async function addTask(title) {
  const newTask = await apiRequest('/api/tasks', {
    method: 'POST',
    body: JSON.stringify({ title })
  });
  tasks.unshift(newTask);
  renderTasks();
}

async function updateTask(id, completed) {
  showMessage();
  try {
    const updatedTask = await apiRequest(`/api/tasks/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ completed })
    });
    tasks = tasks.map((task) => task.id === id ? updatedTask : task);
    renderTasks();
  } catch (error) {
    showMessage(error.message);
  }
}

async function deleteTask(id) {
  showMessage();
  try {
    await apiRequest(`/api/tasks/${encodeURIComponent(id)}`, { method: 'DELETE' });
    tasks = tasks.filter((task) => task.id !== id);
    renderTasks();
  } catch (error) {
    showMessage(error.message);
  }
}

taskForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = taskInput.value.trim();
  if (!title) {
    showMessage('Please enter a task before adding.');
    taskInput.focus();
    return;
  }
  if (title.length > 120) {
    showMessage('Task title must be 120 characters or fewer.');
    return;
  }

  showMessage();
  const submitButton = taskForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  try {
    await addTask(title);
    taskInput.value = '';
    taskInput.focus();
    showMessage();
  } catch (error) {
    showMessage(`Could not save task: ${error.message}`);
  } finally {
    submitButton.disabled = false;
  }
});

filterButtons.forEach((button) => {
  button.addEventListener('click', () => {
    currentFilter = button.dataset.filter;
    filterButtons.forEach((filterButton) => {
      const isActive = filterButton === button;
      filterButton.classList.toggle('active', isActive);
      filterButton.setAttribute('aria-pressed', String(isActive));
    });
    renderTasks();
  });
});

loadTasks();
