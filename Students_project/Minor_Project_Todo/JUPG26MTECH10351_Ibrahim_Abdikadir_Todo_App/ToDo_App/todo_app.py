"""To-do app in Python (tkinter, standard library only).

Run:  python3 todo_app.py

Features: add, tick off, edit (double-click), delete with undo,
filter (All / To do / Done), search, clear finished tasks.
Tasks are saved to tasks.json next to this file.
"""
import json
import os
import time
import tkinter as tk
from tkinter import ttk

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.json")

BLUE, RED, AMBER, DIM, INK, BG, SOFT = "#0a5cff", "#e6261f", "#ffb400", "#5b6270", "#111111", "#ffffff", "#eef3ff"


# ---------------------------------------------------------------- data

class TaskStore:
    """Keeps the task list and saves it to a JSON file."""

    def __init__(self, path=DATA_FILE):
        self.path = path
        self.tasks = self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.tasks, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)            # never leaves a half-written file

    def add(self, text):
        task = {"id": f"{time.time_ns():x}", "text": text, "done": False, "created": time.time()}
        self.tasks.insert(0, task)
        self.save()
        return task

    def toggle(self, task_id):
        t = self.get(task_id)
        t["done"] = not t["done"]
        self.save()

    def edit(self, task_id, text):
        self.get(task_id)["text"] = text
        self.save()

    def delete(self, ids):
        removed = [t for t in self.tasks if t["id"] in ids]
        self.tasks = [t for t in self.tasks if t["id"] not in ids]
        self.save()
        return removed

    def restore(self, removed):
        self.tasks.extend(removed)
        self.tasks.sort(key=lambda t: t["created"], reverse=True)
        self.save()

    def get(self, task_id):
        return next(t for t in self.tasks if t["id"] == task_id)

    def visible(self, show, search):
        q = search.strip().lower()
        return [t for t in self.tasks
                if (show == "all" or (show == "done") == t["done"])
                and (not q or q in t["text"].lower())]

    def counts(self):
        done = sum(t["done"] for t in self.tasks)
        return len(self.tasks) - done, done


# ---------------------------------------------------------------- window

class TodoApp(tk.Tk):
    def __init__(self, store=None):
        super().__init__()
        self.store = store or TaskStore()
        self.show = tk.StringVar(value="all")
        self.search = tk.StringVar()
        self.last_deleted = []
        self.undo_job = None

        self.title("To-do")
        self.geometry("560x640")
        self.minsize(380, 420)
        self.configure(bg=BG)
        self._build()
        self.refresh()

    # -- layout
    def _build(self):
        f = ("Segoe UI", 11) if os.name == "nt" else ("DejaVu Sans", 11)
        self.font, self.bold = f, (f[0], f[1], "bold")
        wrap = tk.Frame(self, bg=BG, padx=20, pady=16)
        wrap.pack(fill="both", expand=True)

        tk.Label(wrap, text="To-do", font=(f[0], 26, "bold"), bg=BG, fg=INK).pack(anchor="w")
        self.subtitle = tk.Label(wrap, font=f, bg=BG, fg=DIM)
        self.subtitle.pack(anchor="w", pady=(0, 12))

        row = tk.Frame(wrap, bg=BG)
        row.pack(fill="x")
        self.entry = tk.Entry(row, font=(f[0], 13), relief="solid", bd=2)
        self.entry.pack(side="left", fill="x", expand=True, ipady=8)
        self.entry.bind("<Return>", lambda e: self.add())
        self.entry.focus_set()
        tk.Button(row, text="Add", font=self.bold, bg=BLUE, fg="white", activebackground=BLUE,
                  activeforeground="white", relief="flat", padx=18, command=self.add).pack(side="left", padx=(8, 0), fill="y")

        bar = tk.Frame(wrap, bg=BG)
        bar.pack(fill="x", pady=12)
        for value, label in (("all", "All"), ("open", "To do"), ("done", "Done")):
            tk.Radiobutton(bar, text=label, value=value, variable=self.show, indicatoron=False,
                           font=f, padx=12, pady=4, bg=BG, selectcolor=SOFT, relief="ridge",
                           command=self.refresh).pack(side="left", padx=(0, 6))
        tk.Label(bar, text="Search", font=f, bg=BG, fg=DIM).pack(side="left", padx=(10, 4))
        search = tk.Entry(bar, textvariable=self.search, font=f, relief="solid", bd=1)
        search.pack(side="left", fill="x", expand=True, ipady=3)
        self.search.trace_add("write", lambda *a: self.refresh())

        # scrollable task list
        box = tk.Frame(wrap, bg=BG)
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.canvas.yview)
        self.listframe = tk.Frame(self.canvas, bg=BG)
        self.listframe.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.win = self.canvas.create_window((0, 0), window=self.listframe, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
        self.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

        foot = tk.Frame(wrap, bg=BG)
        foot.pack(fill="x", pady=(10, 0))
        self.count = tk.Label(foot, font=f, bg=BG, fg=DIM)
        self.count.pack(side="left")
        self.clear_btn = tk.Button(foot, text="Clear done", font=self.bold, fg=RED, bg=BG, relief="flat",
                                   activebackground=SOFT, command=self.clear_done)
        self.clear_btn.pack(side="right")

        self.toast = tk.Frame(wrap, bg=INK, padx=12, pady=6)
        self.toast_msg = tk.Label(self.toast, font=f, bg=INK, fg=BG)
        self.toast_msg.pack(side="left")
        tk.Button(self.toast, text="Undo", font=self.bold, bg=AMBER, relief="flat",
                  command=self.undo).pack(side="left", padx=(14, 0))

        tk.Label(wrap, text="Double-click a task to edit it. Enter saves, Esc cancels.",
                 font=(f[0], 9), bg=BG, fg=DIM).pack(anchor="w", pady=(8, 0))

    # -- drawing the list
    def refresh(self):
        for w in self.listframe.winfo_children():
            w.destroy()
        tasks = self.store.visible(self.show.get(), self.search.get())
        for t in tasks:
            self._task_row(t)
        if not tasks:
            msg = "Nothing here." if self.store.tasks else "No tasks yet. Add your first one above."
            tk.Label(self.listframe, text=msg, font=self.font, bg=BG, fg=DIM, pady=20).pack(anchor="w")
        open_, done = self.store.counts()
        self.count.config(text=f"{open_} to do · {done} done")
        self.subtitle.config(text=f"{open_} left to do" if open_ else
                             "All done. Nice work." if self.store.tasks else "A clean slate.")
        self.clear_btn.config(state="normal" if done else "disabled")

    def _task_row(self, t):
        row = tk.Frame(self.listframe, bg=BG, pady=4)
        row.pack(fill="x")
        check = tk.Label(row, text="✔" if t["done"] else "", width=2, font=self.bold, cursor="hand2",
                         bg=BLUE if t["done"] else BG, fg="white",
                         highlightthickness=3, highlightbackground=BLUE, highlightcolor=BLUE)
        check.pack(side="left", padx=(0, 10), ipady=2)
        check.bind("<Button-1>", lambda e: self.toggle(t["id"]))

        style = (self.font[0], 12, "overstrike") if t["done"] else (self.font[0], 12, "bold")
        text = tk.Label(row, text=t["text"], font=style, bg=BG, fg=DIM if t["done"] else INK,
                        anchor="w", justify="left", wraplength=380, cursor="xterm")
        text.pack(side="left", fill="x", expand=True)
        text.bind("<Double-Button-1>", lambda e: self.start_edit(row, text, t))

        tk.Button(row, text="×", font=(self.font[0], 14), fg=DIM, bg=BG, relief="flat", cursor="hand2",
                  activeforeground=RED, command=lambda: self.delete([t["id"]])).pack(side="right")

    # -- actions
    def add(self):
        text = self.entry.get().strip()
        if text:
            self.store.add(text)
            self.entry.delete(0, "end")
            self.refresh()

    def toggle(self, task_id):
        self.store.toggle(task_id)
        self.refresh()

    def start_edit(self, row, label, t):
        label.pack_forget()
        box = tk.Entry(row, font=(self.font[0], 12), relief="solid", bd=2)
        box.insert(0, t["text"])
        box.pack(side="left", fill="x", expand=True, after=row.winfo_children()[0])
        box.focus_set()
        box.select_range(0, "end")

        def finish(save):
            if not box.winfo_exists() or getattr(box, "closed", False):
                return                        # Enter already saved; ignore the focus-out that follows
            box.closed = True
            new = box.get().strip()
            if save and new and new != t["text"]:
                self.store.edit(t["id"], new)
            self.refresh()

        box.bind("<Return>", lambda e: finish(True))
        box.bind("<Escape>", lambda e: finish(False))
        box.bind("<FocusOut>", lambda e: finish(True))

    def delete(self, ids):
        removed = self.store.delete(set(ids))
        if not removed:
            return
        self.last_deleted = removed
        self.refresh()
        self.toast_msg.config(text="Task deleted" if len(removed) == 1 else f"{len(removed)} tasks deleted")
        self.toast.place(relx=0.5, rely=1.0, anchor="s", y=-34)
        if self.undo_job:
            self.after_cancel(self.undo_job)
        self.undo_job = self.after(6000, self.toast.place_forget)

    def undo(self):
        self.store.restore(self.last_deleted)
        self.last_deleted = []
        self.toast.place_forget()
        self.refresh()

    def clear_done(self):
        self.delete([t["id"] for t in self.store.tasks if t["done"]])


if __name__ == "__main__":
    TodoApp().mainloop()
