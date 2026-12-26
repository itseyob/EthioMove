"""Standalone EthioMove AI chatbot (assignment entry point).

Run with: py my_ai_app.py

Reads .env beside this file. Supports Groq and OpenAI-compatible endpoints.
"""
import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().with_name(".env"), override=False)
except ImportError:
    pass

from database import TransportDB
from mobility import Assistant

BG = "#F3F6FA"
NAV = "#14263D"
BLUE = "#3478F6"
INK = "#192D45"
MUTED = "#738397"


class EthioMoveAIApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EthioMove AI Assistant")
        self.root.geometry("760x620")
        self.root.minsize(560, 440)
        self.root.configure(bg=BG)
        self.db = TransportDB()
        self.assistant = Assistant(self.db)
        self.busy = False
        self._build_ui()
        self._append("EthioMove AI", "Hello! Ask me about one route, a journey between two stops, fares, or how EthioMove works. I will keep route answers focused.")

    def _build_ui(self):
        header = tk.Frame(self.root, bg=NAV, padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="ETHIOMOVE AI", bg=NAV, fg="white",
                 font=("Segoe UI", 17, "bold")).pack(anchor="w")
        tk.Label(header, text="Addis Ababa transport information assistant",
                 bg=NAV, fg="#C8D6E5", font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 0))

        self.chat = tk.Text(self.root, wrap="word", state="disabled",
                            bg="white", fg=INK, relief="flat",
                            padx=16, pady=14, font=("Segoe UI", 10))
        self.chat.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        self.chat.tag_configure("speaker", foreground=BLUE, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("body", foreground=INK, font=("Segoe UI", 10))

        status_row = tk.Frame(self.root, bg=BG)
        status_row.pack(fill="x", padx=18, pady=(0, 6))
        self.status = tk.StringVar(value=self._connection_status())
        tk.Label(status_row, textvariable=self.status, bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        tk.Button(status_row, text="Clear chat", command=self._clear,
                  relief="flat", bg="#E5ECF4", fg=INK, padx=10).pack(side="right")

        entry_row = tk.Frame(self.root, bg=BG)
        entry_row.pack(fill="x", padx=16, pady=(4, 16))
        self.entry = tk.Entry(entry_row, font=("Segoe UI", 11), relief="solid",
                              bd=1, highlightthickness=0)
        self.entry.pack(side="left", fill="x", expand=True, ipady=11, padx=(0, 8))
        self.entry.insert(0, "Ask about one route or journey...")
        self.entry.bind("<FocusIn>", self._placeholder)
        self.entry.bind("<Return>", lambda event: self._send())
        self.send_button = tk.Button(entry_row, text="Send", command=self._send,
                                     bg=BLUE, fg="white", activebackground=NAV,
                                     activeforeground="white", relief="flat",
                                     padx=22, pady=10, font=("Segoe UI", 10, "bold"))
        self.send_button.pack(side="right")
        self.entry.focus_set()

    def _placeholder(self, _event):
        if self.entry.get() == "Ask about one route or journey...":
            self.entry.delete(0, "end")

    def _connection_status(self):
        if os.environ.get("GROQ_API_KEY"):
            return "AI provider: Groq (API key detected)"
        if os.environ.get("OPENAI_API_KEY"):
            return "AI provider: OpenAI-compatible (API key detected)"
        return "Offline mode: add GROQ_API_KEY or OPENAI_API_KEY to .env"

    def _append(self, speaker, message):
        self.chat.configure(state="normal")
        self.chat.insert("end", speaker + "\n", "speaker")
        self.chat.insert("end", message.strip() + "\n\n", "body")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _clear(self):
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")

    def _send(self):
        question = self.entry.get().strip()
        if not question or question == "Ask about one route or journey..." or self.busy:
            return
        self.entry.delete(0, "end")
        self._append("You", question)
        self.busy = True
        self.send_button.configure(state="disabled", text="...")
        self.status.set("Thinking...")
        threading.Thread(target=self._get_answer, args=(question,), daemon=True).start()

    def _get_answer(self, question):
        answer = self.assistant.answer_api(question)
        mode = "AI response"
        if not answer:
            answer = self.assistant.answer_offline(question)
            mode = "Offline response"
        self.root.after(0, lambda: self._finish_answer(answer, mode))

    def _finish_answer(self, answer, mode):
        if not self.root.winfo_exists():
            return
        self._append("EthioMove AI", answer)
        self.busy = False
        self.send_button.configure(state="normal", text="Send")
        self.status.set(mode + " · " + self._connection_status())

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app_root = tk.Tk()
    EthioMoveAIApp(app_root).run()
