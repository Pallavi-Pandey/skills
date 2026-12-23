package com.employee.app.service;

import java.util.List;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import com.employee.app.entity.Employee;
import com.employee.app.exception.ResourceNotFoundException;
import com.employee.app.repository.EmployeeRepository;
import org.springframework.web.server.ResponseStatusException;

@Service // This means that this class is a service
public class EmployeeService {
	private final EmployeeRepository employeeRepository;

	public EmployeeService(EmployeeRepository employeeRepository) {
		this.employeeRepository = employeeRepository;
	}

	// Create employee
	public Employee createEmployee(Employee employee) {

		if (employee.getStatus() == null ||
				employee.getStatus().isBlank()) {
			employee.setStatus("ACTIVE");
		}

		return employeeRepository.save(employee);
	}

	// Get all employees
	public List<Employee> getAllEmployees() {
		return employeeRepository.findAll();
	}

	// Get employee by ID
	public Employee getEmployeeById(Long id) {

		return employeeRepository.findById(id)
				.orElseThrow(() ->
						new ResponseStatusException(
								HttpStatus.NOT_FOUND,
								"Employee not found with ID: " + id
						));
	}

	// Update employee
	public Employee updateEmployee(Long id, Employee employee) {

		Employee existing = getEmployeeById(id);

		existing.setFirstName(employee.getFirstName());
		existing.setLastName(employee.getLastName());
		existing.setEmail(employee.getEmail());
		existing.setPhone(employee.getPhone());
		existing.setDepartment(employee.getDepartment());
		existing.setDesignation(employee.getDesignation());
		existing.setSalary(employee.getSalary());
		existing.setJoiningDate(employee.getJoiningDate());
		existing.setStatus(employee.getStatus());

		return employeeRepository.save(existing);
	}

	// Delete employee
	public void deleteEmployee(Long id) {

		Employee existing = getEmployeeById(id);

		employeeRepository.delete(existing);
	}

	// Search employees
	public List<Employee> searchEmployees(String keyword) {

		return employeeRepository
				.findByFirstNameContainingIgnoreCaseOrLastNameContainingIgnoreCase(
						keyword, keyword);
	}

	// Filter by department
	public List<Employee> getEmployeesByDepartment(String department) {

		return employeeRepository.findByDepartmentIgnoreCase(department);
	}
}
