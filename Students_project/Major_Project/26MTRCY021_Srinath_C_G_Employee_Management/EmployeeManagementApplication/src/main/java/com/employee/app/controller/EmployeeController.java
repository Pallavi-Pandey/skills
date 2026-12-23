package com.employee.app.controller;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.*;

import com.employee.app.entity.Employee;
import com.employee.app.service.EmployeeService;

import java.util.List;

@RestController
@RequestMapping("/api/employees")
public class EmployeeController {

	private final EmployeeService employeeService;

	public EmployeeController(EmployeeService employeeService) {
		this.employeeService = employeeService;
	}

	// Create employee
	@PostMapping
	public ResponseEntity<Employee> createEmployee(
			@RequestBody Employee employee) {

		return new ResponseEntity<>(
				employeeService.createEmployee(employee),
				HttpStatus.CREATED
		);
	}

	// Get all employees
	@GetMapping
	public ResponseEntity<List<Employee>> getAllEmployees() {

		return ResponseEntity.ok(
				employeeService.getAllEmployees()
		);
	}

	// Get employee by ID
	@GetMapping("/{id:\\d+}")
	public ResponseEntity<Employee> getEmployeeById(
			@PathVariable Long id) {

		return ResponseEntity.ok(
				employeeService.getEmployeeById(id)
		);
	}

	// Update employee
	@PutMapping("/{id}")
	public ResponseEntity<Employee> updateEmployee(
			@PathVariable Long id,
			@RequestBody Employee employee) {

		return ResponseEntity.ok(
				employeeService.updateEmployee(id, employee)
		);
	}

	// Delete employee
	@DeleteMapping("/{id}")
	public ResponseEntity<String> deleteEmployee(
			@PathVariable Long id) {

		employeeService.deleteEmployee(id);

		return ResponseEntity.ok(
				"Employee deleted successfully"
		);
	}

	// Search employee
	@GetMapping("/search")
	public ResponseEntity<List<Employee>> searchEmployees(
			@RequestParam String keyword) {

		return ResponseEntity.ok(
				employeeService.searchEmployees(keyword)
		);
	}

	// Filter by department
	@GetMapping("/department/{department}")
	public ResponseEntity<List<Employee>> getByDepartment(
			@PathVariable String department) {

		return ResponseEntity.ok(
				employeeService.getEmployeesByDepartment(department)
		);
	}
}
