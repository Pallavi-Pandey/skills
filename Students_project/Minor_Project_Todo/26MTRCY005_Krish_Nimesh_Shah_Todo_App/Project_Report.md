# Project Report: To-Do-List
## Focus Board — Eisenhower Matrix Task Manager

**Student:** Krish Shah  
**USN:** 26MTRCY005  
**Programme:** M.Tech Cybersecurity  
**Course:** Distributed Computing (25MTCSEDE52)  
**University:** JAIN (Deemed-to-be University)  
**Faculty:** Pallavi Pandey  
**Submission date:** 23 December 2026  
**Project repository:** https://github.com/playeron1/To-Do-List

## 1. Introduction

To-Do-List is a browser-based task management application presented in its user interface as **Focus Board**. It uses the Eisenhower Matrix to organize tasks into four categories according to urgency and importance: Do First, Schedule, Delegate and Eliminate. Users can create tasks, assign a category, track completion, remove tasks and move tasks between categories through drag-and-drop interaction.

The application is implemented as a client-side web application using HTML, CSS and vanilla JavaScript. Task data is stored in the browser's localStorage, so the application can retain tasks across page reloads in the same browser profile without requiring a backend service.

## 2. Problem Statement and Objectives

Users can accumulate tasks without a clear method for deciding what should be handled immediately, planned for later, delegated or removed. A simple list may not make priority distinctions visible. This project addresses that organization problem by presenting tasks in four separate priority quadrants.

The objectives are to:
- Provide a simple browser interface for creating and managing tasks.
- Classify each task into one of four Eisenhower Matrix quadrants.
- Allow users to mark tasks complete or incomplete.
- Allow deletion of an individual task and clearing of all completed tasks.
- Support drag-and-drop movement of tasks between quadrants.
- Persist task information in browser localStorage.

## 3. Technology Stack and System Design

**HTML5** defines the page structure, task input, priority selector, action buttons and four matrix quadrants. **CSS3** controls typography, colors, spacing, card layout, hover states, drag-over feedback and responsive behaviour. **Vanilla JavaScript** handles task creation, rendering, completion, deletion, category changes, drag-and-drop events and local persistence. The stylesheet imports DM Sans and Manrope from Google Fonts.

The application follows a client-side architecture. The browser loads `index.html`, which references `style.css` and `script.js`. JavaScript maintains an in-memory `tasks` array. When a task changes, the application serializes the array as JSON and stores it under the localStorage key `focus-board-tasks`. On startup, it reads and parses the saved value. No application server, external database, authentication service or application API is present in the supplied source.

Each task record contains an identifier, text, quadrant and checked status. The quadrant field determines which of the four task lists receives the rendered task. The unique identifier is generated from the current timestamp and a random hexadecimal suffix.

## 4. Implementation and Features

### Task creation and priority selection
The user enters a task in the text field and selects Do, Schedule, Delegate or Eliminate. The Add task button creates the task, and pressing Enter in the input field invokes the same operation. Input is trimmed; an empty or whitespace-only task is not added and the input receives focus. New tasks are inserted at the start of the task array.

### Eisenhower Matrix categories
- **Do First:** urgent and important tasks.
- **Schedule:** important but not urgent tasks.
- **Delegate:** urgent but not important tasks.
- **Eliminate:** tasks that are neither urgent nor important.

### Completion, deletion and clearing
Each rendered task includes a completion button and a delete button. Completion toggles the `checked` property and applies a strike-through visual style. Delete removes the selected task from the array. Clear completed removes all tasks whose checked property is true while preserving incomplete tasks.

### Drag-and-drop reclassification
Task items are marked draggable. Each quadrant handles drag-over, drag-leave and drop events. When a task is dropped on a different quadrant, its quadrant property is updated, the data is saved and the interface is rendered again.

### Browser persistence
The `loadTasks` function reads the `focus-board-tasks` localStorage item and parses it as JSON. If the stored value is not an array or parsing fails, the application starts with an empty task list. The `saveTasks` function serializes the current tasks array back to localStorage after supported changes. Stored data is local to the browser profile and is not automatically shared between devices or browsers.

### Responsive interface
The CSS uses media queries at 860px and 620px. At narrower widths, the task composer rearranges its controls and the matrix changes from a two-column grid to a single-column layout. The stylesheet also reduces quadrant and task-list minimum heights for smaller screens.

## 5. Testing and Observations

The supplied repository contains the application source and image assets. It does not include an automated test suite or recorded test output. The following are functional test scenarios derived from the implementation; they are presented as test cases, not as completed test results.

| Test scenario | Expected behaviour |
|---|---|
| Add a valid task | Task appears in the currently selected quadrant. |
| Press Enter in task input | Task creation is triggered. |
| Submit empty or whitespace-only input | No task is created; input receives focus. |
| Select each priority option | The selected option becomes active and is used for the next task. |
| Mark a task complete/incomplete | Checked state toggles and strike-through is applied or removed. |
| Delete a task | Only the selected task is removed. |
| Clear completed tasks | Completed tasks are removed; incomplete tasks remain. |
| Drag a task to another quadrant | Task category changes and it appears in the destination quadrant. |
| Reload the page | Previously saved tasks are loaded from localStorage. |

**Implementation observations and limitations:** the current project is a single-browser, client-side application. It does not provide cloud synchronization, multi-user collaboration, server-side storage, user accounts, due dates, reminders, task editing, search or automated tests. localStorage may be cleared by the user or browser. The source does not implement a server-side backup mechanism.

## 6. Conclusion and Future Scope

To-Do-List demonstrates a lightweight task-management workflow built with standard web technologies. Its main organizational feature is the Eisenhower Matrix, which separates tasks into four priority categories. The implementation supports task creation, completion tracking, deletion, clearing completed tasks, drag-and-drop reclassification and browser-based persistence. The application can be opened directly in a modern browser and does not require backend setup.

Potential future enhancements include task editing, due dates, reminders, search and filtering, improved keyboard and screen-reader accessibility, automated browser tests, optional account-based synchronization and a backend service for multi-device access.

**Individual contribution:** Krish Shah — project implementation and documentation. Adjust this statement if the work was shared with other contributors.

---
**End of Report**
