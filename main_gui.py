"""
SMART ATTENDANCE MANAGEMENT SYSTEM
CustomTkinter interface with 3D Lift hover buttons and compact tables.

Install:
    python -m pip install customtkinter

Run:
    python main_gui.py

Keep students.json, attendance.json and classes.json in this file's folder.
The application keeps the existing JSON formats compatible:
students.json: {"legacy-or-generated-key": {"name": "Ali", "department": "DIT", "class_name": "DIT", "section": "A", "roll_no": "01"}}
attendance.json: {"13": {"2026-12-09": "Present"}}
classes.json: {"DIT": ["A", "B"]}
"""

import json
import csv
import os
import sys
from pathlib import Path
import hashlib
import hmac
import secrets
import shutil
import uuid
from datetime import date, datetime
import tkinter as tk
from tkinter import messagebox, filedialog

import customtkinter as ctk


# ----------------------------- CONFIGURATION -----------------------------

APP_TITLE = "Smart Attendance Management System"
WINDOW_SIZE = "1280x800"
SIDEBAR_WIDTH = 290

NAVY = "#192F50"
NAVY_DARK = "#12243D"
BLUE = "#075BFF"
BLUE_HOVER = "#00E5FF"
GREEN = "#00A878"
GREEN_HOVER = "#00F5B8"
RED = "#E53935"
RED_HOVER = "#FF5252"
BG = "#F1F4F9"
WHITE = "#FFFFFF"
TEXT = "#172B4D"
MUTED = "#64748B"
BORDER = "#1D2735"
ROW_ALT = "#F7F9FC"


# ----------------------------- APPLICATION DATA STORAGE -----------------------------

APP_NAME = "SmartAttendance"

if getattr(sys, "frozen", False):
    # Running as a packaged Windows EXE
    APP_SOURCE_DIR = Path(sys.executable).resolve().parent
else:
    # Running directly from Python
    APP_SOURCE_DIR = Path(__file__).resolve().parent

# Permanent writable application data directory
LOCAL_APP_DATA = Path(
    os.environ.get(
        "LOCALAPPDATA",
        str(Path.home() / "AppData" / "Local")
    )
)

DATA_DIR = LOCAL_APP_DATA / APP_NAME
DATA_DIR.mkdir(parents=True, exist_ok=True)


def prepare_data_file(filename):
    """
    Preserve existing JSON files on first launch.
    Never overwrite an existing application database.
    """
    destination = DATA_DIR / filename
    original = APP_SOURCE_DIR / filename

    if not destination.exists() and original.is_file():
        shutil.copy2(original, destination)

    return str(destination)


STUDENTS_FILE = prepare_data_file("students.json")
ATTENDANCE_FILE = prepare_data_file("attendance.json")
CLASSES_FILE = prepare_data_file("classes.json")
USERS_FILE = prepare_data_file("users.json")

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@123"


ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


# ----------------------------- JSON HELPERS -----------------------------

def read_json(path, default):
    """Read JSON safely. A missing file gets a default value."""
    if not os.path.exists(path):
        return default.copy() if isinstance(default, dict) else default
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, type(default)) else default
    except (json.JSONDecodeError, OSError):
        messagebox.showerror(
            "File Error",
            f"Could not read {path}. The file was not overwritten.\n"
            "Please check the file contents and restart the application."
        )
        return default.copy() if isinstance(default, dict) else default


def write_json(path, data):
    """Write JSON atomically to avoid leaving a partially-written file."""
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)
        os.replace(temp_path, path)
        return True
    except OSError as error:
        messagebox.showerror("Save Error", f"Could not save {path}:\n{error}")
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except OSError:
            pass
        return False


# ----------------------------- 3D LIFT BUTTON -----------------------------

class LiftButton(ctk.CTkFrame):
    """
    Reusable CustomTkinter 3D Lift button.

    Hover effect:
      - Button rises 5 pixels.
      - Shadow becomes visible underneath.
      - Button color smoothly transitions to its hover color.
    """

    def __init__(
        self, master, text, command, color=BLUE, hover_color=BLUE_HOVER,
        text_color=WHITE, width=130, height=38, font=("Arial", 12, "bold"),
        corner_radius=7, anchor="center", shadow_color="#334A7D",
        **kwargs
    ):
        super().__init__(
            master, width=width, height=height + 5,
            fg_color="transparent", corner_radius=corner_radius, **kwargs
        )
        self.pack_propagate(False)
        self.grid_propagate(False)

        self.base_color = color
        self.hover_color = hover_color
        self.shadow_color = shadow_color
        self.height_px = height
        self._current_y = 5
        self._animation_job = None
        self._animation_step = 0
        self._animation_steps = 7
        self._start_color = color
        self._target_color = color
        self._disabled = False

        self.shadow = ctk.CTkFrame(
            self, fg_color=shadow_color, corner_radius=corner_radius,
            width=width, height=height
        )
        self.shadow.place(x=0, y=5)

        self.button = ctk.CTkButton(
            self, text=text, command=command,
            fg_color=color, hover_color=color,
            text_color=text_color, width=width, height=height,
            corner_radius=corner_radius, font=font,
            border_width=1, border_color="#00D9FF", anchor=anchor
        )
        self.button.place(x=0, y=0)

        # Bind on both the wrapper and the actual CTkButton.
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.button.bind("<Enter>", self._on_enter)
        self.button.bind("<Leave>", self._on_leave)

    @staticmethod
    def _mix_color(color_a, color_b, amount):
        """Blend two #RRGGBB colors. Falls back safely for non-hex colors."""
        try:
            a = tuple(int(color_a[i:i + 2], 16) for i in (1, 3, 5))
            b = tuple(int(color_b[i:i + 2], 16) for i in (1, 3, 5))
            mixed = tuple(
                round(x + (y - x) * amount) for x, y in zip(a, b)
            )
            return "#{:02X}{:02X}{:02X}".format(*mixed)
        except (TypeError, ValueError, IndexError):
            return color_b if amount >= 1 else color_a

    def _on_enter(self, _event=None):
        if self._disabled:
            return
        self._animate_to(lifted=True)

    def _on_leave(self, _event=None):
        if self._disabled:
            return
        self._animate_to(lifted=False)

    def _animate_to(self, lifted):
        if self._animation_job is not None:
            try:
                self.after_cancel(self._animation_job)
            except tk.TclError:
                pass
            self._animation_job = None

        self._start_y = self._current_y
        self._target_y = 0 if lifted else 5
        self._start_color = self.button.cget("fg_color")
        if isinstance(self._start_color, (tuple, list)):
            self._start_color = self._start_color[-1]
        self._target_color = self.hover_color if lifted else self.base_color
        self._animation_step = 0
        self._run_animation_frame()

    def _run_animation_frame(self):
        self._animation_step += 1
        progress = min(1.0, self._animation_step / self._animation_steps)

        # Ease-out movement gives a soft, lifted feel.
        eased = 1 - (1 - progress) ** 2
        self._current_y = round(
            self._start_y + (self._target_y - self._start_y) * eased
        )
        self.button.place_configure(x=0, y=self._current_y)
        self.shadow.place_configure(x=0, y=5)

        new_color = self._mix_color(
            self._start_color, self._target_color, eased
        )
        self.button.configure(fg_color=new_color)

        if self._animation_step < self._animation_steps:
            self._animation_job = self.after(12, self._run_animation_frame)
        else:
            self._current_y = self._target_y
            self.button.place_configure(x=0, y=self._current_y)
            self.button.configure(fg_color=self._target_color)
            self._animation_job = None

    def configure_text(self, text):
        self.button.configure(text=text)

    def set_enabled(self, enabled):
        self._disabled = not enabled
        self.button.configure(state="normal" if enabled else "disabled")

# ----------------------------- MAIN APPLICATION -----------------------------

class SmartAttendanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(WINDOW_SIZE)
        self.minsize(1050, 680)
        self.configure(fg_color=BG)

        self.students = read_json(STUDENTS_FILE, {})
        self.attendance = read_json(ATTENDANCE_FILE, {})
        self.classes = read_json(CLASSES_FILE, {})

        # Normalize in memory only; save when the user makes a change.
        self.students = {
            str(student_id): details
            for student_id, details in self.students.items()
            if isinstance(details, dict)
        }
        self.attendance = {
            str(student_id): history
            for student_id, history in self.attendance.items()
            if isinstance(history, dict)
        }
        self.classes = {
            str(class_name): list(sections) if isinstance(sections, list) else []
            for class_name, sections in self.classes.items()
        }

        # Keep legacy database keys for attendance links, while adding a visible
        # roll number that is unique only inside each class + section.
        self._ensure_roll_numbers()
        self.today = date.today().isoformat()
        self.current_page = None
        self.content = None
        self.sidebar_buttons = {}
        self.admin_name = "Administrator"

        # Option A: create the default admin account only when users.json
        # does not yet contain an account. Never overwrite an existing account.
        self.users = read_json(USERS_FILE, {})
        if not self.users:
            salt, password_hash = self._password_hash(DEFAULT_ADMIN_PASSWORD)
            self.users = {
                DEFAULT_ADMIN_USERNAME: {
                    "username": DEFAULT_ADMIN_USERNAME,
                    "display_name": "Administrator",
                    "salt": salt,
                    "password_hash": password_hash,
                }
            }
            write_json(USERS_FILE, self.users)

        self.show_login()

    @staticmethod
    def _password_hash(password, salt_hex=None):
        salt_hex = salt_hex or secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"),
            bytes.fromhex(salt_hex), 310_000
        ).hex()
        return salt_hex, digest

    def _clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self._clear_window()
        self.geometry("1280x800")
        self.configure(fg_color=BG)

        background = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        background.pack(fill="both", expand=True)

        ctk.CTkLabel(
            background, text="SMART ATTENDANCE",
            text_color=NAVY, font=("Arial", 28, "bold")
        ).pack(pady=(105, 4))
        ctk.CTkLabel(
            background, text="MANAGEMENT SYSTEM",
            text_color=BLUE, font=("Arial", 12, "bold")
        ).pack(pady=(0, 24))

        card = ctk.CTkFrame(
            background, width=440, height=365, fg_color=WHITE,
            corner_radius=18, border_width=2, border_color=BLUE_HOVER
        )
        card.pack(pady=8)
        card.pack_propagate(False)

        ctk.CTkLabel(
            card, text="ADMIN LOGIN", text_color=NAVY,
            font=("Arial", 23, "bold")
        ).pack(pady=(30, 7))
        ctk.CTkLabel(
            card, text="Sign in to access attendance management",
            text_color=MUTED, font=("Arial", 17)
        ).pack(pady=(0, 20))

        username = ctk.CTkEntry(
            card, width=320, height=42, placeholder_text="Admin username"
        )
        username.pack(pady=8)
        password = ctk.CTkEntry(
            card, width=320, height=42, placeholder_text="Password", show="•"
        )
        password.pack(pady=8)

        def login():
            user_key = username.get().strip().lower()
            entered_password = password.get()
            account = self.users.get(user_key)
            if not account or not entered_password:
                messagebox.showerror("Login Failed", "Incorrect username or password.", parent=self)
                return
            try:
                _, entered_hash = self._password_hash(entered_password, account["salt"])
            except (KeyError, ValueError, TypeError):
                messagebox.showerror("Login Failed", "The admin account data is invalid.", parent=self)
                return
            if not hmac.compare_digest(entered_hash, account.get("password_hash", "")):
                messagebox.showerror("Login Failed", "Incorrect username or password.", parent=self)
                password.delete(0, "end")
                return

            self.admin_name = account.get("display_name", "Administrator")
            self._launch_dashboard()

        self._button(card, "LOGIN", login, BLUE, 190).pack(pady=(22, 8))
        ctk.CTkLabel(
            card, text="ADMIN ACCESS ONLY • PUBLIC SIGNUP DISABLED",
            text_color=MUTED, font=("Arial", 11, "bold")
        ).pack(pady=(8, 0))
        password.bind("<Return>", lambda _event: login())
        username.focus_set()

    def _launch_dashboard(self):
        self._clear_window()
        self.geometry(WINDOW_SIZE)
        self.minsize(1050, 680)
        self.configure(fg_color=BG)
        self.sidebar_buttons = {}
        self.content = None
        self._build_shell()
        self.show_dashboard()

    def logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to log out?", parent=self):
            self.show_login()

    # ----------------------------- SHELL / NAVIGATION -----------------------------

    def _build_shell(self):
        self.sidebar = ctk.CTkFrame(
            self, width=SIDEBAR_WIDTH, fg_color=NAVY_DARK, corner_radius=0
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        logo = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        logo.pack(fill="x", padx=18, pady=(24, 28))
        ctk.CTkLabel(
            logo, text="SMART ATTENDANCE", text_color=WHITE,
            font=("Arial", 23, "bold"), anchor="w"
        ).pack(anchor="w")
        ctk.CTkLabel(
            logo, text="MANAGEMENT SYSTEM", text_color="#AFC4E2",
            font=("Arial", 13, "bold"), anchor="w"
        ).pack(anchor="w", pady=(4, 0))

        nav_items = [
            ("Dashboard", self.show_dashboard),
            ("All Students", self.show_students),
            ("Assign Class", self.show_assign_class),
            ("Register Student", self.show_register),
            ("Manage Classes", self.show_classes),
            ("Mark Attendance", self.show_mark_attendance),
            ("Search by Date", self.show_date_search),
            ("Student History", self.show_student_history),
            ("Attendance Reports", self.show_reports),
        ]

        for label, callback in nav_items:
            button = LiftButton(
                self.sidebar, text=label, command=callback,
                color=NAVY_DARK, hover_color="#29476F",
                text_color=WHITE, width=SIDEBAR_WIDTH - 26, height=53,
                corner_radius=7, font=("Arial", 16, "bold"),
                anchor="w", shadow_color="#0B1A2D"
            )
            button.pack(fill="x", padx=13, pady=5)
            self.sidebar_buttons[label] = button

        ctk.CTkLabel(
            self.sidebar, text="SMART ATTENDANCE • 2026",
            text_color="#9EB1CC", font=("Arial", 11)
        ).pack(side="bottom", pady=18)

        self.main_area = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.main_area.pack(side="right", fill="both", expand=True)

        self.topbar = ctk.CTkFrame(
            self.main_area, height=62, fg_color=WHITE, corner_radius=0
        )
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)
        self.page_title = ctk.CTkLabel(
            self.topbar, text="Dashboard", text_color=NAVY,
            font=("Arial", 20, "bold")
        )
        self.page_title.pack(side="left", padx=28)
        self.date_label = ctk.CTkLabel(
            self.topbar, text=datetime.now().strftime("%A, %d %B %Y"),
            text_color=MUTED, font=("Arial", 17)
        )
        self.date_label.pack(side="right", padx=18)
        self._button(self.topbar, "Logout", self.logout, RED, 105).pack(
            side="right", padx=(0, 18), pady=9
        )

        self.page_host = ctk.CTkFrame(self.main_area, fg_color=BG, corner_radius=0)
        self.page_host.pack(fill="both", expand=True, padx=22, pady=18)

    def _page(self, title):
        self.page_title.configure(text=title)
        if self.content is not None:
            self.content.destroy()
        self.content = ctk.CTkFrame(self.page_host, fg_color=BG, corner_radius=0)
        self.content.pack(fill="both", expand=True)
        self.current_page = title
        for name, button in self.sidebar_buttons.items():
            button.base_color = "#29476F" if name == title else NAVY_DARK
            if not button._animation_job:
                button.button.configure(
                    fg_color=button.base_color,
                    hover_color=button.base_color
                )
        return self.content

    def _heading(self, parent, title, subtitle=None, subtitle_size=21):
        ctk.CTkLabel(
            parent, text=title, text_color=NAVY,
            font=("Arial", 21, "bold")
        ).pack(anchor="w", pady=(0, 4))
        if subtitle:
            ctk.CTkLabel(
                parent, text=subtitle, text_color=MUTED,
                font=("Arial", subtitle_size)
            ).pack(anchor="w", pady=(0, 15))

    def _card(self, parent, title, value, accent=BLUE):
        # Slightly shorter dashboard cards with more prominent metric numbers.
        card = ctk.CTkFrame(
            parent, fg_color=WHITE, corner_radius=10,
            border_width=1, border_color="#E0E6EF", height=112
        )
        card.grid_propagate(False)
        ctk.CTkFrame(card, width=5, fg_color=accent, corner_radius=4).pack(
            side="left", fill="y", padx=(0, 10), pady=9
        )
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, padx=5, pady=3)
        ctk.CTkLabel(
            body, text=title, text_color=MUTED,
            font=("Arial", 16, "bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            body, text=str(value), text_color=NAVY,
            font=("Arial", 58, "bold")
        ).pack(anchor="w", pady=(0, 0))
        return card

    # ----------------------------- TABLE BUILDER -----------------------------

    def create_table(self, parent, columns, rows, widths=None, height=12, fill_height=False):
        """
        Responsive Excel-style table.
        Every page's table expands horizontally across the white workspace and
        distributes available vertical space between its body rows.
        """
        outer = ctk.CTkFrame(parent, fg_color=WHITE, corner_radius=0)
        outer.pack(fill="both", expand=True, pady=(8, 0))

        canvas = tk.Canvas(outer, bg=WHITE, highlightthickness=0, bd=0)
        y_scroll = ctk.CTkScrollbar(outer, orientation="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=y_scroll.set)

        # Keep vertical scrolling when needed, but remove the bottom
        # horizontal scrollbar from every table page.
        y_scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        table_frame = tk.Frame(canvas, bg=WHITE, highlightthickness=0)
        window_id = canvas.create_window((0, 0), window=table_frame, anchor="nw")

        column_count = len(columns)
        if widths is None:
            widths = [160] * column_count
        widths = list(widths) + [160] * max(0, column_count - len(widths))
        base_widths = widths[:column_count]
        base_header_height = 42
        base_row_height = 42

        header_cells = []
        body_cells = []
        all_cells_by_column = [[] for _ in range(column_count)]

        for col_index, heading in enumerate(columns):
            cell = tk.Frame(
                table_frame, bg=NAVY, highlightbackground="black",
                highlightthickness=1, width=base_widths[col_index],
                height=base_header_height
            )
            cell.grid(row=0, column=col_index, sticky="nsew")
            cell.grid_propagate(False)
            tk.Label(
                cell, text=str(heading), bg=NAVY, fg=WHITE,
                font=("Arial", 10, "bold"), anchor="center"
            ).place(relx=0.5, rely=0.5, anchor="center")
            header_cells.append(cell)
            all_cells_by_column[col_index].append(cell)

        for row_index, row in enumerate(rows, start=1):
            for col_index in range(column_count):
                value = row[col_index] if col_index < len(row) else ""
                cell_bg = WHITE if row_index % 2 else ROW_ALT
                cell = tk.Frame(
                    table_frame, bg=cell_bg, highlightbackground="black",
                    highlightthickness=1, width=base_widths[col_index],
                    height=base_row_height
                )
                cell.grid(row=row_index, column=col_index, sticky="nsew")
                cell.grid_propagate(False)
                tk.Label(
                    cell, text=str(value), bg=cell_bg, fg=NAVY,
                    font=("Arial", 10), anchor="center"
                ).place(relx=0.5, rely=0.5, anchor="center")
                body_cells.append(cell)
                all_cells_by_column[col_index].append(cell)

        for col_index, width in enumerate(base_widths):
            table_frame.grid_columnconfigure(col_index, minsize=width, weight=1)

        def resize_canvas(event):
            available_width = max(1, event.width)
            minimum_total = sum(base_widths)

            # Always fit the table to the visible width. If the window is
            # narrower than the preferred column widths, shrink columns
            # proportionally instead of creating horizontal overflow.
            total_weight = sum(base_widths) or column_count
            actual_widths = [
                max(1, int(available_width * base_widths[i] / total_weight))
                for i in range(column_count)
            ]
            # Absorb rounding so the final column ends exactly at the viewport.
            actual_widths[-1] = max(
                1, actual_widths[-1] + available_width - sum(actual_widths)
            )

            for col_index, actual_width in enumerate(actual_widths):
                table_frame.grid_columnconfigure(
                    col_index, minsize=actual_width, weight=0
                )
                for cell in all_cells_by_column[col_index]:
                    cell.configure(width=actual_width)

            total_width = sum(actual_widths)
            canvas.itemconfigure(window_id, width=total_width)

            # Keep body rows compact (42 px). Any unused space remains below
            # the table instead of stretching every row vertically.
            canvas.configure(scrollregion=canvas.bbox("all"))

        canvas.bind("<Configure>", resize_canvas)
        return outer

    def _button(self, parent, text, command, color=BLUE, width=140):
        button = LiftButton(
            parent, text=text, command=command, color=color,
            hover_color=GREEN_HOVER if color == GREEN else (
                RED_HOVER if color == RED else BLUE_HOVER
            ), width=width, shadow_color="#263B70"
        )
        return button

    def _field(self, parent, label, placeholder="", width=240):
        ctk.CTkLabel(
            parent, text=label, text_color=NAVY,
            font=("Arial", 12, "bold")
        ).pack(anchor="w", pady=(8, 4))
        entry = ctk.CTkEntry(
            parent, width=width, height=36, placeholder_text=placeholder,
            fg_color=WHITE, text_color=TEXT, border_color="#B8C4D4"
        )
        entry.pack(anchor="w")
        return entry

    def _class_values(self):
        return sorted(self.classes.keys())

    def _sections_for(self, class_name):
        return self.classes.get(class_name, [])

    def _roll_no(self, student_id):
        details = self.students.get(str(student_id), {})
        return str(details.get("roll_no", "--")) if isinstance(details, dict) else "--"

    def _student_label(self, student_id):
        details = self.students.get(str(student_id), {})
        if not isinstance(details, dict):
            return str(student_id)
        class_name = details.get("class_name", "Not Assigned")
        section = details.get("section", "Not Assigned")
        return (f"{self._roll_no(student_id)} | {details.get('name', '')} "
                f"| {class_name} - {section}")

    def _next_roll_no(self, class_name, section, exclude_id=None):
        used = set()
        for sid, details in self.students.items():
            if sid == exclude_id or not isinstance(details, dict):
                continue
            if (details.get("class_name", "Not Assigned") == class_name
                    and details.get("section", "Not Assigned") == section):
                value = str(details.get("roll_no", ""))
                if value.isdigit():
                    used.add(int(value))
        number = 1
        while number in used:
            number += 1
        return f"{number:02d}"

    def _ensure_roll_numbers(self):
        """Add sequential roll numbers without changing legacy attendance keys."""
        used_by_group = {}
        changed = False
        for sid in sorted(self.students.keys()):
            details = self.students[sid]
            group = (details.get("class_name", "Not Assigned"),
                     details.get("section", "Not Assigned"))
            used = used_by_group.setdefault(group, set())
            current = str(details.get("roll_no", ""))
            if current.isdigit() and int(current) > 0 and int(current) not in used:
                number = int(current)
            else:
                number = 1
                while number in used:
                    number += 1
                details["roll_no"] = f"{number:02d}"
                changed = True
            formatted = f"{number:02d}"
            if details.get("roll_no") != formatted:
                details["roll_no"] = formatted
                changed = True
            used.add(number)
        if changed:
            # A one-time backup protects the user's existing student records.
            if os.path.exists(STUDENTS_FILE):
                backup = STUDENTS_FILE + ".before_roll_numbers.bak"
                if not os.path.exists(backup):
                    try:
                        shutil.copy2(STUDENTS_FILE, backup)
                    except OSError as error:
                        messagebox.showerror(
                            "Backup Error",
                            f"Could not create a backup of {STUDENTS_FILE}:\n{error}\n"
                            "Roll numbers were not saved."
                        )
                        return
            write_json(STUDENTS_FILE, self.students)

    def _assign_student_group(self, student_id, class_name, section):
        details = self.students[str(student_id)]
        details["class_name"] = class_name
        details["section"] = section
        details["roll_no"] = self._next_roll_no(class_name, section, exclude_id=str(student_id))

    def _student_name(self, student_id):
        details = self.students.get(str(student_id), {})
        return details.get("name", "Unknown Student") if isinstance(details, dict) else "Unknown Student"

    def _student_info(self, student_id, key, default="Not Assigned"):
        details = self.students.get(str(student_id), {})
        return details.get(key, default) if isinstance(details, dict) else default

    def _add_class_section_filters(self, parent, on_change):
        """Add reusable All Classes / class and All Sections / section filters."""
        controls = ctk.CTkFrame(parent, fg_color=WHITE, corner_radius=8)
        controls.pack(fill="x", pady=(0, 10))
        row = ctk.CTkFrame(controls, fg_color="transparent")
        row.pack(anchor="w", padx=14, pady=11)

        ctk.CTkLabel(row, text="Class", text_color=NAVY,
                     font=("Arial", 16, "bold")).pack(side="left", padx=(0, 7))
        class_var = ctk.StringVar(value="All Classes")
        class_options = ["All Classes"] + sorted(self.classes.keys())
        class_menu = ctk.CTkOptionMenu(
            row, values=class_options, variable=class_var, width=165, font=("Arial", 16)
        )
        class_menu.pack(side="left", padx=(0, 16))

        ctk.CTkLabel(row, text="Section", text_color=NAVY,
                     font=("Arial", 16, "bold")).pack(side="left", padx=(0, 7))
        section_var = ctk.StringVar(value="All Sections")
        section_menu = ctk.CTkOptionMenu(
            row, values=["All Sections"], variable=section_var, width=155, font=("Arial", 16)
        )
        section_menu.pack(side="left", padx=(0, 14))

        def update_sections(_value=None):
            selected_class = class_var.get()
            options = ["All Sections"]
            if selected_class != "All Classes":
                options.extend(self._sections_for(selected_class))
            section_menu.configure(values=options)
            if section_var.get() not in options:
                section_var.set("All Sections")
            on_change()

        class_menu.configure(command=update_sections)
        section_menu.configure(command=lambda _value: on_change())
        return class_var, section_var

    def _sorted_students(self):
        def sort_key(item):
            sid, details = item
            roll = str(details.get("roll_no", ""))
            return (
                str(details.get("class_name", "Not Assigned")).lower(),
                str(details.get("section", "Not Assigned")).lower(),
                int(roll) if roll.isdigit() else 999999,
                str(details.get("name", "")).lower(),
                sid
            )
        return sorted(self.students.items(), key=sort_key)

    def _students_for_filters(self, class_name, section_name):
        return [
            (sid, details) for sid, details in self._sorted_students()
            if (class_name == "All Classes" or details.get("class_name", "Not Assigned") == class_name)
            and (section_name == "All Sections" or details.get("section", "Not Assigned") == section_name)
        ]

    def _export_table_png(self, default_name, title, headers, rows, dialog_title, subtitle=""):
        """Save a clean, readable table image (PNG) using Pillow."""
        if not rows:
            messagebox.showinfo("Nothing to Export", "There is no data to export.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title=dialog_title, defaultextension=".png",
            initialfile=default_name,
            filetypes=[("PNG Image", "*.png"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            from PIL import Image, ImageDraw, ImageFont

            def load_font(size, bold=False):
                candidates = (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold
                              else ["arial.ttf", "DejaVuSans.ttf"])
                for candidate in candidates:
                    try:
                        return ImageFont.truetype(candidate, size)
                    except OSError:
                        pass
                return ImageFont.load_default()

            title_font = load_font(27, True)
            subtitle_font = load_font(16)
            header_font = load_font(16, True)
            cell_font = load_font(15)
            pad_x, row_h, margin = 18, 42, 28
            # Size columns from their contents, with sensible minimums and caps.
            widths = []
            for col, heading in enumerate(headers):
                longest = max([len(str(heading))] + [len(str(row[col])) for row in rows])
                widths.append(max(105, min(260, longest * 9 + 34)))
            table_w = sum(widths)
            img_w = table_w + margin * 2
            top = 30 + 42 + (30 if subtitle else 0)
            img_h = top + row_h * (len(rows) + 1) + margin
            image = Image.new("RGB", (img_w, img_h), "#F1F4F9")
            draw = ImageDraw.Draw(image)
            draw.text((margin, 22), title, fill="#192F50", font=title_font)
            if subtitle:
                draw.text((margin, 65), subtitle, fill="#475569", font=subtitle_font)
            x0, y0 = margin, top
            x = x0
            for i, heading in enumerate(headers):
                draw.rectangle((x, y0, x + widths[i], y0 + row_h), fill="#192F50", outline="#D7DEE8", width=1)
                draw.text((x + pad_x, y0 + 11), str(heading), fill="#FFFFFF", font=header_font)
                x += widths[i]
            for ridx, row in enumerate(rows):
                x = x0
                y = y0 + row_h * (ridx + 1)
                fill = "#FFFFFF" if ridx % 2 == 0 else "#F7F9FC"
                for cidx, value in enumerate(row):
                    draw.rectangle((x, y, x + widths[cidx], y + row_h), fill=fill, outline="#D7DEE8", width=1)
                    text_value = str(value)
                    max_chars = max(5, int((widths[cidx] - pad_x * 2) / 9))
                    if len(text_value) > max_chars:
                        text_value = text_value[:max_chars - 1] + "…"
                    draw.text((x + pad_x, y + 11), text_value, fill="#172B4D", font=cell_font)
                    x += widths[cidx]
            image.save(path, "PNG")
            messagebox.showinfo("Export Complete", f"Image saved successfully:\n{path}", parent=self)
        except ImportError:
            messagebox.showerror("Image Export Unavailable", "Install Pillow first with:\npython -m pip install pillow", parent=self)
        except (OSError, ValueError) as error:
            messagebox.showerror("Export Failed", f"Could not save the image:\n{error}", parent=self)

    def _export_csv(self, default_name, headers, rows, dialog_title):
        """Export a table to a UTF-8 CSV file that opens cleanly in Excel."""
        if not rows:
            messagebox.showinfo("Nothing to Export", "There is no data to export.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title=dialog_title, defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("Excel-compatible CSV", "*.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                writer.writerows(rows)
            messagebox.showinfo("Export Complete", f"File saved successfully:\n{path}", parent=self)
        except OSError as error:
            messagebox.showerror("Export Failed", f"Could not save the file:\n{error}", parent=self)

    # ----------------------------- DASHBOARD -----------------------------

    def show_dashboard(self):
        page = self._page("Dashboard")
        self._heading(page, "Dashboard", "Overview of student attendance")

        cards = ctk.CTkFrame(page, fg_color="transparent")
        table_title = ctk.CTkLabel(
            page, text="Today's Attendance", text_color=NAVY,
            font=("Arial", 16, "bold")
        )
        table_holder = ctk.CTkFrame(page, fg_color="transparent")

        def render_dashboard():
            selected = self._students_for_filters(class_var.get(), section_var.get())
            for widget in cards.winfo_children():
                widget.destroy()
            selected_ids = {sid for sid, _details in selected}
            present = sum(
                1 for sid in selected_ids
                if self.attendance.get(sid, {}).get(self.today) == "Present"
            )
            absent = sum(
                1 for sid in selected_ids
                if self.attendance.get(sid, {}).get(self.today) == "Absent"
            )
            total = len(selected)
            marked = present + absent
            rate = f"{(present / marked * 100):.1f}%" if marked else "0.0%"

            for i, (title, value, accent) in enumerate([
                ("Total Students", total, BLUE),
                ("Present Today", present, GREEN),
                ("Absent Today", absent, RED),
                ("Today's Rate", rate, "#8B5CF6"),
            ]):
                card = self._card(cards, title, value, accent)
                card.grid(row=0, column=i, padx=6, sticky="nsew")
                cards.grid_columnconfigure(i, weight=1)

            for widget in table_holder.winfo_children():
                widget.destroy()
            rows = []
            for sid, details in selected:
                status = self.attendance.get(sid, {}).get(self.today, "Not Marked")
                rows.append((
                    self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                    details.get("class_name", "Not Assigned"),
                    details.get("section", "Not Assigned"), status
                ))
            self.create_table(
                table_holder,
                ["Roll No.", "Student Name", "Department", "Class", "Section", "Today's Status"],
                rows, [110, 190, 145, 145, 110, 140]
            )

        class_var, section_var = self._add_class_section_filters(page, render_dashboard)
        cards.pack(fill="x", pady=(4, 12))
        table_title.pack(anchor="w", pady=(4, 0))
        table_holder.pack(fill="both", expand=True)
        render_dashboard()

    # ----------------------------- STUDENTS -----------------------------

    def show_students(self):
        page = self._page("All Students")
        self._heading(page, "All Students", "View students by class and section")
        table_holder = ctk.CTkFrame(page, fg_color="transparent")

        def render_students():
            selected = self._students_for_filters(class_var.get(), section_var.get())
            for widget in table_holder.winfo_children():
                widget.destroy()
            rows = [
                (self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                 details.get("class_name", "Not Assigned"),
                 details.get("section", "Not Assigned"))
                for sid, details in selected
            ]
            self.create_table(
                table_holder,
                ["Roll No.", "Student Name", "Department", "Class", "Section"],
                rows, [130, 230, 180, 180, 130]
            )
            count_label.configure(text=f"Showing {len(selected)} student(s)")

        class_var, section_var = self._add_class_section_filters(page, render_students)
        count_label = ctk.CTkLabel(page, text="", text_color=MUTED,
                                   font=("Arial", 17))
        count_label.pack(anchor="w", pady=(0, 5))
        table_holder.pack(fill="both", expand=True)
        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", pady=(10, 0))
        self._button(actions, "Delete Student", self.delete_student_dialog, RED, 165).pack(side="left", padx=(0, 10))

        def export_students():
            export_rows = [
                (self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                 details.get("class_name", "Not Assigned"), details.get("section", "Not Assigned"))
                for sid, details in self._sorted_students()
            ]
            self._export_csv(
                "all_students.csv",
                ["Roll No.", "Student Name", "Department", "Class", "Section"],
                export_rows, "Download All Students Sheet"
            )

        self._button(actions, "Download All Students", export_students, BLUE, 205).pack(side="left", padx=(0, 10))

        def export_students_image():
            export_rows = [
                (self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                 details.get("class_name", "Not Assigned"), details.get("section", "Not Assigned"))
                for sid, details in self._sorted_students()
            ]
            self._export_table_png(
                "all_students.png", "All Students",
                ["Roll No.", "Student Name", "Department", "Class", "Section"],
                export_rows, "Save All Students as Image"
            )

        self._button(actions, "Save Students as PNG", export_students_image, GREEN, 190).pack(side="left")
        render_students()

    def show_assign_class(self):
        """Dedicated page for assigning or changing each student's class/section."""
        page = self._page("Assign Class")
        self._heading(
            page, "Assign Class & Section",
            "Choose a class and section for each student, then save the assignment."
        )

        if not self.students:
            empty = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=10)
            empty.pack(fill="x", pady=12)
            ctk.CTkLabel(
                empty, text="No students found. Register students first.",
                text_color=MUTED, font=("Arial", 16)
            ).pack(padx=20, pady=24)
            return

        if not self.classes:
            empty = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=10)
            empty.pack(fill="x", pady=12)
            ctk.CTkLabel(
                empty, text="No classes available. Create classes in Manage Classes first.",
                text_color=MUTED, font=("Arial", 16)
            ).pack(padx=20, pady=24)
            return

        toolbar = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        toolbar.pack(fill="x", pady=(0, 10))
        search_entry = ctk.CTkEntry(
            toolbar, placeholder_text="Search by roll number or student name...",
            width=330, height=38
        )
        search_entry.pack(side="left", padx=14, pady=12)
        count_label = ctk.CTkLabel(
            toolbar, text="", text_color=MUTED, font=("Arial", 14, "bold")
        )
        count_label.pack(side="right", padx=16)

        # Scrollable roster: each row has its own class/section selectors and Save button.
        roster = ctk.CTkScrollableFrame(
            page, fg_color=WHITE, corner_radius=8,
            scrollbar_button_color="#AAB8CC", scrollbar_button_hover_color=BLUE
        )
        roster.pack(fill="both", expand=True)

        header = ctk.CTkFrame(roster, fg_color=NAVY, corner_radius=0, height=44)
        header.pack(fill="x", padx=1, pady=(1, 0))
        header.pack_propagate(False)
        header.grid_columnconfigure(0, weight=1, minsize=85)
        header.grid_columnconfigure(1, weight=2, minsize=180)
        header.grid_columnconfigure(2, weight=2, minsize=190)
        header.grid_columnconfigure(3, weight=2, minsize=180)
        header.grid_columnconfigure(4, weight=1, minsize=110)
        for col, label in enumerate(("Roll No.", "Student Name", "Class", "Section", "Action")):
            ctk.CTkLabel(
                header, text=label, text_color=WHITE,
                font=("Arial", 12, "bold")
            ).grid(row=0, column=col, sticky="ew", padx=8, pady=8)

        row_widgets = []
        class_names = self._class_values()

        def build_rows(*_args):
            for item in row_widgets:
                item.destroy()
            row_widgets.clear()
            query = search_entry.get().strip().lower()
            visible = 0

            for index, (student_id, details) in enumerate(self._sorted_students()):
                name = str(details.get("name", ""))
                if query and query not in self._roll_no(student_id).lower() and query not in name.lower():
                    continue
                visible += 1
                row_bg = WHITE if visible % 2 else ROW_ALT
                row = ctk.CTkFrame(roster, fg_color=row_bg, corner_radius=0, height=58)
                row.pack(fill="x", padx=1, pady=0)
                row.pack_propagate(False)
                row_widgets.append(row)
                for col, weight, minimum in (
                    (0, 1, 85), (1, 2, 180), (2, 2, 190), (3, 2, 180), (4, 1, 110)
                ):
                    row.grid_columnconfigure(col, weight=weight, minsize=minimum)

                ctk.CTkLabel(
                    row, text=self._roll_no(student_id), text_color=NAVY,
                    font=("Arial", 12), anchor="center"
                ).grid(row=0, column=0, sticky="ew", padx=6, pady=7)
                ctk.CTkLabel(
                    row, text=name, text_color=NAVY,
                    font=("Arial", 12), anchor="w"
                ).grid(row=0, column=1, sticky="ew", padx=8, pady=7)

                current_class = details.get("class_name", "")
                selected_class = ctk.StringVar(
                    value=current_class if current_class in class_names else class_names[0]
                )
                available_sections = self._sections_for(selected_class.get())
                current_section = details.get("section", "")
                selected_section = ctk.StringVar(
                    value=current_section if current_section in available_sections
                    else (available_sections[0] if available_sections else "")
                )

                class_menu = ctk.CTkOptionMenu(
                    row, values=class_names, variable=selected_class,
                    width=165, height=34, font=("Arial", 11)
                )
                class_menu.grid(row=0, column=2, padx=8, pady=8, sticky="ew")
                section_menu = ctk.CTkOptionMenu(
                    row, values=available_sections or ["No sections"],
                    variable=selected_section, width=145, height=34,
                    font=("Arial", 11)
                )
                section_menu.grid(row=0, column=3, padx=8, pady=8, sticky="ew")

                def change_class(value, section_var=selected_section, menu=section_menu):
                    sections = self._sections_for(value)
                    menu.configure(values=sections or ["No sections"])
                    section_var.set(sections[0] if sections else "")

                class_menu.configure(command=change_class)

                def save_assignment(sid=student_id, class_var=selected_class,
                                    section_var=selected_section):
                    chosen_class = class_var.get()
                    chosen_section = section_var.get()
                    valid_sections = self._sections_for(chosen_class)
                    if chosen_class not in self.classes or chosen_section not in valid_sections:
                        messagebox.showwarning(
                            "Invalid Assignment",
                            "Please select a valid class and section.", parent=self
                        )
                        return
                    updated_students = {key: dict(value) for key, value in self.students.items()}
                    updated_students[sid]["class_name"] = chosen_class
                    updated_students[sid]["section"] = chosen_section
                    updated_students[sid]["roll_no"] = self._next_roll_no(
                        chosen_class, chosen_section, exclude_id=sid
                    )
                    if write_json(STUDENTS_FILE, updated_students):
                        self.students = updated_students
                        messagebox.showinfo(
                            "Assignment Saved",
                            f"{self._student_name(sid)} is now assigned to "
                            f"{chosen_class} - {chosen_section}.", parent=self
                        )
                        build_rows()

                # Plain button on Assign Class: no lift, shadow, animation,
                # or hover color change on this page.
                ctk.CTkButton(
                    row, text="Save", command=save_assignment,
                    fg_color=GREEN, hover_color=GREEN,
                    text_color=WHITE, width=82, height=34,
                    corner_radius=7, font=("Arial", 12, "bold"),
                    border_width=0
                ).grid(row=0, column=4, padx=8, pady=8)

            count_label.configure(text=f"Showing {visible} of {len(self.students)} student(s)")
            if visible == 0:
                empty = ctk.CTkLabel(
                    roster, text="No students match your search.",
                    text_color=MUTED, font=("Arial", 14)
                )
                empty.pack(pady=24)
                row_widgets.append(empty)

        search_entry.bind("<KeyRelease>", build_rows)
        build_rows()

    def show_register(self):
        page = self._page("Register Student")
        self._heading(page, "Register Student", "Add a new student to the system")
        form = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=10)
        form.pack(anchor="nw", fill="x", padx=3, pady=8)
        inner = ctk.CTkFrame(form, fg_color="transparent")
        inner.pack(anchor="w", padx=22, pady=18)

        name = self._field(inner, "Student Name", "Enter student name")
        department = self._field(inner, "Department", "e.g. DIT")
        class_var = ctk.StringVar(value="")
        section_var = ctk.StringVar(value="")

        ctk.CTkLabel(inner, text="Class", text_color=NAVY,
                     font=("Arial", 12, "bold")).pack(anchor="w", pady=(8, 4))
        class_menu = ctk.CTkOptionMenu(
            inner, values=self._class_values() or ["Add a class first"],
            variable=class_var, width=240, height=36,
            command=lambda value: update_sections(value)
        )
        class_menu.pack(anchor="w")

        ctk.CTkLabel(inner, text="Section", text_color=NAVY,
                     font=("Arial", 12, "bold")).pack(anchor="w", pady=(8, 4))
        section_menu = ctk.CTkOptionMenu(
            inner, values=["Select class first"], variable=section_var,
            width=240, height=36
        )
        section_menu.pack(anchor="w")
        roll_preview = ctk.CTkLabel(
            inner, text="Assigned Roll Number: 01", text_color=BLUE,
            font=("Arial", 14, "bold")
        )
        roll_preview.pack(anchor="w", pady=(10, 0))

        def update_sections(value):
            values = self._sections_for(value)
            section_menu.configure(values=values or ["No sections"])
            section_var.set(values[0] if values else "")
            if values:
                roll_preview.configure(text=(
                    "Next Roll Number: " + self._next_roll_no(value, section_var.get())
                ))
            else:
                roll_preview.configure(text="No section available")

        def update_roll_preview(_value=None):
            roll_preview.configure(text=(
                "Next Roll Number: " + self._next_roll_no(class_var.get(), section_var.get())
            ))

        section_menu.configure(command=update_roll_preview)

        if self._class_values():
            class_var.set(self._class_values()[0])
            update_sections(class_var.get())

        def register():
            student_name = name.get().strip()
            dept = department.get().strip()
            class_name = class_var.get().strip()
            section = section_var.get().strip()

            if not all([student_name, dept]):
                messagebox.showwarning("Missing Information", "Please fill Student Name and Department.")
                return
            if class_name not in self.classes or section not in self.classes.get(class_name, []):
                messagebox.showwarning("Class Required", "Please create/select a valid class and section first.")
                return

            # Internal key stays globally unique; visible roll number restarts per group.
            student_id = "STU-" + uuid.uuid4().hex[:12].upper()
            while student_id in self.students:
                student_id = "STU-" + uuid.uuid4().hex[:12].upper()
            self.students[student_id] = {
                "name": student_name,
                "department": dept,
                "class_name": class_name,
                "section": section,
                "roll_no": self._next_roll_no(class_name, section)
            }
            if write_json(STUDENTS_FILE, self.students):
                messagebox.showinfo("Success", "Student registered successfully.")
                self.show_students()

        self._button(inner, "Register Student", register, GREEN, 175).pack(anchor="w", pady=18)

    def show_delete_student(self):
        # Kept as a callable helper in case users want a dedicated delete page.
        self.show_students()

    # ----------------------------- CLASSES / SECTIONS -----------------------------

    def show_classes(self):
        page = self._page("Manage Classes")
        self._heading(page, "Manage Classes & Sections", "Create classes and add sections")

        form = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        form.pack(fill="x", pady=(0, 12))
        inner = ctk.CTkFrame(form, fg_color="transparent")
        inner.pack(anchor="w", padx=18, pady=14)

        class_entry = self._field(inner, "Class Name", "e.g. DIT")
        section_entry = self._field(inner, "Sections", "e.g. A, B, C")

        def add_class():
            class_name = class_entry.get().strip()
            sections = [part.strip() for part in section_entry.get().split(",") if part.strip()]
            if not class_name or not sections:
                messagebox.showwarning("Missing Information", "Enter a class name and at least one section.")
                return
            if class_name in self.classes:
                existing = self.classes[class_name]
                self.classes[class_name] = list(dict.fromkeys(existing + sections))
            else:
                self.classes[class_name] = sections
            if write_json(CLASSES_FILE, self.classes):
                messagebox.showinfo("Success", "Class and sections saved.")
                self.show_classes()

        self._button(inner, "Add Class / Sections", add_class, GREEN, 190).pack(anchor="w", pady=(15, 4))

        # Edit or delete an existing class and its sections.
        ctk.CTkLabel(
            page, text="Edit or Delete an Existing Class",
            text_color=NAVY, font=("Arial", 16, "bold")
        ).pack(anchor="w", pady=(10, 8))
        edit_box = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        edit_box.pack(fill="x", pady=(0, 12))
        edit_controls = ctk.CTkFrame(edit_box, fg_color="transparent")
        edit_controls.pack(fill="x", padx=15, pady=12)

        edit_class_options = self._class_values() or ["No classes"]
        edit_class_var = ctk.StringVar(value=edit_class_options[0])
        edit_class_menu = ctk.CTkOptionMenu(
            edit_controls, values=edit_class_options, variable=edit_class_var,
            width=190
        )
        edit_class_menu.grid(row=0, column=0, padx=(0, 10), pady=5, sticky="w")

        edit_name_entry = ctk.CTkEntry(
            edit_controls, placeholder_text="Updated class name", width=190, height=36
        )
        edit_name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="w")
        edit_sections_entry = ctk.CTkEntry(
            edit_controls, placeholder_text="Sections: A, B, C", width=230, height=36
        )
        edit_sections_entry.grid(row=0, column=2, padx=5, pady=5, sticky="w")

        def load_class_for_edit(selected=None):
            selected = selected or edit_class_var.get()
            if selected not in self.classes:
                return
            edit_name_entry.delete(0, "end")
            edit_name_entry.insert(0, selected)
            edit_sections_entry.delete(0, "end")
            edit_sections_entry.insert(0, ", ".join(self.classes[selected]))

        edit_class_menu.configure(command=load_class_for_edit)
        if self.classes:
            load_class_for_edit(edit_class_options[0])

        def update_class():
            old_name = edit_class_var.get().strip()
            new_name = edit_name_entry.get().strip()
            new_sections = list(dict.fromkeys(
                part.strip() for part in edit_sections_entry.get().split(",") if part.strip()
            ))
            if old_name not in self.classes:
                messagebox.showwarning("Select Class", "Please select an existing class.")
                return
            if not new_name or not new_sections:
                messagebox.showwarning("Missing Information", "Enter a class name and at least one section.")
                return
            if new_name != old_name and new_name in self.classes:
                messagebox.showwarning("Duplicate Class", "A class with that name already exists.")
                return

            # Do not remove a section that is currently assigned to a student.
            removed_sections = set(self.classes[old_name]) - set(new_sections)
            assigned_to_removed = [
                sid for sid, data in self.students.items()
                if data.get("class_name") == old_name and data.get("section") in removed_sections
            ]
            if assigned_to_removed:
                messagebox.showwarning(
                    "Sections In Use",
                    "Some students are assigned to section(s) you are removing. "
                    "Reassign those students first, then edit the class."
                )
                return

            updated_classes = dict(self.classes)
            updated_classes.pop(old_name)
            updated_classes[new_name] = new_sections
            updated_students = {sid: dict(data) for sid, data in self.students.items()}
            for data in updated_students.values():
                if data.get("class_name") == old_name:
                    data["class_name"] = new_name

            if not write_json(CLASSES_FILE, updated_classes):
                return
            if not write_json(STUDENTS_FILE, updated_students):
                # Restore the original classes file if the student update fails.
                write_json(CLASSES_FILE, self.classes)
                return
            self.classes = updated_classes
            self.students = updated_students
            messagebox.showinfo("Updated", "Class name and sections updated successfully.")
            self.show_classes()

        def delete_class():
            class_name = edit_class_var.get().strip()
            if class_name not in self.classes:
                messagebox.showwarning("Select Class", "Please select an existing class.")
                return
            assigned_students = [
                sid for sid, data in self.students.items()
                if data.get("class_name") == class_name
            ]
            if assigned_students:
                messagebox.showwarning(
                    "Class Is In Use",
                    f"{len(assigned_students)} student(s) are assigned to {class_name}. "
                    "Reassign them to another class before deleting this class."
                )
                return
            if not messagebox.askyesno(
                "Confirm Delete Class",
                f"Permanently delete class '{class_name}' and all its sections?",
                parent=self
            ):
                return
            updated_classes = dict(self.classes)
            updated_classes.pop(class_name, None)
            if write_json(CLASSES_FILE, updated_classes):
                self.classes = updated_classes
                messagebox.showinfo("Deleted", f"Class '{class_name}' was deleted.")
                self.show_classes()

        class_actions = ctk.CTkFrame(edit_box, fg_color="transparent")
        class_actions.pack(anchor="w", padx=15, pady=(0, 12))
        self._button(class_actions, "Save Class Changes", update_class, BLUE, 190).pack(side="left", padx=(0, 8))
        self._button(class_actions, "Delete Class", delete_class, RED, 145).pack(side="left")

        rows = [(class_name, ", ".join(sections)) for class_name, sections in sorted(self.classes.items())]
        self.create_table(page, ["Class Name", "Sections"], rows, [300, 300], height=6)

    # ----------------------------- ATTENDANCE -----------------------------

    def show_mark_attendance(self):
        page = self._page("Mark Attendance")
        self._heading(page, f"Mark Students as Present or Absent — {self.today}",
                      "Select a class and section to mark attendance only for that group.")
        if not self.students:
            ctk.CTkLabel(page, text="No students registered yet.", text_color=MUTED).pack(anchor="w")
            return

        controls = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        controls.pack(fill="x", pady=(0, 10))
        control_row = ctk.CTkFrame(controls, fg_color="transparent")
        control_row.pack(anchor="w", padx=14, pady=12)
        ctk.CTkLabel(control_row, text="Class", text_color=NAVY,
                     font=("Arial", 12, "bold")).pack(side="left", padx=(0, 7))
        class_options = ["All Classes"] + sorted(self.classes.keys())
        class_var = ctk.StringVar(value="All Classes")
        class_menu = ctk.CTkOptionMenu(control_row, values=class_options,
                                       variable=class_var, width=160)
        class_menu.pack(side="left", padx=(0, 14))
        ctk.CTkLabel(control_row, text="Section", text_color=NAVY,
                     font=("Arial", 16, "bold")).pack(side="left", padx=(0, 7))
        section_var = ctk.StringVar(value="All Sections")
        section_menu = ctk.CTkOptionMenu(control_row, values=["All Sections"],
                                         variable=section_var, width=145)
        section_menu.pack(side="left", padx=(0, 14))
        table_holder = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=0)
        table_holder.pack(fill="both", expand=True)

        def update_sections(_value=None):
            selected_class = class_var.get()
            sections = ["All Sections"]
            if selected_class != "All Classes":
                sections += self._sections_for(selected_class)
            section_menu.configure(values=sections)
            if section_var.get() not in sections:
                section_var.set("All Sections")
            render_table()

        def render_table():
            for widget in table_holder.winfo_children():
                widget.destroy()
            selected_class = class_var.get()
            selected_section = section_var.get()
            filtered = [
                (sid, details) for sid, details in self._sorted_students()
                if (selected_class == "All Classes" or details.get("class_name", "Not Assigned") == selected_class)
                and (selected_section == "All Sections" or details.get("section", "Not Assigned") == selected_section)
            ]
            count_label.configure(text=f"Showing {len(filtered)} student(s)")
            if not filtered:
                ctk.CTkLabel(table_holder, text="No students found for this class/section.",
                             text_color=MUTED).pack(anchor="w", padx=12, pady=15)
                return
            header = ["Roll No.", "Student Name", "Department", "Class", "Section", "Today's Status", "Mark Attendance"]
            widths = [105, 170, 130, 120, 90, 130, 200]
            for col, title in enumerate(header):
                cell = tk.Frame(table_holder, bg=NAVY, highlightbackground="black",
                                highlightthickness=1, height=42, width=widths[col])
                cell.grid(row=0, column=col, sticky="nsew")
                cell.grid_propagate(False)
                tk.Label(cell, text=title, bg=NAVY, fg=WHITE,
                         font=("Arial", 10, "bold")).place(relx=.5, rely=.5, anchor="center")
            table_cells = []
            for row_index, (sid, details) in enumerate(filtered, start=1):
                values = [self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                          details.get("class_name", "Not Assigned"), details.get("section", "Not Assigned"),
                          self.attendance.get(sid, {}).get(self.today, "Not Marked")]
                row_cells = []
                for col, value in enumerate(values):
                    bg = WHITE if row_index % 2 else ROW_ALT
                    cell = tk.Frame(table_holder, bg=bg, highlightbackground="black",
                                    highlightthickness=1, height=42, width=widths[col])
                    cell.grid(row=row_index, column=col, sticky="nsew")
                    cell.grid_propagate(False)
                    tk.Label(cell, text=str(value), bg=bg, fg=NAVY,
                             font=("Arial", 10)).place(relx=.5, rely=.5, anchor="center")
                    row_cells.append(cell)
                action_cell = tk.Frame(table_holder, bg=WHITE if row_index % 2 else ROW_ALT,
                                       highlightbackground="black", highlightthickness=1,
                                       height=42, width=widths[6])
                action_cell.grid(row=row_index, column=6, sticky="nsew")
                action_cell.grid_propagate(False)
                row_cells.append(action_cell)
                def mark(student_id=sid, status="Present"):
                    self.attendance.setdefault(student_id, {})[self.today] = status
                    if write_json(ATTENDANCE_FILE, self.attendance):
                        render_table()
                # Simple static attendance buttons: no 3D lift, animation, or hover change.
                ctk.CTkButton(
                    action_cell, text="Present",
                    command=lambda student_id=sid: mark(student_id, "Present"),
                    fg_color=GREEN, hover_color=GREEN, text_color=WHITE,
                    width=76, height=27, corner_radius=4,
                    font=("Arial", 10, "bold"), border_width=0
                ).place(relx=.27, rely=.5, anchor="center")
                ctk.CTkButton(
                    action_cell, text="Absent",
                    command=lambda student_id=sid: mark(student_id, "Absent"),
                    fg_color=RED, hover_color=RED, text_color=WHITE,
                    width=72, height=27, corner_radius=4,
                    font=("Arial", 10, "bold"), border_width=0
                ).place(relx=.73, rely=.5, anchor="center")
                table_cells.append(row_cells)
            for col, width in enumerate(widths):
                table_holder.grid_columnconfigure(col, weight=1, minsize=width)
            table_holder.grid_rowconfigure(0, weight=0, minsize=42)
            for row_num in range(1, len(filtered) + 1):
                table_holder.grid_rowconfigure(row_num, weight=0, minsize=42)
            def resize_table(event):
                minimum = sum(widths)
                available = max(1, event.width)
                extra = max(0, available - minimum)
                total = sum(widths)
                actual = [w + int(extra * w / total) for w in widths]
                actual[-1] += available - sum(actual) if available >= minimum else 0
                for col, width in enumerate(actual):
                    table_holder.grid_columnconfigure(col, weight=0, minsize=width)
                    for row_cells in table_cells:
                        row_cells[col].configure(width=width)
            table_holder.bind("<Configure>", resize_table)

        count_label = ctk.CTkLabel(control_row, text="", text_color=MUTED,
                                   font=("Arial", 17))
        count_label.pack(side="left", padx=8)
        class_menu.configure(command=update_sections)
        section_menu.configure(command=lambda _v: render_table())
        update_sections()

    # ----------------------------- SEARCH / HISTORY -----------------------------

    def show_date_search(self):
        page = self._page("Search by Date")
        self._heading(page, "Attendance Search by Date", "View attendance records for a selected date")
        controls = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        controls.pack(fill="x", pady=(0, 10))
        row = ctk.CTkFrame(controls, fg_color="transparent")
        row.pack(anchor="w", padx=15, pady=14)
        ctk.CTkLabel(row, text="Date (YYYY-MM-DD)", text_color=NAVY,
                     font=("Arial", 12, "bold")).pack(side="left", padx=(0, 10))
        date_entry = ctk.CTkEntry(row, width=170, height=34)
        date_entry.insert(0, self.today)
        date_entry.pack(side="left", padx=5)
        result_holder = ctk.CTkFrame(page, fg_color="transparent")
        result_holder.pack(fill="both", expand=True)

        def search():
            for widget in result_holder.winfo_children():
                widget.destroy()
            selected_date = date_entry.get().strip()
            try:
                datetime.strptime(selected_date, "%Y-%m-%d")
            except ValueError:
                messagebox.showwarning("Invalid Date", "Enter date in YYYY-MM-DD format.")
                return
            rows = []
            for sid, history in sorted(self.attendance.items()):
                if isinstance(history, dict) and selected_date in history:
                    rows.append((
                        self._roll_no(sid), self._student_name(sid),
                        self._student_info(sid, "department"),
                        self._student_info(sid, "class_name"),
                        self._student_info(sid, "section"),
                        history[selected_date]
                    ))
            if not rows:
                ctk.CTkLabel(result_holder, text="No attendance records found for this date.",
                             text_color=MUTED).pack(anchor="w", pady=10)
                return
            self.create_table(
                result_holder,
                ["Roll No.", "Student Name", "Department", "Class", "Section", "Status"],
                rows, [110, 190, 150, 140, 110, 120]
            )

        self._button(row, "Search", search, BLUE, 100).pack(side="left", padx=10)

    def show_student_history(self):
        page = self._page("Student History")
        self._heading(page, "Student Attendance History", "Select a student to view their attendance history")
        controls = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        controls.pack(fill="x", pady=(0, 10))
        row = ctk.CTkFrame(controls, fg_color="transparent")
        row.pack(anchor="w", padx=15, pady=14)
        ctk.CTkLabel(row, text="Student", text_color=NAVY,
                     font=("Arial", 12, "bold")).pack(side="left", padx=(0, 10))
        history_options = {self._student_label(sid): sid for sid, _details in self._sorted_students()}
        if not history_options:
            history_options = {"No students": ""}
        selected_student = ctk.StringVar(value=next(iter(history_options)))
        ctk.CTkOptionMenu(
            row, values=list(history_options), variable=selected_student, width=360
        ).pack(side="left", padx=5)
        result_holder = ctk.CTkFrame(page, fg_color="transparent")
        result_holder.pack(fill="both", expand=True)

        def search():
            for widget in result_holder.winfo_children():
                widget.destroy()
            sid = history_options.get(selected_student.get(), "")
            if not sid:
                messagebox.showwarning("Missing Student", "Select a student first.")
                return
            history = self.attendance.get(sid, {})
            if not history:
                ctk.CTkLabel(result_holder, text="No attendance history found.",
                             text_color=MUTED).pack(anchor="w", pady=10)
                return
            rows = [(self._roll_no(sid), self._student_name(sid), day, status)
                    for day, status in sorted(history.items())]
            self.create_table(
                result_holder, ["Roll No.", "Student Name", "Date", "Status"],
                rows, [130, 220, 180, 150]
            )

        self._button(row, "Search History", search, BLUE, 145).pack(side="left", padx=10)

    # ----------------------------- REPORTS -----------------------------

    def show_reports(self):
        page = self._page("Attendance Reports")
        self._heading(page, "Attendance Reports", "Filter attendance summaries by class and section.", subtitle_size=21)
        controls = ctk.CTkFrame(page, fg_color=WHITE, corner_radius=8)
        controls.pack(fill="x", pady=(0, 10))
        row = ctk.CTkFrame(controls, fg_color="transparent")
        row.pack(anchor="w", padx=14, pady=12)
        ctk.CTkLabel(row, text="Class", text_color=NAVY,
                     font=("Arial", 16, "bold")).pack(side="left", padx=(0, 7))
        class_options = ["All Classes"] + sorted(self.classes.keys())
        class_var = ctk.StringVar(value="All Classes")
        class_menu = ctk.CTkOptionMenu(row, values=class_options, variable=class_var, width=175, font=("Arial", 16))
        class_menu.pack(side="left", padx=(0, 14))
        ctk.CTkLabel(row, text="Section", text_color=NAVY,
                     font=("Arial", 16, "bold")).pack(side="left", padx=(0, 7))
        section_var = ctk.StringVar(value="All Sections")
        section_menu = ctk.CTkOptionMenu(row, values=["All Sections"], variable=section_var, width=165, font=("Arial", 16))
        section_menu.pack(side="left", padx=(0, 14))
        report_actions = ctk.CTkFrame(page, fg_color="transparent")
        report_actions.pack(fill="x", pady=(0, 8))
        result_holder = ctk.CTkFrame(page, fg_color="transparent")
        result_holder.pack(fill="both", expand=True)
        report_export_data = {"rows": []}

        def export_report():
            self._export_csv(
                "attendance_report.csv",
                ["Roll No.", "Student Name", "Department", "Class", "Section",
                 "Present", "Absent", "Attendance Rate"],
                report_export_data["rows"], "Download Attendance Report"
            )

        self._button(report_actions, "Download Attendance Report", export_report, BLUE, 235).pack(side="left", padx=(0, 10))

        def export_report_image():
            subtitle = f"Class: {class_var.get()}    Section: {section_var.get()}    Students: {report_export_data.get('student_count', 0)}    Present: {report_export_data.get('present', 0)}    Absent: {report_export_data.get('absent', 0)}    Overall Rate: {report_export_data.get('rate', '0.0%')}"
            self._export_table_png(
                "attendance_report.png", "Attendance Report",
                ["Roll No.", "Student Name", "Department", "Class", "Section",
                 "Present", "Absent", "Attendance Rate"],
                report_export_data["rows"], "Save Attendance Report as Image", subtitle
            )

        self._button(report_actions, "Save Report as PNG", export_report_image, GREEN, 190).pack(side="left")

        def update_sections(_value=None):
            sections = ["All Sections"]
            if class_var.get() != "All Classes":
                sections += self._sections_for(class_var.get())
            section_menu.configure(values=sections)
            if section_var.get() not in sections:
                section_var.set("All Sections")
            render_report()

        def render_report():
            for widget in result_holder.winfo_children():
                widget.destroy()
            selected_class = class_var.get()
            selected_section = section_var.get()
            selected_students = [
                (sid, details) for sid, details in self._sorted_students()
                if (selected_class == "All Classes" or details.get("class_name", "Not Assigned") == selected_class)
                and (selected_section == "All Sections" or details.get("section", "Not Assigned") == selected_section)
            ]
            all_dates = sorted({day for sid, _ in selected_students
                                for day in self.attendance.get(sid, {})
                                if isinstance(self.attendance.get(sid, {}), dict)})
            rows = []
            total_present = total_absent = 0
            for sid, details in selected_students:
                history = self.attendance.get(sid, {})
                present = sum(1 for status in history.values() if status == "Present")
                absent = sum(1 for status in history.values() if status == "Absent")
                total = present + absent
                total_present += present
                total_absent += absent
                rate = f"{present / total * 100:.1f}%" if total else "0.0%"
                rows.append((self._roll_no(sid), details.get("name", ""), details.get("department", ""),
                             details.get("class_name", "Not Assigned"),
                             details.get("section", "Not Assigned"), present, absent, rate))
            total = total_present + total_absent
            overall_rate = f"{total_present / total * 100:.1f}%" if total else "0.0%"
            report_export_data["rows"] = list(rows)
            report_export_data.update({
                "student_count": len(selected_students), "present": total_present,
                "absent": total_absent, "rate": overall_rate
            })
            summary = ctk.CTkFrame(result_holder, fg_color=WHITE, corner_radius=8)
            summary.pack(fill="x", pady=(0, 10))
            scope = selected_class if selected_class != "All Classes" else "All Classes"
            if selected_section != "All Sections":
                scope += f" — Section {selected_section}"
            ctk.CTkLabel(summary,
                         text=f"{scope}   |   Students: {len(selected_students)}   |   Present: {total_present}   |   Absent: {total_absent}   |   Overall Rate: {overall_rate}   |   Recorded Dates: {len(all_dates)}",
                         text_color=NAVY, font=("Arial", 18, "bold")).pack(anchor="w", padx=14, pady=13)
            if not rows:
                ctk.CTkLabel(result_holder, text="No students found for this class/section.",
                             text_color=MUTED).pack(anchor="w", pady=10)
                return
            self.create_table(result_holder,
                ["Roll No.", "Student Name", "Department", "Class", "Section",
                 "Present", "Absent", "Attendance Rate"],
                rows, [100, 170, 130, 120, 95, 85, 85, 130], fill_height=False)

        class_menu.configure(command=update_sections)
        section_menu.configure(command=lambda _v: render_report())
        render_report()

    # ----------------------------- DELETE STUDENT DIALOG -----------------------------

    def delete_student_dialog(self):
        if not self.students:
            messagebox.showinfo("No Students", "There are no students to delete.")
            return
        dialog = ctk.CTkToplevel(self)
        dialog.title("Delete Student")
        dialog.geometry("420x250")
        dialog.transient(self)
        dialog.grab_set()
        dialog.configure(fg_color=BG)

        ctk.CTkLabel(dialog, text="Delete Student", text_color=NAVY,
                     font=("Arial", 20, "bold")).pack(pady=(22, 8))
        delete_option_map = {self._student_label(sid): sid for sid, _details in self._sorted_students()}
        options = list(delete_option_map)
        selected = ctk.StringVar(value=options[0])
        ctk.CTkOptionMenu(dialog, values=options, variable=selected, width=300).pack(pady=12)

        def delete():
            sid = delete_option_map.get(selected.get())
            if sid not in self.students:
                return
            confirmed = messagebox.askyesno(
                "Confirm Permanent Deletion",
                f"Delete {self._student_label(sid)} and their entire attendance history?\n"
                "This cannot be undone.",
                parent=dialog
            )
            if not confirmed:
                return
            self.students.pop(sid, None)
            self.attendance.pop(sid, None)
            if write_json(STUDENTS_FILE, self.students) and write_json(ATTENDANCE_FILE, self.attendance):
                dialog.destroy()
                messagebox.showinfo("Deleted", "Student and attendance history deleted.")
                self.show_students()

        self._button(dialog, "Delete Student", delete, RED, 160).pack(pady=12)

    def run(self):
        self.mainloop()


if __name__ == "__main__":
    app = SmartAttendanceApp()
    app.run()
