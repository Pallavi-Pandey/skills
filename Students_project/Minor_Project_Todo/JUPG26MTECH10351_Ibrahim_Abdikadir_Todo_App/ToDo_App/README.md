# To-Do App

A desktop to-do list app written in Python with tkinter.

**Student:** Ibrahim Abdikadir (26MTRCY024)
**Course:** Distributed Computing (25MTCSEDE52), M.Tech Cybersecurity, Semester I, JAIN (Deemed-to-be University)

## Features

- Add a task by typing it and pressing Enter
- Tick a task off by clicking its box
- Edit a task by double-clicking it (Enter saves, Esc cancels)
- Delete a task with ×, and undo the delete
- Filter by All, To do or Done, and search
- Clear all finished tasks at once
- Tasks are saved to `tasks.json`, so they are kept between runs

## Requirements

Python 3.8 or newer, with tkinter. Nothing needs to be installed with pip.

- **Windows and macOS:** tkinter comes with Python.
- **Linux:** run `sudo apt install python3-tk`.

## How to run

```bash
python3 todo_app.py
```

On Windows, use `python todo_app.py`.

## Code structure

| Part | Role |
|---|---|
| `TaskStore` | Data: add, toggle, edit, delete, restore, filter and search, and saving to `tasks.json` |
| `TodoApp` | Window: input box, filter buttons, search box, task list and undo bar |

Changes are written to a temporary file first and then renamed over `tasks.json`, so a crash can't leave a half-written file.

The project report (`../Project_Report.pdf`) is in the folder above this one.
