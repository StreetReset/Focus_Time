import json
import random
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog

import customtkinter as ctk


APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
ICON_FILE = BUNDLE_DIR / "assets" / "focus_timer.ico"
DATA_FILE = APP_DIR / "focus_timer_data.json"
SAVE_INTERVAL_MS = 5000
CONTROL_HEIGHT = 40
FOCUS_TIME_MASK = [
    "XXXXXX XXXXXX  XXXXX  XX   XX XXXXXXX    XXXXXXXX XX XXX    XXX XXXXXXX",
    "XX     XX  XX XX   XX XX   XX XX            XX    XX XXXX  XXXX XX     ",
    "XXXXX  XX  XX XX      XX   XX XXXXXXX       XX    XX XX XXXX XX XXXXX  ",
    "XX     XX  XX XX   XX XX   XX      XX       XX    XX XX  XX  XX XX     ",
    "XX     XXXXXX  XXXXX   XXXXX  XXXXXXX       XX    XX XX      XX XXXXXXX",
]
BG = "#000000"
PANEL = "#050505"
PANEL_SOFT = "#070707"
TEXT = "#f5f5f5"
MUTED = "#9a9a9a"
BLUE = "#f5f5f5"
BLUE_DARK = "#d0d0d0"
GREEN = "#ffffff"
RED = "#ffffff"
TIMER_GLOW = "#0b0b0b"
TIMER_IDLE = "#000000"
HEADER_BG = "#000000"
HEADER_DIM = "#242424"
HEADER_GRID = "#f2f2f2"
MONO_FONT = "Cascadia Mono"


class FocusTimerApp:
    def __init__(self, root):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.root = root
        self.root.title("Focus Time")
        self.set_window_icon()
        self.root.geometry("960x540")
        self.root.minsize(840, 500)
        self.root.configure(fg_color=BG)
        try:
            self.root.attributes("-alpha", 0.0)
        except tk.TclError:
            pass

        self.activities = []
        self.active_id = None
        self.selected_id = None
        self.activity_buttons = {}
        self.header_frame_count = 0
        self.block_fall = {}
        self.header_mode = "idle"
        self.header_transition_frame = 0
        self.pausing_missing = set()
        self.pause_block_states = {}
        self.pause_capture_frame = 0
        self.pending_delete_id = None
        self.confirm_controls = None

        self.load_data()
        self.build_ui()
        self.render()
        self.fade_in()
        self.animate_header()
        self.tick()
        self.autosave()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def set_window_icon(self):
        if not ICON_FILE.exists():
            return
        try:
            self.root.iconbitmap(default=str(ICON_FILE))
        except tk.TclError:
            pass

    def build_ui(self):
        self.root.grid_columnconfigure(0, weight=0)
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self.root, width=260, corner_radius=0, fg_color=PANEL_SOFT)
        self.sidebar.grid(row=0, column=0, sticky="ns", padx=(10, 6), pady=10)
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self.sidebar,
            text="Занятия",
            text_color=TEXT,
            font=ctk.CTkFont(MONO_FONT, 17, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 8))

        self.activity_list = ctk.CTkScrollableFrame(
            self.sidebar,
            fg_color="#000000",
            corner_radius=0,
            scrollbar_button_color="#000000",
            scrollbar_button_hover_color="#000000",
            scrollbar_fg_color="#000000",
            width=220,
        )
        self.activity_list.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 8))
        self.activity_list.grid_columnconfigure(0, weight=1)

        add_box = ctk.CTkFrame(self.sidebar, fg_color="#000000", corner_radius=0)
        add_box.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 12))
        add_box.configure(height=CONTROL_HEIGHT + 16)
        add_box.grid_propagate(False)
        add_box.grid_columnconfigure(0, weight=1)
        add_box.grid_rowconfigure(0, weight=1, minsize=CONTROL_HEIGHT)

        self.name_var = tk.StringVar()
        self.name_entry = ctk.CTkEntry(
            add_box,
            textvariable=self.name_var,
            placeholder_text="Новое занятие",
            height=CONTROL_HEIGHT,
            corner_radius=0,
            border_width=1,
            border_color="#5a5a5a",
            fg_color="#000000",
            text_color=TEXT,
            placeholder_text_color="#777777",
            font=ctk.CTkFont(MONO_FONT, 12),
        )
        self.name_entry.grid(row=0, column=0, sticky="nsew", padx=(8, 6), pady=8)
        self.name_entry.bind("<Return>", lambda _event: self.add_activity())

        self.add_button = ctk.CTkButton(
            add_box,
            text="+",
            width=42,
            height=CONTROL_HEIGHT,
            corner_radius=0,
            fg_color="#f5f5f5",
            hover_color="#d0d0d0",
            text_color="#000000",
            font=ctk.CTkFont(MONO_FONT, 18, "bold"),
            command=self.add_activity,
        )
        self.add_button.grid(row=0, column=1, sticky="nsew", padx=(0, 8), pady=8)

        self.main = ctk.CTkFrame(self.root, corner_radius=0, fg_color=PANEL)
        self.main.grid(row=0, column=1, sticky="nsew", padx=(6, 10), pady=10)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(self.main, height=120, corner_radius=0, fg_color=HEADER_BG)
        self.header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        self.header.grid_propagate(False)
        self.header.grid_columnconfigure(0, weight=1)
        self.header.grid_rowconfigure(0, weight=1)

        self.header_canvas = tk.Canvas(
            self.header,
            bg=HEADER_BG,
            highlightthickness=0,
            bd=0,
        )
        self.header_canvas.grid(row=0, column=0, sticky="nsew", padx=10, pady=6)
        self.header_canvas.bind("<Configure>", lambda _event: self.draw_header_banner())

        center = ctk.CTkFrame(self.main, fg_color="transparent")
        center.grid(row=1, column=0, sticky="nsew", padx=20, pady=(4, 0))
        center.grid_columnconfigure(0, weight=1)
        center.grid_rowconfigure(0, weight=2)
        center.grid_rowconfigure(5, weight=3)

        self.activity_var = tk.StringVar(value="")
        self.activity_label = ctk.CTkLabel(
            center,
            textvariable=self.activity_var,
            text_color=TEXT,
            font=ctk.CTkFont(MONO_FONT, 22, "bold"),
            wraplength=460,
        )
        self.activity_label.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self.timer_var = tk.StringVar(value="00:00:00")
        self.timer_shell = ctk.CTkFrame(
            center,
            fg_color=TIMER_IDLE,
            corner_radius=0,
            border_width=1,
            border_color="#4a4a4a",
        )
        self.timer_shell.grid(row=2, column=0, sticky="n", pady=(0, 8), padx=14)
        self.timer_shell.grid_columnconfigure(0, weight=1)

        self.timer_label = ctk.CTkLabel(
            self.timer_shell,
            textvariable=self.timer_var,
            text_color=TEXT,
            font=ctk.CTkFont(MONO_FONT, 38, "normal"),
        )
        self.timer_label.grid(row=0, column=0, sticky="nsew", padx=20, pady=6)

        self.detail_var = tk.StringVar(value="Все часы будут сохранены локально")
        ctk.CTkLabel(
            center,
            textvariable=self.detail_var,
            text_color=MUTED,
            font=ctk.CTkFont(MONO_FONT, 12),
        ).grid(row=3, column=0, sticky="n")

        self.controls = ctk.CTkFrame(self.main, fg_color="transparent")
        self.controls.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 12))
        for column in range(4):
            self.controls.grid_columnconfigure(column, weight=1, uniform="actions")
        self.controls.grid_rowconfigure(0, weight=1, minsize=CONTROL_HEIGHT)

        self.start_pause_button = ctk.CTkButton(
            self.controls,
            text="Старт",
            width=0,
            height=CONTROL_HEIGHT,
            corner_radius=0,
            fg_color="#f5f5f5",
            hover_color="#d0d0d0",
            text_color="#000000",
            border_width=1,
            border_color="#f5f5f5",
            font=ctk.CTkFont(MONO_FONT, 14, "bold"),
            command=self.toggle_selected,
        )
        self.start_pause_button.grid(row=0, column=0, sticky="ew", padx=6)

        self.rename_button = self.secondary_button(self.controls, "Переименовать", self.rename_selected)
        self.rename_button.grid(row=0, column=1, sticky="ew", padx=6)

        self.reset_button = self.secondary_button(self.controls, "Сброс", self.reset_selected)
        self.reset_button.grid(row=0, column=2, sticky="ew", padx=6)

        self.delete_button = self.secondary_button(self.controls, "Удалить", self.delete_selected)
        self.delete_button.grid(row=0, column=3, sticky="ew", padx=6)

        self.name_entry.focus_set()

    def secondary_button(self, parent, text, command):
        return ctk.CTkButton(
            parent,
            text=text,
            width=0,
            height=CONTROL_HEIGHT,
            corner_radius=0,
            fg_color="#000000",
            hover_color="#161616",
            text_color=TEXT,
            border_width=1,
            border_color="#5a5a5a",
            font=ctk.CTkFont(MONO_FONT, 12),
            command=command,
        )

    def load_data(self):
        if not DATA_FILE.exists():
            return

        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            self.activities = raw.get("activities", [])
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Ошибка данных", "Не удалось прочитать сохраненные занятия. Создан новый список.")
            self.activities = []

        for activity in self.activities:
            activity.setdefault("id", str(int(time.time() * 1000)))
            activity.setdefault("name", "Без названия")
            activity.setdefault("elapsed", 0)
            activity["started_at"] = None

        if self.activities:
            self.selected_id = self.activities[0]["id"]

    def save_data(self):
        saved_activities = []
        for activity in self.activities:
            saved = dict(activity)
            saved["elapsed"] = self.elapsed_for(activity)
            saved["started_at"] = None
            saved_activities.append(saved)

        DATA_FILE.write_text(
            json.dumps({"active_id": None, "activities": saved_activities}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_activity(self):
        name = self.name_var.get().strip()
        if not name:
            self.detail_var.set("Введите название занятия")
            self.name_entry.focus_set()
            return

        activity = {
            "id": str(int(time.time() * 1000)),
            "name": name,
            "elapsed": 0,
            "started_at": None,
        }
        self.activities.append(activity)
        self.selected_id = activity["id"]
        self.name_var.set("")
        self.save_data()
        self.render()

    def select_activity(self, activity_id):
        self.selected_id = activity_id
        self.render()

    def get_selected(self):
        if not self.selected_id and self.activities:
            self.selected_id = self.activities[0]["id"]
        return next((activity for activity in self.activities if activity["id"] == self.selected_id), None)

    def toggle_selected(self):
        activity = self.get_selected()
        if not activity:
            self.detail_var.set("Сначала добавьте занятие")
            return

        if activity["id"] == self.active_id:
            self.pause_activity(activity)
        else:
            self.start_activity(activity)

        self.save_data()
        self.render()

    def start_activity(self, activity):
        if self.active_id:
            active = next((item for item in self.activities if item["id"] == self.active_id), None)
            if active:
                self.pause_activity(active)

        activity["started_at"] = time.time()
        self.active_id = activity["id"]
        self.set_header_mode("starting")

    def pause_activity(self, activity):
        if activity.get("started_at"):
            activity["elapsed"] += max(0, int(time.time() - activity["started_at"]))
        activity["started_at"] = None
        if activity["id"] == self.active_id:
            self.active_id = None
            self.set_header_mode("pausing")

    def rename_selected(self):
        activity = self.get_selected()
        if not activity:
            self.detail_var.set("Сначала выберите занятие")
            return

        new_name = simpledialog.askstring("Переименовать", "Название занятия:", initialvalue=activity["name"])
        if new_name and new_name.strip():
            activity["name"] = new_name.strip()
            self.save_data()
            self.render()

    def reset_selected(self):
        activity = self.get_selected()
        if not activity:
            self.detail_var.set("Сначала выберите занятие")
            return

        if messagebox.askyesno("Сброс", f"Сбросить время для «{activity['name']}»?"):
            activity["elapsed"] = 0
            activity["started_at"] = time.time() if activity["id"] == self.active_id else None
            self.save_data()
            self.render()

    def delete_selected(self):
        activity = self.get_selected()
        if not activity:
            self.detail_var.set("Сначала выберите занятие")
            return

        self.show_delete_confirm(activity)

    def show_delete_confirm(self, activity):
        if self.confirm_controls is not None:
            return

        self.pending_delete_id = activity["id"]
        self.controls.grid_remove()
        self.confirm_controls = ctk.CTkFrame(self.main, fg_color="transparent")
        self.confirm_controls.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 12))
        self.confirm_controls.grid_columnconfigure(0, weight=2, uniform="delete_confirm")
        self.confirm_controls.grid_columnconfigure(1, weight=1, uniform="delete_confirm")
        self.confirm_controls.grid_columnconfigure(2, weight=1, uniform="delete_confirm")
        self.confirm_controls.grid_rowconfigure(0, weight=1, minsize=CONTROL_HEIGHT)

        ctk.CTkLabel(
            self.confirm_controls,
            text=f"DELETE «{activity['name']}»?",
            text_color=TEXT,
            fg_color="#000000",
            corner_radius=0,
            font=ctk.CTkFont(MONO_FONT, 12, "bold"),
            anchor="center",
        ).grid(row=0, column=0, sticky="nsew", padx=6)

        ctk.CTkButton(
            self.confirm_controls,
            text="DELETE",
            height=CONTROL_HEIGHT,
            corner_radius=0,
            fg_color="#f5f5f5",
            hover_color="#d0d0d0",
            text_color="#000000",
            border_width=1,
            border_color="#f5f5f5",
            font=ctk.CTkFont(MONO_FONT, 12, "bold"),
            command=self.confirm_delete,
        ).grid(row=0, column=1, sticky="ew", padx=6)

        ctk.CTkButton(
            self.confirm_controls,
            text="CANCEL",
            height=CONTROL_HEIGHT,
            corner_radius=0,
            fg_color="#000000",
            hover_color="#161616",
            text_color=TEXT,
            border_width=1,
            border_color="#5a5a5a",
            font=ctk.CTkFont(MONO_FONT, 12),
            command=self.cancel_delete,
        ).grid(row=0, column=2, sticky="ew", padx=6)

    def cancel_delete(self):
        if self.confirm_controls is not None:
            self.confirm_controls.destroy()
        self.confirm_controls = None
        self.pending_delete_id = None
        if hasattr(self, "controls"):
            self.controls.grid()

    def confirm_delete(self):
        activity = next((item for item in self.activities if item["id"] == self.pending_delete_id), None)
        self.cancel_delete()
        if not activity:
            return

        self.activities = [item for item in self.activities if item["id"] != activity["id"]]
        if self.active_id == activity["id"]:
            self.active_id = None
        self.selected_id = self.activities[0]["id"] if self.activities else None
        self.save_data()
        self.render()

    def elapsed_for(self, activity):
        elapsed = int(activity.get("elapsed", 0))
        if activity["id"] == self.active_id and activity.get("started_at"):
            elapsed += max(0, int(time.time() - activity["started_at"]))
        return elapsed

    def format_time(self, seconds):
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def render(self):
        selected = self.get_selected()
        self.render_activity_list()

        if not selected:
            self.activity_var.set("")
            self.activity_label.grid_remove()
            self.timer_var.set("00:00:00")
            self.detail_var.set("Все часы будут сохранены локально")
            self.timer_shell.configure(fg_color=TIMER_IDLE, border_color="#4a4a4a")
            self.timer_label.configure(text_color=TEXT)
            self.start_pause_button.configure(text="Старт", state="disabled")
            self.rename_button.configure(state="disabled")
            self.reset_button.configure(state="disabled")
            self.delete_button.configure(state="disabled")
            return

        running = selected["id"] == self.active_id
        seconds = self.elapsed_for(selected)
        hours_decimal = seconds / 3600

        self.activity_label.grid()
        self.activity_var.set(selected["name"])
        self.timer_var.set(self.format_time(seconds))
        self.detail_var.set(("Идет работа" if running else "На паузе") + f"  •  всего {hours_decimal:.2f} ч")
        self.timer_shell.configure(
            fg_color=TIMER_GLOW if running else TIMER_IDLE,
            border_color="#f5f5f5" if running else "#4a4a4a",
        )
        self.timer_label.configure(text_color=TEXT)
        self.start_pause_button.configure(text="Пауза" if running else "Старт", state="normal")
        self.start_pause_button.configure(
            fg_color="#f5f5f5",
            hover_color="#d0d0d0",
            text_color="#000000",
            border_width=1,
            border_color="#f5f5f5",
        )
        self.rename_button.configure(state="normal")
        self.reset_button.configure(state="normal")
        self.delete_button.configure(state="normal")

    def render_activity_list(self):
        existing_ids = set(self.activity_buttons)
        current_ids = {activity["id"] for activity in self.activities}

        for removed_id in existing_ids - current_ids:
            self.activity_buttons[removed_id].destroy()
            del self.activity_buttons[removed_id]

        for index, activity in enumerate(self.activities):
            running = activity["id"] == self.active_id
            selected = activity["id"] == self.selected_id
            time_text = self.format_time(self.elapsed_for(activity))
            text = f"{'● ' if running else ''}{activity['name']}\n{time_text}"

            fg = "#f5f5f5" if selected else ("#101010" if running else "#000000")
            hover = "#d0d0d0" if selected else "#161616"
            text_color = "#000000" if selected else TEXT
            border = "#f5f5f5" if selected or running else "#4a4a4a"

            if activity["id"] not in self.activity_buttons:
                button = ctk.CTkButton(
                    self.activity_list,
                    text=text,
                    height=58,
                    width=0,
                    corner_radius=0,
                    anchor="w",
                    border_width=1,
                    font=ctk.CTkFont(MONO_FONT, 12),
                    command=lambda item_id=activity["id"]: self.select_activity(item_id),
                )
                button.grid(row=index, column=0, sticky="ew", padx=6, pady=5)
                self.activity_buttons[activity["id"]] = button
            else:
                button = self.activity_buttons[activity["id"]]
                button.grid(row=index, column=0, sticky="ew", padx=6, pady=5)

            button.configure(
                text=text,
                fg_color=fg,
                hover_color=hover,
                text_color=text_color,
                border_color=border,
            )

    def has_running_activity(self):
        return self.active_id is not None

    def set_header_mode(self, mode):
        if self.header_mode == mode:
            return
        if mode == "pausing":
            self.pausing_missing = self.current_missing_blocks()
            self.pause_block_states = {}
            self.pause_capture_frame = self.header_transition_frame
        self.header_mode = mode
        self.header_transition_frame = 0

    def current_missing_blocks(self):
        if self.header_mode != "running":
            return set()

        missing = set()
        for row, line in enumerate(FOCUS_TIME_MASK):
            for col, char in enumerate(line):
                if char == " ":
                    continue
                fall = self.block_fall.get((row, col))
                if not fall:
                    continue
                duration = fall["duration"]
                hold_before = 44
                fall_end = hold_before + duration
                gone_hold = 38
                rebuild_duration = 30
                rebuild_start = fall_end + gone_hold
                rebuild_end = rebuild_start + rebuild_duration
                raw_phase = self.header_transition_frame - fall["delay"]
                if raw_phase < 0:
                    continue
                phase = raw_phase % 150
                if fall_end <= phase < rebuild_end:
                    missing.add((row, col))
        return missing

    def fade_in(self, value=0.0):
        try:
            self.root.attributes("-alpha", min(value, 1.0))
        except tk.TclError:
            return
        if value < 1.0:
            self.root.after(18, lambda: self.fade_in(value + 0.08))

    def draw_header_banner(self):
        if not hasattr(self, "header_canvas"):
            return

        width = max(self.header_canvas.winfo_width(), 1)
        height = max(self.header_canvas.winfo_height(), 1)
        rows = len(FOCUS_TIME_MASK)
        cols = max(len(line) for line in FOCUS_TIME_MASK)
        cell = max(4, min(11, int(min((width - 90) / cols, (height - 38) / rows))))
        gap = max(1, cell // 5)
        block = max(3, cell - gap)
        text_width = cols * cell
        text_height = rows * cell
        start_x = max(8, (width - text_width) / 2)
        start_y = max(10, (height - text_height) / 2 + 8)
        mode = self.header_mode
        running = mode == "running"
        idle_cycle = cols + 188
        cycle = 150 if running else idle_cycle

        self.header_canvas.delete("all")
        self.header_canvas.create_rectangle(0, 0, width, height, fill=HEADER_BG, outline="")
        self.header_canvas.create_rectangle(0, 0, width - 1, height - 1, outline="#3a3a3a", width=1)

        for row, line in enumerate(FOCUS_TIME_MASK):
            for col, char in enumerate(line):
                if char == " ":
                    continue

                target_x = start_x + col * cell
                target_y = start_y + row * cell
                key = (row, col)
                if key not in self.block_fall:
                    self.block_fall[key] = {
                        "delay": random.randrange(150),
                        "duration": random.randrange(20, 42),
                        "drift": random.uniform(-1.35, 1.35),
                    }
                self.header_canvas.create_rectangle(
                    target_x,
                    target_y,
                    target_x + block,
                    target_y + block,
                    fill=HEADER_DIM,
                    outline="",
                )

                fall = self.block_fall[key]
                delay = fall["delay"] if running else (col * 2 + row * 7) % cycle
                raw_phase = (self.header_transition_frame if running else self.header_frame_count) - delay
                phase = raw_phase % cycle
                visible = True

                if mode == "starting":
                    delay_in = fall["delay"] % 34
                    if self.header_transition_frame < delay_in:
                        y = -cell * 3
                    elif self.header_transition_frame < delay_in + 24:
                        t = (self.header_transition_frame - delay_in) / 24
                        eased = 1 - (1 - t) * (1 - t)
                        y = -cell * 3 + (target_y + cell * 3) * eased
                    else:
                        y = target_y
                    x = target_x
                elif mode == "running":
                    duration = fall["duration"]
                    hold_before = 44
                    fall_end = hold_before + duration
                    gone_hold = 38
                    rebuild_duration = 30
                    rebuild_start = fall_end + gone_hold
                    rebuild_end = rebuild_start + rebuild_duration
                    if raw_phase < 0 or phase < hold_before:
                        y = target_y
                        x = target_x
                    elif phase < fall_end:
                        t = (phase - hold_before) / duration
                        eased = t * t
                        y = target_y + (height + cell * 2 - target_y) * eased
                        x = target_x + fall["drift"] * cell * t
                    elif phase < rebuild_start:
                        visible = False
                        y = target_y
                        x = target_x
                    elif phase < rebuild_end:
                        t = (phase - rebuild_start) / rebuild_duration
                        eased = 1 - (1 - t) * (1 - t)
                        y = -cell * 3 + (target_y + cell * 3) * eased
                        x = target_x
                    else:
                        y = target_y
                        x = target_x
                elif mode == "pausing":
                    if key not in self.pause_block_states:
                        duration = fall["duration"]
                        hold_before = 44
                        fall_end = hold_before + duration
                        gone_hold = 38
                        rebuild_duration = 30
                        rebuild_start = fall_end + gone_hold
                        rebuild_end = rebuild_start + rebuild_duration
                        captured_raw = self.pause_capture_frame - fall["delay"]
                        captured_phase = captured_raw % 150

                        if captured_raw < 0 or captured_phase < hold_before:
                            start_x_pos = target_x
                            start_y_pos = target_y
                        elif captured_phase < fall_end:
                            t = (captured_phase - hold_before) / duration
                            eased = t * t
                            start_y_pos = target_y + (height + cell * 2 - target_y) * eased
                            start_x_pos = target_x + fall["drift"] * cell * t
                        elif captured_phase < rebuild_start:
                            start_x_pos = target_x
                            start_y_pos = -cell * 3
                        elif captured_phase < rebuild_end:
                            t = (captured_phase - rebuild_start) / rebuild_duration
                            eased = 1 - (1 - t) * (1 - t)
                            start_y_pos = -cell * 3 + (target_y + cell * 3) * eased
                            start_x_pos = target_x
                        else:
                            start_x_pos = target_x
                            start_y_pos = target_y

                        self.pause_block_states[key] = (start_x_pos, start_y_pos)

                    start_x_pos, start_y_pos = self.pause_block_states[key]
                    duration = 44
                    t = min(1, self.header_transition_frame / duration)
                    eased = 1 - (1 - t) * (1 - t)
                    x = start_x_pos + (target_x - start_x_pos) * eased
                    y = start_y_pos + (target_y - start_y_pos) * eased
                else:
                    boot_fill_end = 70
                    hold_end = 132
                    reset_end = 170
                    column_phase = self.header_frame_count - col
                    if column_phase < 0 or column_phase >= reset_end:
                        visible = False
                        y = target_y
                        x = target_x
                    elif column_phase < boot_fill_end:
                        t = min(1, column_phase / 18)
                        eased = 1 - (1 - t) * (1 - t)
                        y = -cell * 3 + (target_y + cell * 3) * eased
                        x = target_x
                    elif column_phase < hold_end:
                        y = target_y
                        x = target_x
                    else:
                        t = min(1, (column_phase - hold_end) / (reset_end - hold_end))
                        eased = t * t
                        y = target_y + (height + cell * 2 - target_y) * eased
                        x = target_x
                        if t >= 1:
                            visible = False

                fill = HEADER_GRID if mode in ("starting", "running", "pausing", "idle") else "#bdbdbd"
                if mode == "running" and raw_phase >= 0 and hold_before <= phase < rebuild_end:
                    self.header_canvas.create_rectangle(
                        target_x,
                        target_y,
                        target_x + block,
                        target_y + block,
                        fill=HEADER_BG,
                        outline="",
                    )
                if visible:
                    self.header_canvas.create_rectangle(
                        x,
                        y,
                        x + block,
                        y + block,
                        fill=fill,
                        outline="",
                    )

    def animate_header(self):
        idle_cycle = max(len(line) for line in FOCUS_TIME_MASK) + 188
        frame_cycle = 150 if self.header_mode == "running" else idle_cycle
        self.header_frame_count = (self.header_frame_count + 1) % frame_cycle
        self.header_transition_frame += 1
        if self.header_mode == "starting" and self.header_transition_frame >= 72:
            self.set_header_mode("running")
            self.header_frame_count = 0
        elif self.header_mode == "running" and not self.has_running_activity():
            self.set_header_mode("pausing")
        elif self.header_mode == "pausing" and self.header_transition_frame >= 48:
            self.set_header_mode("idle")
            self.header_frame_count = 0
        elif self.header_mode == "idle" and self.has_running_activity():
            self.set_header_mode("starting")
        self.draw_header_banner()
        self.root.after(45 if self.header_mode == "running" else 55, self.animate_header)

    def tick(self):
        self.render()
        self.root.after(1000, self.tick)

    def autosave(self):
        self.save_data()
        self.root.after(SAVE_INTERVAL_MS, self.autosave)

    def on_close(self):
        active = next((item for item in self.activities if item["id"] == self.active_id), None)
        if active:
            self.pause_activity(active)
        self.save_data()
        self.root.destroy()


if __name__ == "__main__":
    root = ctk.CTk()
    FocusTimerApp(root)
    root.mainloop()


