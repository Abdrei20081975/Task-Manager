import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

DB_PATH = Path(__file__).with_name("tasks.db")
STATUSES = ("Новая", "В работе", "Выполнена")


def connect_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with connect_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                category_id INTEGER,
                status TEXT NOT NULL DEFAULT 'Новая',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id)
            )
        """)
        count = db.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if count == 0:
            db.executemany(
                "INSERT INTO categories (name) VALUES (?)",
                [("Учёба",), ("Работа",), ("Личное",)]
            )


class TaskDialog(tk.Toplevel):
    def __init__(self, parent, categories, task=None):
        super().__init__(parent)
        self.title("Изменить задачу" if task else "Новая задача")
        self.resizable(False, False)
        self.result = None
        self.categories = categories
        self.task = task

        self.transient(parent)
        self.grab_set()

        frame = ttk.Frame(self, padding=18)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Название *").grid(row=0, column=0, sticky="w", pady=6)
        self.title_var = tk.StringVar(value=task["title"] if task else "")
        title_entry = ttk.Entry(frame, textvariable=self.title_var, width=38)
        title_entry.grid(row=0, column=1, sticky="ew", pady=6)

        ttk.Label(frame, text="Описание").grid(row=1, column=0, sticky="nw", pady=6)
        self.description_text = tk.Text(frame, width=30, height=4, wrap="word")
        self.description_text.grid(row=1, column=1, sticky="ew", pady=6)
        if task and task["description"]:
            self.description_text.insert("1.0", task["description"])

        ttk.Label(frame, text="Категория").grid(row=2, column=0, sticky="w", pady=6)
        category_names = ["Без категории"] + [item["name"] for item in categories]
        self.category_var = tk.StringVar(value="Без категории")
        if task and task["category_id"]:
            for item in categories:
                if item["id"] == task["category_id"]:
                    self.category_var.set(item["name"])
        self.category_box = ttk.Combobox(
            frame, textvariable=self.category_var, values=category_names,
            state="readonly", width=35
        )
        self.category_box.grid(row=2, column=1, sticky="ew", pady=6)

        ttk.Label(frame, text="Статус").grid(row=3, column=0, sticky="w", pady=6)
        self.status_var = tk.StringVar(value=task["status"] if task else STATUSES[0])
        self.status_box = ttk.Combobox(
            frame, textvariable=self.status_var, values=STATUSES,
            state="readonly", width=35
        )
        self.status_box.grid(row=3, column=1, sticky="ew", pady=6)

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="Сохранить", command=self.save).pack(side="right")

        title_entry.focus_set()
        self.bind("<Return>", lambda event: self.save())

    def save(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Проверка данных", "Введите название задачи.", parent=self)
            return

        category_id = None
        selected_category = self.category_var.get()
        for item in self.categories:
            if item["name"] == selected_category:
                category_id = item["id"]
                break

        self.result = {
            "title": title,
            "description": self.description_text.get("1.0", "end").strip(),
            "category_id": category_id,
            "status": self.status_var.get()
        }
        self.destroy()


class TaskManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Планировщик задач")
        self.geometry("1050x650")
        self.minsize(850, 540)
        self.configure(bg="#f3f5f9")

        self.setup_style()
        self.create_widgets()
        self.load_categories()
        self.refresh_tasks()

    def setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=32, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", font=("Segoe UI", 10), padding=7)
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Muted.TLabel", foreground="#687386")
        style.configure("Card.TFrame", background="white")

    def create_widgets(self):
        header = ttk.Frame(self, padding=(22, 18))
        header.pack(fill="x")
        ttk.Label(header, text="Планировщик задач", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="+ Новая задача", command=self.add_task).pack(side="right")

        stats = ttk.Frame(self, padding=(22, 0, 22, 16))
        stats.pack(fill="x")
        self.total_var = tk.StringVar(value="Всего: 0")
        self.new_var = tk.StringVar(value="Новые: 0")
        self.active_var = tk.StringVar(value="В работе: 0")
        self.done_var = tk.StringVar(value="Выполнено: 0")
        for variable in (self.total_var, self.new_var, self.active_var, self.done_var):
            card = ttk.Frame(stats, style="Card.TFrame", padding=14)
            card.pack(side="left", fill="x", expand=True, padx=(0, 10))
            ttk.Label(card, textvariable=variable, font=("Segoe UI", 11, "bold"),
                      background="white").pack(anchor="w")

        toolbar = ttk.Frame(self, padding=(22, 4))
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=28)
        search_entry.pack(side="left", padx=(8, 18))
        search_entry.bind("<KeyRelease>", lambda event: self.refresh_tasks())

        ttk.Label(toolbar, text="Статус:").pack(side="left")
        self.filter_var = tk.StringVar(value="Все")
        filter_box = ttk.Combobox(
            toolbar, textvariable=self.filter_var,
            values=("Все",) + STATUSES, state="readonly", width=15
        )
        filter_box.pack(side="left", padx=8)
        filter_box.bind("<<ComboboxSelected>>", lambda event: self.refresh_tasks())

        table_frame = ttk.Frame(self, padding=(22, 12, 22, 10))
        table_frame.pack(fill="both", expand=True)
        columns = ("id", "title", "category", "status", "created")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headings = {
            "id": ("№", 55), "title": ("Название задачи", 330),
            "category": ("Категория", 150), "status": ("Статус", 130),
            "created": ("Дата создания", 180)
        }
        for column, (heading, width) in headings.items():
            self.table.heading(column, text=heading)
            self.table.column(column, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.table.bind("<Double-1>", lambda event: self.edit_task())

        actions = ttk.Frame(self, padding=(22, 0, 22, 20))
        actions.pack(fill="x")
        ttk.Button(actions, text="Изменить выбранную", command=self.edit_task).pack(side="left")
        ttk.Button(actions, text="Удалить выбранную", command=self.delete_task).pack(side="left", padx=8)
        ttk.Button(actions, text="Обновить", command=self.refresh_tasks).pack(side="right")

        self.message_var = tk.StringVar(value="Данные хранятся локально в SQLite.")
        ttk.Label(self, textvariable=self.message_var, style="Muted.TLabel",
                  padding=(22, 0, 22, 12)).pack(anchor="w")

    def load_categories(self):
        with connect_db() as db:
            self.categories = db.execute(
                "SELECT id, name FROM categories ORDER BY name"
            ).fetchall()

    def refresh_tasks(self):
        for row in self.table.get_children():
            self.table.delete(row)

        search = self.search_var.get().strip()
        selected_status = self.filter_var.get()

        sql = """
            SELECT tasks.id, tasks.title, tasks.status, tasks.created_at,
                   categories.name AS category_name
            FROM tasks
            LEFT JOIN categories ON tasks.category_id = categories.id
            WHERE (tasks.title LIKE ? OR tasks.description LIKE ?)
        """
        parameters = [f"%{search}%", f"%{search}%"]

        if selected_status != "Все":
            sql += " AND tasks.status = ?"
            parameters.append(selected_status)
        sql += " ORDER BY tasks.id DESC"

        with connect_db() as db:
            tasks = db.execute(sql, parameters).fetchall()
            stats = db.execute("""
                SELECT COUNT(*) AS total,
                    SUM(CASE WHEN status = 'Новая' THEN 1 ELSE 0 END) AS new_count,
                    SUM(CASE WHEN status = 'В работе' THEN 1 ELSE 0 END) AS active_count,
                    SUM(CASE WHEN status = 'Выполнена' THEN 1 ELSE 0 END) AS done_count
                FROM tasks
            """).fetchone()

        for task in tasks:
            self.table.insert("", "end", values=(
                task["id"], task["title"], task["category_name"] or "Без категории",
                task["status"], task["created_at"]
            ))

        self.total_var.set(f"Всего: {stats['total'] or 0}")
        self.new_var.set(f"Новые: {stats['new_count'] or 0}")
        self.active_var.set(f"В работе: {stats['active_count'] or 0}")
        self.done_var.set(f"Выполнено: {stats['done_count'] or 0}")
        self.message_var.set(f"Найдено задач: {len(tasks)}")

    def get_selected_id(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Выбор задачи", "Сначала выберите задачу в таблице.")
            return None
        return int(self.table.item(selected[0], "values")[0])

    def add_task(self):
        dialog = TaskDialog(self, self.categories)
        self.wait_window(dialog)
        if dialog.result:
            data = dialog.result
            with connect_db() as db:
                db.execute("""
                    INSERT INTO tasks (title, description, category_id, status)
                    VALUES (?, ?, ?, ?)
                """, (data["title"], data["description"], data["category_id"], data["status"]))
            self.refresh_tasks()

    def edit_task(self):
        task_id = self.get_selected_id()
        if task_id is None:
            return

        with connect_db() as db:
            task = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()

        if task is None:
            messagebox.showerror("Ошибка", "Задача не найдена.")
            self.refresh_tasks()
            return

        dialog = TaskDialog(self, self.categories, task)
        self.wait_window(dialog)
        if dialog.result:
            data = dialog.result
            with connect_db() as db:
                db.execute("""
                    UPDATE tasks
                    SET title = ?, description = ?, category_id = ?, status = ?
                    WHERE id = ?
                """, (data["title"], data["description"], data["category_id"],
                      data["status"], task_id))
            self.refresh_tasks()

    def delete_task(self):
        task_id = self.get_selected_id()
        if task_id is None:
            return
        if not messagebox.askyesno("Подтверждение", "Удалить выбранную задачу?"):
            return

        with connect_db() as db:
            db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.refresh_tasks()


if __name__ == "__main__":
    init_db()
    app = TaskManager()
    app.mainloop()
