package com.todo.app.controller;

import com.todo.app.entity.Todo;
import com.todo.app.service.TodoService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/todos")
@CrossOrigin(origins = "*")
public class TodoController {

    private final TodoService todoService;

    public TodoController(TodoService todoService) {
        this.todoService = todoService;
    }

    // Create Todo
    @PostMapping
    public ResponseEntity<Todo> createTodo(
            @RequestBody Todo todo) {

        return new ResponseEntity<>(
                todoService.createTodo(todo),
                HttpStatus.CREATED
        );
    }

    // Get All Todos
    @GetMapping
    public ResponseEntity<List<Todo>> getAllTodos() {

        return ResponseEntity.ok(
                todoService.getAllTodos()
        );
    }

    // Get Todo By ID
    @GetMapping("/{id}")
    public ResponseEntity<Todo> getTodoById(
            @PathVariable Long id) {

        return ResponseEntity.ok(
                todoService.getTodoById(id)
        );
    }

    // Update Todo
    @PutMapping("/{id}")
    public ResponseEntity<Todo> updateTodo(
            @PathVariable Long id,
            @RequestBody Todo todo) {

        return ResponseEntity.ok(
                todoService.updateTodo(id, todo)
        );
    }

    // Delete Todo
    @DeleteMapping("/{id}")
    public ResponseEntity<String> deleteTodo(
            @PathVariable Long id) {

        todoService.deleteTodo(id);

        return ResponseEntity.ok("Todo deleted successfully");
    }
}
