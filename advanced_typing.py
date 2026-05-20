import json
import math
import os
import random
import socket
import sqlite3
import threading
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import customtkinter as ctk
import pandas as pd
import pygame
import ttkbootstrap as tb
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from sklearn.linear_model import LinearRegression
from tkinter import END, NORMAL, messagebox, ttk

try:
    from PyQt5 import QtWidgets
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False

from config import MYSQL_CONFIG

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "typing_tester.db"

SAMPLE_PARAGRAPHS = {
    "easy": [
        "A quick brown fox jumps over the lazy dog.",
        "Typing every day improves your speed and confidence.",
        "Small goals lead to stronger practice habits."
    ],
    "medium": [
        "Real-time typing trackers update the score every second for a better training experience.",
        "Consistency is the secret to improving speed and reducing mistakes over time.",
        "Challenge yourself with new words, punctuation, and rhythm while staying calm."
    ],
    "hard": [
        "Advanced typists focus on rhythm, accuracy, and speed to sustain longer writing sessions with fewer errors.",
        "Complex sentences, code snippets, and dense text help the brain learn keyboard patterns faster.",
        "A strong training plan uses live metrics, visual feedback, and performance analytics to stay motivated."
    ],
    "quote": [
        "Success is not final, failure is not fatal: it is the courage to continue that counts.",
        "Quality is not an act, it is a habit.",
        "The only way to do great work is to love what you do."
    ],
    "python": [
        "def greet(name):\n    return f\"Hello, {name}!\"\n\nprint(greet('World'))",
        "for i in range(5):\n    print(i * i)\n\nprint('Completed loop.')",
        "class Car:\n    def __init__(self, model):\n        self.model = model\n    def drive(self):\n        print(f\"Driving {self.model}\")"
    ],
    "java": [
        "public class HelloWorld {\n    public static void main(String[] args) {\n        System.out.println(\"Hello, World!\");\n    }\n}",
        "for (int i = 0; i < 5; i++) {\n    System.out.println(i * i);\n}\n",
        "class Vehicle {\n    String model;\n    Vehicle(String model) {\n        this.model = model;\n    }\n    void drive() {\n        System.out.println(\"Driving \" + model);\n    }\n}"
    ],
    "sql": [
        "SELECT name, age FROM users WHERE active = 1 ORDER BY age DESC;",
        "INSERT INTO scores (name, wpm, accuracy) VALUES ('Alex', 95.0, 98.5);",
        "UPDATE sessions SET completed = TRUE WHERE score > 80 AND date > '2026-01-01';"
    ]
}

GAME_MODES = ["Practice", "Timed 30s", "Timed 60s", "Zen", "Sudden Death", "Quote", "Code"]
CODE_LANGUAGES = ["Python", "Java", "SQL"]
PRACTICE_WORDS = [
    "accuracy", "rhythm", "practice", "keyboard", "confidence", "progress", "speed", "streak", "achievement", "analytics"
]

HOST = "127.0.0.1"
PORT = 5002
BUFFER_SIZE = 4096


class DatabaseManager:
    def __init__(self):
        self.sqlite_path = DB_PATH
        self.conn = sqlite3.connect(self.sqlite_path, check_same_thread=False)
        self._initialize_sqlite()

    def _initialize_sqlite(self):
        cursor = self.conn.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS scores (id INTEGER PRIMARY KEY, name TEXT, wpm REAL, accuracy REAL, mode TEXT, date TEXT)"
        )
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS daily_stats (date TEXT PRIMARY KEY, sessions INTEGER, avg_accuracy REAL, best_wpm REAL)"
        )
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS profiles (name TEXT PRIMARY KEY, xp INTEGER, level INTEGER, streak INTEGER, last_played TEXT)"
        )
        self.conn.commit()

    def save_score(self, name, wpm, accuracy, mode):
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO scores (name, wpm, accuracy, mode, date) VALUES (?, ?, ?, ?, ?)",
            (name, wpm, accuracy, mode, date_str),
        )
        self._update_daily_stats(wpm, accuracy)
        self.conn.commit()

    def _update_daily_stats(self, wpm, accuracy):
        date_key = datetime.now().strftime("%Y-%m-%d")
        cursor = self.conn.cursor()
        cursor.execute("SELECT sessions, avg_accuracy, best_wpm FROM daily_stats WHERE date = ?", (date_key,))
        row = cursor.fetchone()
        if row:
            sessions, avg_accuracy, best_wpm = row
            sessions += 1
            avg_accuracy = ((avg_accuracy * (sessions - 1)) + accuracy) / sessions
            best_wpm = max(best_wpm, wpm)
            cursor.execute(
                "UPDATE daily_stats SET sessions = ?, avg_accuracy = ?, best_wpm = ? WHERE date = ?",
                (sessions, avg_accuracy, best_wpm, date_key),
            )
        else:
            cursor.execute(
                "INSERT INTO daily_stats (date, sessions, avg_accuracy, best_wpm) VALUES (?, ?, ?, ?)",
                (date_key, 1, accuracy, wpm),
            )
        self.conn.commit()

    def get_leaderboard(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT name, wpm, accuracy, mode, date FROM scores ORDER BY wpm DESC, accuracy DESC LIMIT 15")
        return cursor.fetchall()

    def get_recent_stats(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT date, avg_accuracy, best_wpm FROM daily_stats ORDER BY date DESC LIMIT 10")
        return cursor.fetchall()[::-1]

    def get_profile(self, name):
        cursor = self.conn.cursor()
        cursor.execute("SELECT xp, level, streak, last_played FROM profiles WHERE name = ?", (name,))
        row = cursor.fetchone()
        if row:
            xp, level, streak, last_played = row
            return {
                "name": name,
                "xp": xp,
                "level": level,
                "streak": streak,
                "last_played": last_played,
            }
        cursor.execute(
            "INSERT INTO profiles (name, xp, level, streak, last_played) VALUES (?, ?, ?, ?, ?)",
            (name, 0, 1, 0, ""),
        )
        self.conn.commit()
        return {"name": name, "xp": 0, "level": 1, "streak": 0, "last_played": ""}

    def update_profile(self, name, xp_gain):
        profile = self.get_profile(name)
        new_xp = profile["xp"] + xp_gain
        new_level = 1 + new_xp // 500
        now = datetime.now()
        last_played_date = None
        streak = profile["streak"]
        if profile["last_played"]:
            last_played_date = datetime.strptime(profile["last_played"], "%Y-%m-%d")
        if last_played_date and now.date() - last_played_date.date() == timedelta(days=1):
            streak += 1
        elif last_played_date and now.date() == last_played_date.date():
            streak = streak
        else:
            streak = 1
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE profiles SET xp = ?, level = ?, streak = ?, last_played = ? WHERE name = ?",
            (new_xp, new_level, streak, now.strftime("%Y-%m-%d"), name),
        )
        self.conn.commit()
        return {"name": name, "xp": new_xp, "level": new_level, "streak": streak, "last_played": now.strftime("%Y-%m-%d")}

    def get_scores_df(self, name):
        cursor = self.conn.cursor()
        cursor.execute("SELECT date, wpm, accuracy FROM scores WHERE name = ? ORDER BY date ASC", (name,))
        rows = cursor.fetchall()
        if not rows:
            return pd.DataFrame(columns=["date", "wpm", "accuracy"])
        return pd.DataFrame(rows, columns=["date", "wpm", "accuracy"])


class SoundManager:
    def __init__(self):
        pygame.mixer.init(frequency=22050, size=-16, channels=1)

    def _tone(self, freq, duration=0.08, volume=0.08):
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = bytearray()
        for i in range(n_samples):
            value = int(127 + 127 * math.sin(2.0 * math.pi * freq * i / sample_rate))
            buf.append(value)
        sound = pygame.mixer.Sound(buffer=bytes(buf))
        sound.set_volume(volume)
        return sound

    def keypress(self):
        self._tone(440).play()

    def error(self):
        self._tone(210).play()

    def victory(self):
        self._tone(660, duration=0.16, volume=0.12).play()


class RaceServer(threading.Thread):
    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.clients = []
        self.running = False

    def run(self):
        try:
            self.server_socket.bind((HOST, PORT))
            self.server_socket.listen(2)
            self.running = True
            while self.running:
                client_sock, addr = self.server_socket.accept()
                self.clients.append(client_sock)
                threading.Thread(target=self.handle_client, args=(client_sock,), daemon=True).start()
        except OSError:
            pass

    def handle_client(self, client_sock):
        if len(self.clients) > 2:
            client_sock.close()
            return
        with client_sock:
            try:
                while True:
                    payload = client_sock.recv(BUFFER_SIZE)
                    if not payload:
                        break
                    data = json.loads(payload.decode())
                    if data.get("type") == "request_paragraph":
                        client_sock.send(json.dumps({"type": "paragraph", "paragraph": self.app.current_paragraph, "mode": self.app.current_mode}).encode())
                    elif data.get("type") == "race_update":
                        self.app.handle_remote_race_update(data)
            except ConnectionResetError:
                pass

    def stop(self):
        self.running = False
        try:
            self.server_socket.close()
        except Exception:
            pass


class RaceClient:
    def __init__(self, app):
        self.app = app
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    def connect(self):
        try:
            self.sock.connect((HOST, PORT))
            return True
        except socket.error:
            return False

    def request_paragraph(self):
        self.sock.send(json.dumps({"type": "request_paragraph"}).encode())
        data = self.sock.recv(BUFFER_SIZE)
        payload = json.loads(data.decode())
        return payload.get("paragraph")

    def send_update(self, progress, wpm, accuracy):
        self.sock.send(json.dumps({"type": "race_update", "progress": progress, "wpm": wpm, "accuracy": accuracy}).encode())

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class AdvancedTypingApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Advanced Typing Speed Tester")
        self.geometry("1240x900")
        self.minsize(1024, 780)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.style = tb.Style(theme="darkly")

        self.db = DatabaseManager()
        self.sound = SoundManager()
        self.server = None
        self.client = None
        self.start_time = None
        self.current_paragraph = ""
        self.current_mode = "Medium"
        self.game_mode = "Practice"
        self.language = "Python"
        self.live_running = False
        self.time_limit = None
        self.sudden_death_limit = 3
        self.error_counts = Counter()
        self.profile = {"name": "Anonymous", "xp": 0, "level": 1, "streak": 0}

        self._build_ui()
        self._load_initial_state()

    def _build_ui(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        top_frame = ctk.CTkFrame(self, corner_radius=18)
        top_frame.grid(row=0, column=0, sticky="nsew", padx=18, pady=(18, 8))
        top_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

        self.mode_menu = ctk.CTkOptionMenu(
            top_frame,
            values=["Easy", "Medium", "Hard"],
            command=self.on_mode_changed,
            width=160,
        )
        self.mode_menu.set("Medium")
        self.mode_menu.grid(row=0, column=0, padx=8, pady=12, sticky="w")

        self.game_mode_menu = ctk.CTkOptionMenu(
            top_frame,
            values=GAME_MODES,
            command=self.on_game_mode_changed,
            width=160,
        )
        self.game_mode_menu.set("Practice")
        self.game_mode_menu.grid(row=0, column=1, padx=8, pady=12)

        self.language_menu = ctk.CTkOptionMenu(
            top_frame,
            values=CODE_LANGUAGES,
            command=self.on_language_changed,
            width=140,
        )
        self.language_menu.set("Python")
        self.language_menu.grid(row=0, column=2, padx=8, pady=12)

        self.theme_menu = ctk.CTkOptionMenu(
            top_frame,
            values=["Dark", "Neon", "Light"],
            command=self.on_theme_changed,
            width=140,
        )
        self.theme_menu.set("Neon")
        self.theme_menu.grid(row=0, column=3, padx=8, pady=12)

        self.new_btn = ctk.CTkButton(top_frame, text="New Passage", command=self.load_paragraph, hover_color="#2563eb")
        self.new_btn.grid(row=0, column=4, padx=8, pady=12)
        self.ai_btn = ctk.CTkButton(top_frame, text="AI Generate", command=self.generate_ai_paragraph, hover_color="#16a34a")
        self.ai_btn.grid(row=0, column=5, padx=8, pady=12)

        body_frame = ctk.CTkFrame(self, corner_radius=18)
        body_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
        body_frame.grid_columnconfigure((0, 1), weight=1)
        body_frame.grid_rowconfigure((0, 1), weight=1)

        left_panel = ctk.CTkFrame(body_frame, corner_radius=18)
        left_panel.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 12), pady=0)
        left_panel.grid_rowconfigure((0, 1, 2), weight=1)

        paragraph_frame = ctk.CTkFrame(left_panel, corner_radius=18)
        paragraph_frame.grid(row=0, column=0, sticky="nsew", padx=12, pady=12)
        paragraph_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(paragraph_frame, text="Typing Passage", font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))
        self.paragraph_box = ctk.CTkTextbox(paragraph_frame, width=560, height=180, corner_radius=14)
        self.paragraph_box.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self.paragraph_box.configure(state="disabled")

        typing_frame = ctk.CTkFrame(left_panel, corner_radius=18)
        typing_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=12)
        typing_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(typing_frame, text="Type Here", font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))
        self.typing_box = ctk.CTkTextbox(typing_frame, width=560, height=260, corner_radius=14)
        self.typing_box.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self.typing_box.bind("<<Modified>>", self.on_typing_changed)
        self.typing_box.tag_config("correct", foreground="#4ade80")
        self.typing_box.tag_config("incorrect", foreground="#f87171")
        self.typing_box.tag_config("cursor", background="#2563eb")

        score_frame = ctk.CTkFrame(left_panel, corner_radius=18)
        score_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=12)
        score_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.wpm_label = ctk.CTkLabel(score_frame, text="WPM\n0", font=ctk.CTkFont(size=18, weight="bold"), justify="center")
        self.wpm_label.grid(row=0, column=0, padx=12, pady=12)
        self.accuracy_label = ctk.CTkLabel(score_frame, text="Accuracy\n100%", font=ctk.CTkFont(size=18, weight="bold"), justify="center")
        self.accuracy_label.grid(row=0, column=1, padx=12, pady=12)
        self.time_label = ctk.CTkLabel(score_frame, text="Time\n0.0s", font=ctk.CTkFont(size=18, weight="bold"), justify="center")
        self.time_label.grid(row=0, column=2, padx=12, pady=12)
        self.progress_label = ctk.CTkLabel(score_frame, text="Progress\n0%", font=ctk.CTkFont(size=18, weight="bold"), justify="center")
        self.progress_label.grid(row=0, column=3, padx=12, pady=12)

        right_panel = ctk.CTkFrame(body_frame, corner_radius=18)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(12, 0), pady=12)
        right_panel.grid_rowconfigure((0, 1, 2), weight=1)

        analytics_frame = ctk.CTkFrame(right_panel, corner_radius=18)
        analytics_frame.grid(row=0, column=0, sticky="nsew", padx=12, pady=(0, 12))
        analytics_frame.grid_rowconfigure(6, weight=1)

        ctk.CTkLabel(analytics_frame, text="Performance Analytics", font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))
        self.best_wpm_label = ctk.CTkLabel(analytics_frame, text="Best WPM: 0", anchor="w")
        self.best_wpm_label.grid(row=1, column=0, sticky="w", padx=12, pady=4)
        self.average_label = ctk.CTkLabel(analytics_frame, text="Average Accuracy: 100%", anchor="w")
        self.average_label.grid(row=2, column=0, sticky="w", padx=12, pady=4)
        self.sessions_label = ctk.CTkLabel(analytics_frame, text="Today's Sessions: 0", anchor="w")
        self.sessions_label.grid(row=3, column=0, sticky="w", padx=12, pady=4)
        self.xp_label = ctk.CTkLabel(analytics_frame, text="XP: 0", anchor="w")
        self.xp_label.grid(row=4, column=0, sticky="w", padx=12, pady=4)
        self.level_label = ctk.CTkLabel(analytics_frame, text="Level: 1", anchor="w")
        self.level_label.grid(row=5, column=0, sticky="w", padx=12, pady=4)
        self.streak_label = ctk.CTkLabel(analytics_frame, text="Streak: 0 days", anchor="w")
        self.streak_label.grid(row=6, column=0, sticky="w", padx=12, pady=4)
        self.prediction_label = ctk.CTkLabel(analytics_frame, text="Prediction: Keep typing to see improvement forecasts.", wraplength=320, justify="left")
        self.prediction_label.grid(row=7, column=0, sticky="w", padx=12, pady=(8, 4))
        self.suggestion_label = ctk.CTkLabel(analytics_frame, text="Practice suggestion: No data yet.", wraplength=320, justify="left")
        self.suggestion_label.grid(row=8, column=0, sticky="w", padx=12, pady=(4, 12))

        chart_frame = ctk.CTkFrame(right_panel, corner_radius=18)
        chart_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.fig = Figure(figsize=(6, 4), dpi=100)
        self.ax_speed = self.fig.add_subplot(311)
        self.ax_accuracy = self.fig.add_subplot(312)
        self.ax_heatmap = self.fig.add_subplot(313)
        self.ax_speed.set_title("Speed over Sessions")
        self.ax_accuracy.set_title("Accuracy Trend")
        self.ax_heatmap.set_title("Mistyped Key Heatmap")
        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=12)

        leaderboard_frame = ctk.CTkFrame(right_panel, corner_radius=18)
        leaderboard_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        leaderboard_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(leaderboard_frame, text="Leaderboard", font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))
        self.leaderboard_table = ttk.Treeview(leaderboard_frame, columns=("name", "wpm", "accuracy", "mode", "date"), show="headings", height=8)
        for col in ("name", "wpm", "accuracy", "mode", "date"):
            self.leaderboard_table.heading(col, text=col.title())
            self.leaderboard_table.column(col, anchor="center")
        self.leaderboard_table.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

        control_frame = ctk.CTkFrame(self, corner_radius=18)
        control_frame.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 18))
        control_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.name_entry = ctk.CTkEntry(control_frame, placeholder_text="Your name for leaderboard")
        self.name_entry.grid(row=0, column=0, padx=12, pady=12, sticky="ew")
        self.submit_btn = ctk.CTkButton(control_frame, text="Submit Score", command=self.submit_score)
        self.submit_btn.grid(row=0, column=1, padx=12, pady=12)
        self.host_btn = ctk.CTkButton(control_frame, text="Host Race", command=self.host_race)
        self.host_btn.grid(row=0, column=2, padx=12, pady=12)
        self.join_btn = ctk.CTkButton(control_frame, text="Join Race", command=self.join_race)
        self.join_btn.grid(row=0, column=3, padx=12, pady=12)
        self.clear_btn = ctk.CTkButton(control_frame, text="Reset Session", command=self.reset_session)
        self.clear_btn.grid(row=0, column=4, padx=12, pady=12)

        self.race_status = ctk.CTkLabel(control_frame, text="Multiplayer race is offline.", anchor="center")
        self.race_status.grid(row=1, column=0, columnspan=5, sticky="ew", padx=12)

    def _load_initial_state(self):
        self.load_paragraph()
        self.refresh_leaderboard()
        self.update_profile_labels()
        self.update_charts()

    def on_mode_changed(self, value):
        self.current_mode = value
        self.load_paragraph()

    def on_game_mode_changed(self, value):
        self.game_mode = value
        self.load_paragraph()

    def on_language_changed(self, value):
        self.language = value
        if self.game_mode == "Code":
            self.load_paragraph()

    def on_theme_changed(self, value):
        if value == "Neon":
            self.configure(fg_color="#081b2b")
            self.paragraph_box.configure(fg_color="#0f172a", text_color="#f8fafc")
            self.typing_box.configure(fg_color="#0f172a", text_color="#f8fafc")
        elif value == "Light":
            self.configure(fg_color="#f8fafc")
            self.paragraph_box.configure(fg_color="#ffffff", text_color="#111827")
            self.typing_box.configure(fg_color="#ffffff", text_color="#111827")
        else:
            self.configure(fg_color="#0f111f")
            self.paragraph_box.configure(fg_color="#111827", text_color="#f8fafc")
            self.typing_box.configure(fg_color="#111827", text_color="#f8fafc")

    def load_paragraph(self):
        self.current_paragraph = self._choose_paragraph()
        self.paragraph_box.configure(state=NORMAL)
        self.paragraph_box.delete(1.0, END)
        self.paragraph_box.insert(END, self.current_paragraph)
        self.paragraph_box.configure(state="disabled")
        self.reset_typing_area()
        self.time_limit = self._get_time_limit()

    def generate_ai_paragraph(self):
        self.current_paragraph = self._ai_generate_paragraph()
        self.paragraph_box.configure(state=NORMAL)
        self.paragraph_box.delete(1.0, END)
        self.paragraph_box.insert(END, self.current_paragraph)
        self.paragraph_box.configure(state="disabled")
        self.reset_typing_area()
        self.time_limit = self._get_time_limit()

    def _choose_paragraph(self):
        if self.game_mode == "Quote":
            return random.choice(SAMPLE_PARAGRAPHS["quote"])
        if self.game_mode == "Code":
            language = self.language.lower()
            return random.choice(SAMPLE_PARAGRAPHS.get(language, SAMPLE_PARAGRAPHS["python"]))
        return random.choice(SAMPLE_PARAGRAPHS.get(self.current_mode.lower(), SAMPLE_PARAGRAPHS["medium"]))

    def _ai_generate_paragraph(self):
        if os.getenv("OPENAI_API_KEY"):
            return self._placeholder_ai_response()
        return self._local_ai_text()

    def _local_ai_text(self):
        prompt = random.choice([
            "Generate an engaging typing paragraph about coding workflows.",
            "Write a motivational quote about practice and improvement.",
            "Create a concise paragraph with punctuation, long words, and rhythm for advanced practice."
        ])
        if self.game_mode == "Code":
            return random.choice(SAMPLE_PARAGRAPHS[self.language.lower()])
        if self.game_mode == "Quote":
            return random.choice(SAMPLE_PARAGRAPHS["quote"])
        return random.choice(SAMPLE_PARAGRAPHS.get(self.current_mode.lower(), SAMPLE_PARAGRAPHS["medium"]))

    def _placeholder_ai_response(self):
        return self._local_ai_text()

    def _get_time_limit(self):
        if self.game_mode == "Timed 30s":
            return 30
        if self.game_mode == "Timed 60s":
            return 60
        return None

    def reset_typing_area(self):
        self.typing_box.configure(state=NORMAL)
        self.typing_box.delete(1.0, END)
        self.typing_box.tag_remove("correct", "1.0", END)
        self.typing_box.tag_remove("incorrect", "1.0", END)
        self.typing_box.tag_remove("cursor", "1.0", END)
        self.start_time = None
        self.live_running = False
        self.error_counts = Counter()
        self.wpm_label.configure(text="WPM\n0")
        self.accuracy_label.configure(text="Accuracy\n100%")
        self.time_label.configure(text="Time\n0.0s")
        self.progress_label.configure(text="Progress\n0%")
        self.race_status.configure(text="Multiplayer race is offline.")
        if self.game_mode == "Code":
            self.game_mode_menu.set("Code")

    def on_typing_changed(self, event=None):
        if not self.live_running:
            self.start_time = time.time()
            self.live_running = True
            self.increment_live_metrics()
        self.typing_box.edit_modified(False)
        self._update_highlighting()

    def _update_highlighting(self):
        typed = self.typing_box.get("1.0", END).rstrip("\n")
        target = self.current_paragraph
        self.typing_box.tag_remove("correct", "1.0", END)
        self.typing_box.tag_remove("incorrect", "1.0", END)
        self.typing_box.tag_remove("cursor", "1.0", END)
        length = min(len(typed), len(target))
        current_errors = []
        for index in range(length):
            start = f"1.0+{index}c"
            end = f"1.0+{index + 1}c"
            if typed[index] == target[index]:
                self.typing_box.tag_add("correct", start, end)
            else:
                self.typing_box.tag_add("incorrect", start, end)
                current_errors.append(typed[index])
        if typed:
            cursor_pos = len(typed)
            self.typing_box.tag_add("cursor", f"1.0+{cursor_pos}c", f"1.0+{cursor_pos + 1}c")
        else:
            self.typing_box.tag_add("cursor", "1.0", "1.0+1c")
        self.error_counts = Counter(current_errors)
        self._check_completion(typed)

    def increment_live_metrics(self):
        if not self.live_running:
            return
        typed = self.typing_box.get("1.0", END).rstrip("\n")
        elapsed = max(0.1, time.time() - self.start_time)
        correct = sum(1 for i, c in enumerate(typed) if i < len(self.current_paragraph) and c == self.current_paragraph[i])
        wpm = (correct / 5) / (elapsed / 60)
        accuracy = (correct / len(typed) * 100) if typed else 100.0
        progress = min(100.0, len(typed) / max(len(self.current_paragraph), 1) * 100)
        self.wpm_label.configure(text=f"WPM\n{int(wpm)}")
        self.accuracy_label.configure(text=f"Accuracy\n{accuracy:.1f}%")
        self.time_label.configure(text=f"Time\n{elapsed:.1f}s")
        self.progress_label.configure(text=f"Progress\n{progress:.0f}%")

        if self.game_mode == "Timed 30s" or self.game_mode == "Timed 60s":
            remaining = self.time_limit - elapsed
            if remaining <= 0:
                self.typing_box.configure(state="disabled")
                self.live_running = False
                self._finalize_session(typed, correct, elapsed, accuracy, progress)
                return
            self.race_status.configure(text=f"Timed mode: {int(remaining)}s left")
        if self.game_mode == "Sudden Death" and len(self.error_counts) >= self.sudden_death_limit:
            self.typing_box.configure(state="disabled")
            self.live_running = False
            self.sound.error()
            self._finalize_session(typed, correct, elapsed, accuracy, progress, sudden_death=True)
            return
        if typed == self.current_paragraph:
            self.live_running = False
            self.typing_box.configure(state="disabled")
            self._finalize_session(typed, correct, elapsed, accuracy, progress)
            return
        self.after(1000, self.increment_live_metrics)

    def _finalize_session(self, typed, correct, elapsed, accuracy, progress, sudden_death=False):
        wpm = (correct / 5) / (elapsed / 60) if elapsed > 0 else 0
        if sudden_death:
            self.race_status.configure(text="Sudden death ended. Try again with fewer mistakes.")
        else:
            self.race_status.configure(text="Session complete. Submit your score or continue with a new passage.")
            self.sound.victory()
        xp = self._calculate_xp(wpm, accuracy, progress)
        profile_name = self.name_entry.get().strip() or "Anonymous"
        self.profile = self.db.update_profile(profile_name, xp)
        self._record_score(profile_name, wpm, accuracy)
        self.update_profile_labels()
        self.refresh_leaderboard()
        self.update_charts()
        self.refresh_predictions(profile_name)
        self.refresh_suggestions()
        self.refresh_achievements(wpm, accuracy, progress)

    def _calculate_xp(self, wpm, accuracy, progress):
        base_xp = int(wpm * 0.35 + accuracy * 0.25 + progress * 0.4)
        bonus = 0
        if self.game_mode == "Code":
            bonus += 30
        if self.game_mode in ["Timed 30s", "Timed 60s"]:
            bonus += 20
        if self.game_mode == "Sudden Death":
            bonus += 40
        if self.current_mode == "Hard":
            bonus += 15
        return max(15, base_xp + bonus)

    def _record_score(self, name, wpm, accuracy):
        mode_label = f"{self.game_mode} / {self.current_mode}"
        self.db.save_score(name, wpm, accuracy, mode_label)

    def submit_score(self):
        name = self.name_entry.get().strip() or "Anonymous"
        self.profile = self.db.get_profile(name)
        self.update_profile_labels()
        self.refresh_leaderboard()
        messagebox.showinfo("Saved", "Score and profile are up to date.")

    def refresh_leaderboard(self):
        for item in self.leaderboard_table.get_children():
            self.leaderboard_table.delete(item)
        for row in self.db.get_leaderboard():
            self.leaderboard_table.insert("", END, values=row)

    def update_profile_labels(self):
        self.xp_label.configure(text=f"XP: {self.profile['xp']}")
        self.level_label.configure(text=f"Level: {self.profile['level']}")
        self.streak_label.configure(text=f"Streak: {self.profile['streak']} days")

    def refresh_predictions(self, name):
        df = self.db.get_scores_df(name)
        if len(df) < 4:
            self.prediction_label.configure(text="Prediction: More sessions needed to forecast improvement.")
            return
        df["session"] = range(1, len(df) + 1)
        model = LinearRegression()
        model.fit(df[["session"]], df[["wpm"]])
        predicted = model.predict([[len(df) + 1]])[0][0]
        self.prediction_label.configure(text=f"Prediction: Next session WPM is estimated at {predicted:.1f}.")

    def refresh_suggestions(self):
        if not self.error_counts:
            self.suggestion_label.configure(text="Practice suggestion: Keep typing to build a pattern.")
            return
        mistyped = [key for key, _ in self.error_counts.most_common(3)]
        words = [word for word in PRACTICE_WORDS if any(char in word for char in mistyped)]
        suggestion = ", ".join(words[:4]) or "Try words with your most mistyped keys."
        self.suggestion_label.configure(text=f"Practice suggestion: {suggestion}")

    def refresh_achievements(self, wpm, accuracy, progress):
        achieved = []
        if wpm >= 100:
            achieved.append("100 WPM Club")
        if self.profile["streak"] >= 7:
            achieved.append("7-Day Streak Badge")
        if self.game_mode == "Code" and progress >= 90:
            achieved.append("Code Master")
        if accuracy >= 95:
            achieved.append("Accuracy Ace")
        message = "Achievements: " + (", ".join(achieved) if achieved else "Keep going to unlock badges!")
        self.race_status.configure(text=message)

    def update_charts(self):
        stats = self.db.get_recent_stats()
        dates = [row[0] for row in stats]
        accuracies = [row[1] for row in stats]
        best_wpms = [row[2] for row in stats]
        self.ax_speed.clear()
        self.ax_accuracy.clear()
        self.ax_heatmap.clear()
        if dates:
            self.ax_speed.plot(dates, best_wpms, marker="o", color="#38bdf8")
            self.ax_accuracy.plot(dates, accuracies, marker="o", color="#facc15")
            self.ax_speed.set_ylabel("WPM")
            self.ax_accuracy.set_ylabel("Accuracy %")
            self.ax_accuracy.set_xlabel("Date")
            self.ax_speed.set_title("Speed over Sessions")
            self.ax_accuracy.set_title("Accuracy Trend")
        self._render_heatmap()
        self.fig.tight_layout()
        self.canvas.draw()

    def _render_heatmap(self):
        keyboard_layout = [
            list("QWERTYUIOP"),
            list("ASDFGHJKL"),
            list("ZXCVBNM")
        ]
        heatmap = []
        labels = []
        for row in keyboard_layout:
            heatmap.append([self.error_counts.get(key.lower(), 0) + self.error_counts.get(key.upper(), 0) for key in row])
            labels.append(row)
        self.ax_heatmap.imshow(heatmap, cmap="Reds", interpolation="nearest")
        self.ax_heatmap.set_xticks(range(10))
        self.ax_heatmap.set_yticks(range(3))
        self.ax_heatmap.set_xticklabels(keyboard_layout[0] + [""])
        self.ax_heatmap.set_yticklabels(["Top", "Middle", "Bottom"])
        for y, row in enumerate(labels):
            for x, label in enumerate(row):
                self.ax_heatmap.text(x, y, label, ha="center", va="center", color="white", fontsize=10)
        self.ax_heatmap.set_title("Mistyped Key Heatmap")

    def reset_session(self):
        self.load_paragraph()
        self.name_entry.delete(0, END)
        self.race_status.configure(text="Session reset.")

    def host_race(self):
        if self.server and self.server.running:
            messagebox.showwarning("Race server", "A race server is already running.")
            return
        self.server = RaceServer(self)
        self.server.start()
        self.race_status.configure(text=f"Race server active on {HOST}:{PORT}")
        self.current_paragraph = self._choose_paragraph()
        self.load_paragraph()

    def join_race(self):
        if not self.server or not self.server.running:
            messagebox.showwarning("Join race", "Start a local race server first.")
            return
        self.client = RaceClient(self)
        if self.client.connect():
            paragraph = self.client.request_paragraph()
            if paragraph:
                self.current_paragraph = paragraph
                self.load_paragraph()
                self.race_status.configure(text="Joined a race! Keep typing and sync will update.")
                self.after(1000, self._sync_race_progress)
            else:
                messagebox.showerror("Race join", "Failed to request race paragraph.")
        else:
            messagebox.showerror("Race join", "Unable to connect to the race server.")

    def _sync_race_progress(self):
        if not self.client:
            return
        typed = self.typing_box.get("1.0", END).rstrip("\n")
        progress = min(100, len(typed) / max(len(self.current_paragraph), 1) * 100)
        correct = sum(1 for i, c in enumerate(typed) if i < len(self.current_paragraph) and c == self.current_paragraph[i])
        elapsed = max(0.1, time.time() - self.start_time) if self.start_time else 0.1
        wpm = (correct / 5) / (elapsed / 60)
        accuracy = (correct / len(typed) * 100) if typed else 100.0
        try:
            self.client.send_update(progress, wpm, accuracy)
        except OSError:
            pass
        self.after(1000, self._sync_race_progress)

    def handle_remote_race_update(self, data):
        progress = data.get("progress", 0)
        wpm = data.get("wpm", 0)
        accuracy = data.get("accuracy", 0)
        self.race_status.configure(text=f"Opponent: {progress:.0f}% · {wpm:.0f} WPM · {accuracy:.1f}% acc")

    def open_pyqt_preview(self):
        if not PYQT_AVAILABLE:
            messagebox.showwarning("PyQt5 missing", "PyQt5 is not installed in this environment.")
            return
        app = QtWidgets.QApplication([])
        dialog = QtWidgets.QDialog()
        dialog.setWindowTitle("PyQt Paragraph Preview")
        dialog.resize(700, 320)
        layout = QtWidgets.QVBoxLayout(dialog)
        text = QtWidgets.QTextEdit(dialog)
        text.setPlainText(self.current_paragraph)
        text.setReadOnly(True)
        layout.addWidget(text)
        dialog.exec_()

    def on_close(self):
        if self.server:
            self.server.stop()
        if self.client:
            self.client.close()
        self.destroy()


if __name__ == "__main__":
    app = AdvancedTypingApp()
    app.mainloop()
