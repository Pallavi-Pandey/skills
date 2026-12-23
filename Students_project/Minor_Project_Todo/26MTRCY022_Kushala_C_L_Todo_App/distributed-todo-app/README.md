# Daylist - Distributed To-Do App

A simple full-stack to-do application built for the **Distributed Computing (25MTCSEDE52)** assignment. It demonstrates a browser client communicating with a server through HTTP REST API requests. The server validates requests and persists the shared task list in a JSON file.

## Features

- Add a task with a title (up to 120 characters).
- Mark tasks as active or completed.
- Delete tasks.
- Filter the list by All, Active, and Completed.
- Display the number of remaining and total tasks.
- Show connection status and readable error messages.
- Store tasks on the server so they remain after a server restart.
- Automated API test for create, read, update, delete, validation, and persistence.

## Technology

- Front end: HTML5, CSS3, vanilla JavaScript, Fetch API.
- Back end: Node.js built-in HTTP server.
- Communication: HTTP with JSON request/response bodies.
- Storage: server-side JSON file (`data/tasks.json`).
- No third-party runtime packages are required; the project uses Node.js built-in modules.
- Testing: Node.js built-in test runner and `fetch`.

## Requirements

- Node.js 18 or newer (Node.js 20 or 22 LTS is recommended).
- Visual Studio Code.
- No package installation or internet connection is required to run the app.

## Run in Visual Studio Code

1. Download and extract the project ZIP file.
2. Open Visual Studio Code.
3. Select **File -> Open Folder** and choose the extracted `distributed-todo-app` folder.
4. Open **Terminal -> New Terminal**.
5. Confirm Node.js is installed:

   ```bash
   node --version
   npm --version
   ```

6. Start the server:

   ```bash
   npm start
   ```

7. Open this address in a browser: **http://localhost:3000**.
8. Add, complete, filter, and delete tasks. Tasks are saved in `data/tasks.json` on the server.
9. To stop the server, click the terminal and press **Ctrl + C**.


### Optional: demonstrate across two devices on the same Wi-Fi

1. Start the server on the computer that contains the project using `npm start`.
2. On that computer, open Command Prompt and run `ipconfig` (Windows) or `ip addr` (Linux) to find its local IPv4 address.
3. Connect a second laptop or phone to the same Wi-Fi network and open `http://SERVER-IP:3000` in its browser, replacing `SERVER-IP` with the host computer's IPv4 address.
4. If the page cannot be reached, allow Node.js / inbound TCP port 3000 through the host computer's firewall.

The browser on the second device sends its API requests to the same server, which demonstrates client-server communication across devices on a local network.

### Development mode

To restart the server automatically when server files change, run:

```bash
npm run dev
```

## Test the project

In a second VS Code terminal, run:

```bash
npm test
```

The automated test checks the health endpoint, initial task list, invalid input response (HTTP 400), task creation (HTTP 201), completion update, deletion, and file persistence.

You can also open **http://localhost:3000/api/health** to check whether the server is responding.

## Push the project to GitHub

1. Sign in to GitHub and create a new repository named `distributed-todo-app`.
2. Keep the new repository empty (do not add a README, license, or `.gitignore`, because these are already in this project).
3. In the VS Code terminal, make sure you are inside the extracted project folder and run:

   ```bash
   git init
   git add .
   git commit -m "Initial commit: distributed to-do app"
   git branch -M main
   git remote add origin https://github.com/YOUR-GITHUB-USERNAME/distributed-todo-app.git
   git push -u origin main
   ```

4. Replace `YOUR-GITHUB-USERNAME` with your GitHub username before running the `git remote add` command.
5. Refresh the GitHub repository page and verify that `server.js`, `public/`, `tests/`, `README.md`, and `package.json` are visible.
6. Copy the repository URL and paste it into the **Code link (GitHub)** field in the report.

If Git reports that `origin` already exists, use:

```bash
git remote set-url origin https://github.com/YOUR-GITHUB-USERNAME/distributed-todo-app.git
```

## Project structure

```text
distributed-todo-app/
├── data/
│   └── .gitkeep
├── public/
│   ├── app.js
│   ├── index.html
│   └── styles.css
├── tests/
│   └── api.test.js
├── .gitignore
├── package.json
├── README.md
├── Project_Report_Daylist.docx
└── server.js
```

## REST API

| Method | Endpoint | Purpose | Success response |
|---|---|---|---|
| GET | `/api/health` | Check server availability | `200 OK` |
| GET | `/api/tasks` | Retrieve all tasks | `200 OK` |
| POST | `/api/tasks` | Create a task | `201 Created` |
| PATCH | `/api/tasks/:id` | Change task completion status | `200 OK` |
| DELETE | `/api/tasks/:id` | Delete a task | `204 No Content` |

Invalid task titles and invalid update data return `400 Bad Request`. A task ID that does not exist returns `404 Not Found`.

## Distributed Computing connection

The browser and the Node.js server are separate components that communicate over HTTP, even when both run on the same computer during the demonstration. The browser sends requests and displays responses; the server uses Node.js HTTP handling to validate requests, manage task operations, and store data. This is a small client-server demonstration of network communication, service separation, request/response processing, and persistence. It is not a multi-server cluster or a cloud deployment.

## Documentation images

The `docs/` folder contains the architecture diagram and representative interface/validation previews used in the report. The app itself can be run locally using the steps above; capture a fresh browser screenshot from your own run if your faculty requires live execution evidence.
