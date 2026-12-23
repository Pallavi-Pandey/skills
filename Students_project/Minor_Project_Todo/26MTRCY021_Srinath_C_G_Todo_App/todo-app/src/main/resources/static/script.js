const API_URL = "/api/todos";

// Get all todos
async function getTodos() {

    try {
        const response = await fetch(API_URL);

        if (!response.ok) {
            throw new Error("Failed to fetch todos");
        }

        const todos = await response.json();

        displayTodos(todos);

    } catch (error) {
        document.getElementById("todoList").innerHTML =
            "<p>Unable to load tasks. Check your server.</p>";

        console.error(error);
    }
}


// Display todos
function displayTodos(todos) {

    const todoList = document.getElementById("todoList");

    todoList.innerHTML = "";

    if (todos.length === 0) {
        todoList.innerHTML = "<p>No tasks available.</p>";
        return;
    }

    todos.forEach(todo => {

        const card = document.createElement("div");
        card.className = "todo-card";

        const heading = document.createElement("h3");
        heading.textContent = todo.title || "";

        const description = document.createElement("p");
        description.textContent = todo.description || "";

        const dueDate = document.createElement("p");
        dueDate.textContent = "Due Date: " + (todo.dueDate || "Not set");

        const status = document.createElement("span");
        status.className = "status";
        status.textContent = todo.status || "PENDING";

        const actions = document.createElement("div");
        actions.className = "todo-actions";

        const editBtn = document.createElement("button");
        editBtn.className = "edit-btn";
        editBtn.textContent = "Edit";
        editBtn.onclick = () => editTodo(todo);

        const deleteBtn = document.createElement("button");
        deleteBtn.className = "delete-btn";
        deleteBtn.textContent = "Delete";
        deleteBtn.onclick = () => deleteTodo(todo.id);

        actions.appendChild(editBtn);
        actions.appendChild(deleteBtn);

        card.appendChild(heading);
        card.appendChild(description);
        card.appendChild(dueDate);
        card.appendChild(status);
        card.appendChild(actions);

        todoList.appendChild(card);

    });
}


// Create or update todo
async function saveTodo() {

    const id = document.getElementById("todoId").value;

    const todo = {
        title: document.getElementById("title").value.trim(),
        description: document.getElementById("description").value.trim(),
        status: document.getElementById("status").value,
        dueDate: document.getElementById("dueDate").value || null
    };

    if (!todo.title) {
        alert("Please enter task title");
        return;
    }

    try {

        const response = await fetch(
            id ? `${API_URL}/${id}` : API_URL,
            {
                method: id ? "PUT" : "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(todo)
            }
        );

        if (!response.ok) {
            throw new Error("Unable to save todo");
        }

        alert(id ? "Todo updated successfully" : "Todo added successfully");

        resetForm();
        getTodos();

    } catch (error) {
        alert(error.message);
    }
}


// Load todo details into form
function editTodo(todo) {

    document.getElementById("todoId").value = todo.id;
    document.getElementById("title").value = todo.title;
    document.getElementById("description").value = todo.description;
    document.getElementById("status").value = todo.status;
    document.getElementById("dueDate").value = todo.dueDate || "";

    document.getElementById("saveBtn").textContent = "Update Todo";
}


// Delete todo
async function deleteTodo(id) {

    if (!confirm("Are you sure you want to delete this task?")) {
        return;
    }

    try {

        const response = await fetch(`${API_URL}/${id}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Unable to delete todo");
        }

        alert("Todo deleted successfully");

        getTodos();

    } catch (error) {
        alert(error.message);
    }
}


// Clear form
function resetForm() {

    document.getElementById("todoId").value = "";
    document.getElementById("title").value = "";
    document.getElementById("description").value = "";
    document.getElementById("status").value = "PENDING";
    document.getElementById("dueDate").value = "";

    document.getElementById("saveBtn").textContent = "Add Todo";
}


// Load tasks when page opens
getTodos();