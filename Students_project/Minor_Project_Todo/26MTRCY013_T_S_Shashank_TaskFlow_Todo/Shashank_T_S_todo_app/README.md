# TaskFlow — Full-Fledged To-Do & Task Manager

A clean, responsive, zero-dependency **To-Do & Task Management Web App** built with **HTML5**, **CSS3**, and **Vanilla ES6+ JavaScript**. Ready to upload straight to GitHub and deploy with GitHub Pages.

## Features

- **Full CRUD + Undo**: Create, edit, duplicate, complete, and delete tasks with an instant **Undo** toast notification.
- **Rich Task Details**: Priority levels (`Low`, `Medium`, `High`, `Urgent`), due dates with automatic overdue/today highlights, descriptions/notes, and starring for important tasks.
- **Subtasks & Progress Tracking**: Break complex tasks into checklist steps with live per-task progress bars and an overall completion meter.
- **Smart Views & Custom Categories**: Switch between **All Tasks**, **Today**, **Upcoming**, **Important**, and **Completed**, or organize by built-in and custom color-coded categories.
- **Search, Filter & Sort**: Instant live search across titles and notes, priority filter, and sorting by manual order, due date, priority, title, or creation date.
- **Drag-and-Drop Reordering**: Reorder tasks directly in Manual Order view.
- **Data Portability**: Export backups to **JSON** or **CSV**, and import tasks back from JSON.
- **Light / Dark Mode**: Automatic system preference detection plus one-click toggle that persists across sessions via `localStorage`.
- **Keyboard Shortcuts**:
  - `N` — New task modal
  - `/` — Focus search bar
  - `D` — Toggle dark / light theme
  - `Esc` — Close open modals or mobile menu

## Folder Structure

```text
taskflow-todo-app/
├── index.html          # Main semantic HTML5 entry point & modals
├── README.md           # Project documentation
├── LICENSE             # MIT License
├── .gitignore          # Common OS/editor ignore rules
├── assets/
│   └── favicon.svg     # App logo and browser favicon
├── css/
│   ├── styles.css      # Design system, layout grid, light/dark themes
│   └── components.css  # Task cards, subtasks, modals, buttons, toasts
└── js/
    ├── app.js          # App bootstrap, event wiring, shortcuts, drag-and-drop
    ├── store.js        # State management & localStorage persistence
    ├── ui.js           # DOM rendering, filtering, sorting, toast notifications
    └── utils.js        # Date helpers, ID generation, CSV/JSON export
```

## Run Locally

Because `index.html` uses ES Modules (`type="module"`), serve the folder with a quick local server instead of double-clicking the file directly:

- **VS Code**: Install **Live Server**, right-click `index.html`, and click **Open with Live Server**.
- **Python**:
  ```bash
  python3 -m http.server 8000
  ```
  Then open `http://localhost:8000` in your browser.
- **Node.js**:
  ```bash
  npx serve .
  ```

## Upload to GitHub & Deploy on GitHub Pages

1. Extract `taskflow-todo-app.zip`.
2. Create a new repository on GitHub (e.g., `taskflow-todo-app`).
3. Upload the files inside `taskflow-todo-app/`, or push via Git:
   ```bash
   cd taskflow-todo-app
   git init
   git add .
   git commit -m "Initial commit: TaskFlow to-do app"
   git branch -M main
   git remote add origin https://github.com/<your-username>/taskflow-todo-app.git
   git push -u origin main
   ```
4. To host it live for free: go to **Settings → Pages**, select **Deploy from a branch**, pick `main` / `/ (root)`, and click **Save**.

## License

Released under the [MIT License](LICENSE).
