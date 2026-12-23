const API_URL = "/api/employees";

// Get all employees
async function getEmployees() {

    try {
        const response = await fetch(API_URL);

        if (!response.ok) {
            throw new Error("Unable to fetch employees");
        }

        const employees = await response.json();

        displayEmployees(employees);

    } catch (error) {
        alert(error.message);
        console.error(error);
    }
}


// Display employee records
function displayEmployees(employees) {

    const table = document.getElementById("employeeTable");

    table.innerHTML = "";

    if (employees.length === 0) {
        table.innerHTML = `
            <tr>
                <td colspan="9">No employees found</td>
            </tr>
        `;
    }

    employees.forEach(employee => {

        const row = document.createElement("tr");

        const values = [
            employee.id,
            `${employee.firstName || ""} ${employee.lastName || ""}`,
            employee.email,
            employee.phone,
            employee.department,
            employee.designation,
            employee.salary,
            employee.status
        ];

        values.forEach((value, index) => {

            const cell = document.createElement("td");
            cell.textContent = value ?? "";

            if (index === 7) {
                cell.className =
                    value === "ACTIVE" ? "active" : "inactive";
            }

            row.appendChild(cell);
        });

        const actionCell = document.createElement("td");

        const editButton = document.createElement("button");
        editButton.textContent = "Edit";
        editButton.className = "edit-btn";
        editButton.onclick = () => editEmployee(employee);

        const deleteButton = document.createElement("button");
        deleteButton.textContent = "Delete";
        deleteButton.className = "delete-btn";
        deleteButton.onclick = () => deleteEmployee(employee.id);

        actionCell.appendChild(editButton);
        actionCell.appendChild(deleteButton);

        row.appendChild(actionCell);

        table.appendChild(row);

    });

    updateDashboard(employees);
}


// Dashboard counts
function updateDashboard(employees) {

    document.getElementById("totalEmployees").textContent =
        employees.length;

    document.getElementById("activeEmployees").textContent =
        employees.filter(e => e.status === "ACTIVE").length;

    document.getElementById("inactiveEmployees").textContent =
        employees.filter(e => e.status === "INACTIVE").length;
}


// Create or update employee
async function saveEmployee() {

    const id = document.getElementById("employeeId").value;

    const employee = {

        firstName: document.getElementById("firstName").value.trim(),
        lastName: document.getElementById("lastName").value.trim(),
        email: document.getElementById("email").value.trim(),
        phone: document.getElementById("phone").value.trim(),
        department: document.getElementById("department").value.trim(),
        designation: document.getElementById("designation").value.trim(),
        salary: document.getElementById("salary").value,
        joiningDate: document.getElementById("joiningDate").value || null,
        status: document.getElementById("status").value
    };

    if (!employee.firstName || !employee.email) {
        alert("First name and email are required");
        return;
    }

    if (!employee.salary || Number(employee.salary) < 0) {
        alert("Please enter a valid salary");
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

                body: JSON.stringify(employee)
            }
        );

        if (!response.ok) {
            const message = await response.text();
            throw new Error(message || "Unable to save employee");
        }

        alert(id
            ? "Employee updated successfully"
            : "Employee added successfully"
        );

        resetForm();
        await getEmployees();

    } catch (error) {
        alert(error.message);
    }
}


// Edit employee
function editEmployee(employee) {

    document.getElementById("employeeId").value = employee.id;

    document.getElementById("firstName").value =
        employee.firstName || "";

    document.getElementById("lastName").value =
        employee.lastName || "";

    document.getElementById("email").value =
        employee.email || "";

    document.getElementById("phone").value =
        employee.phone || "";

    document.getElementById("department").value =
        employee.department || "";

    document.getElementById("designation").value =
        employee.designation || "";

    document.getElementById("salary").value =
        employee.salary || "";

    document.getElementById("joiningDate").value =
        employee.joiningDate || "";

    document.getElementById("status").value =
        employee.status || "ACTIVE";

    document.getElementById("formHeading").textContent =
        "Update Employee";

    document.getElementById("saveBtn").textContent =
        "Update Employee";

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}


// Delete employee
async function deleteEmployee(id) {

    if (!confirm("Are you sure you want to delete this employee?")) {
        return;
    }

    try {

        const response = await fetch(`${API_URL}/${id}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Unable to delete employee");
        }

        alert("Employee deleted successfully");

        await getEmployees();

    } catch (error) {
        alert(error.message);
    }
}


// Search employee
async function searchEmployees() {

    const keyword = document.getElementById("searchInput")
        .value.trim();

    if (!keyword) {
        getEmployees();
        return;
    }

    try {

        const response = await fetch(
            `${API_URL}/search?keyword=${encodeURIComponent(keyword)}`
        );

        if (!response.ok) {
            throw new Error("Search failed");
        }

        const employees = await response.json();

        displayEmployees(employees);

    } catch (error) {
        alert(error.message);
    }
}


// Reset form
function resetForm() {

    document.getElementById("employeeId").value = "";

    document.querySelectorAll(".form-grid input").forEach(input => {
        input.value = "";
    });

    document.getElementById("status").value = "ACTIVE";

    document.getElementById("formHeading").textContent =
        "Add Employee";

    document.getElementById("saveBtn").textContent =
        "Add Employee";
}


// Load employees when page opens
getEmployees();