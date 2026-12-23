const inputBox = document.getElementById('input-box');
const addButton = document.getElementById('add-task');
const clearButton = document.getElementById('clear-completed');
const priorityOptions = document.querySelectorAll('.priority-option');
const quadrants = document.querySelectorAll('.quadrant');

let selectedQuadrant = 'do';
let tasks = loadTasks();

function loadTasks() {
    try {
        const savedTasks = JSON.parse(localStorage.getItem('focus-board-tasks'));
        if (Array.isArray(savedTasks)) {
            return savedTasks;
        }
    } catch (error) {
        console.warn('Could not load saved tasks.', error);
    }
    return [];
}

function saveTasks() {
    localStorage.setItem('focus-board-tasks', JSON.stringify(tasks));
}

function addTask() {
    const text = inputBox.value.trim();
    if (!text) {
        inputBox.focus();
        return;
    }

    tasks.unshift({
        id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        text,
        quadrant: selectedQuadrant,
        checked: false
    });

    inputBox.value = '';
    saveTasks();
    renderTasks();
}

function renderTasks() {
    document.querySelectorAll('.task-list').forEach(list => {
        list.replaceChildren();
    });

    const names = {
        do: 'Do',
        schedule: 'Schedule',
        delegate: 'Delegate',
        eliminate: 'Eliminate'
    };

    tasks.forEach(task => {
        const list = document.getElementById(`${task.quadrant}-list`);
        if (!list) return;

        const item = document.createElement('div');
        item.className = `task-item${task.checked ? ' checked' : ''}`;
        item.draggable = true;
        item.dataset.id = task.id;

        const checkButton = document.createElement('button');
        checkButton.type = 'button';
        checkButton.className = 'check-button';
        checkButton.setAttribute('aria-label', task.checked ? `Mark "${task.text}" incomplete` : `Mark "${task.text}" complete`);

        const text = document.createElement('span');
        text.className = 'task-text';
        text.textContent = task.text;

        const deleteButton = document.createElement('button');
        deleteButton.type = 'button';
        deleteButton.className = 'delete-button';
        deleteButton.setAttribute('aria-label', `Delete ${task.text}`);
        deleteButton.textContent = '\u00D7';

        item.append(checkButton, text, deleteButton);
        list.appendChild(item);

        item.addEventListener('dragstart', () => item.classList.add('dragging'));
        item.addEventListener('dragend', () => item.classList.remove('dragging'));
    });

    document.querySelectorAll('.task-list').forEach(list => {
        if (list.children.length === 0) {
            const quadrant = list.parentElement.dataset.quadrant;
            const empty = document.createElement('div');
            empty.className = 'empty-state';
            empty.textContent = `No ${names[quadrant].toLower()} tasks`;
            list.appendChild(empty);
        }
    });
}

priorityOptions.forEach(option => {
    option.addEventListener('click', () => {
        selectedQuadrant = option.dataset.quadrant;
        priorityOptions.forEach(item => item.classList.toggle('active', item === option));
    });
});

addButton.addEventListener('click', addTask);
inputBox.addEventListener('keydown', event => {
    if (event.key === 'Enter') addTask();
});

document.querySelector('.matrix').addEventListener('click', event => {
    const item = event.target.closest('.task-item');
    if (!item) return;

    const task = tasks.find(current => current.id === item.dataset.id);
    if (!task) return;

    if (event.target.classList.contains('check-button')) {
        task.checked = !task.checked;
    } else if (event.target.classList.contains('delete-button')) {
        tasks = tasks.filter(current => current.id !== task.id);
    } else {
        return;
    }

    saveTasks();
    renderTasks();
});

clearButton.addEventListener('click', () => {
    tasks = tasks.filter(task => !task.checked);
    saveTasks();
    renderTasks();
});

quadrants.forEach(quadrant => {
    quadrant.addEventListener('dragover', event => {
        event.preventDefault();
        quadrant.classList.add('drag-over');
    });

    quadrant.addEventListener('dragleave', () => {
        quadrant.classList.remove('drag-over');
    });

    quadrant.addEventListener('drop', event => {
        event.preventDefault();
        quadrant.classList.remove('drag-over');
        const draggingTask = document.querySelector('.task-item.dragging');
        if (!draggingTask) return;

        const task = tasks.find(current => current.id === draggingTask.dataset.id);
        if (!task) return;

        task.quadrant = quadrant.dataset.quadrant;
        saveTasks();
        renderTasks();
    });
});

renderTasks();