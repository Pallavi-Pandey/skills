package com.todo.app.service;

import com.todo.app.entity.Todo;
import com.todo.app.repository.TodoRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class TodoService {

    private final TodoRepository todoRepository;

    public TodoService(TodoRepository todoRepository) {
        this.todoRepository = todoRepository;
    }

    // Create Todo
    public Todo createTodo(Todo todo) {
        if (todo.getStatus() == null) {
            todo.setStatus("PENDING");
        }
        return todoRepository.save(todo);
    }

    // Get All Todos
    public List<Todo> getAllTodos() {
        return todoRepository.findAll();
    }

    // Get Todo By ID
    public Todo getTodoById(Long id) {
        return todoRepository.findById(id)
                .orElseThrow(() ->
                        new RuntimeException("Todo not found with ID: " + id));
    }

    // Update Todo
    public Todo updateTodo(Long id, Todo updatedTodo) {

        Todo existingTodo = getTodoById(id);

        existingTodo.setTitle(updatedTodo.getTitle());
        existingTodo.setDescription(updatedTodo.getDescription());
        existingTodo.setStatus(updatedTodo.getStatus());
        existingTodo.setDueDate(updatedTodo.getDueDate());

        return todoRepository.save(existingTodo);
    }

    // Delete Todo
    public void deleteTodo(Long id) {

        Todo existingTodo = getTodoById(id);

        todoRepository.delete(existingTodo);
    }
}
