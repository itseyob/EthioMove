"""Standalone EthioMove AI entry point. Run: py my_ai_app.py"""
import os, queue, threading, tkinter as tk
from pathlib import Path
from tkinter import messagebox
import customtkinter as ctk
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"), override=False)
except ImportError:
    pass
from database import TransportDB
from mobility import EthioMoveAgent
from ui_preferences import PALETTES, load_preferences, save_preferences, translate

class EthioMoveAIApp:
    def __init__(self, root):
        self.root=root; self.db=TransportDB()
        self.user={"id":0,"role":"user","full_name":"Passenger"}
        self.agent=EthioMoveAgent(self.db,self.user)
        self.prefs=load_preferences(); self.theme=self.prefs["theme"]; self.language=self.prefs["language"]
        self.busy=False; self._closing=False; self._rebuild_job=None
        self._answer_queue=queue.Queue(); ctk.set_appearance_mode(self.theme)
        self.root.title("EthioMove AI"); self.root.geometry("780x650"); self.root.minsize(560,460)
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(50, self._poll_answer_queue)
        history=self.agent.history()
        if history:
            for item in history: self._append("YOU" if item["role"]=="user" else "ETHIOMOVE",item["content"])
        else:
            self._append("ETHIOMOVE", "ሰላም! ስለ መንገዶች፣ ጉዞዎች እና ታሪፎች ይጠይቁ።" if self.language=="am" else
                         "Hello! Ask about routes, journeys, stops or estimated fares.")

    def tr(self, value): return translate(value,self.language)

    def _build(self):
        p=PALETTES[self.theme]; self.root.configure(fg_color=p["bg"])
        header=ctk.CTkFrame(self.root,fg_color=p["nav"],corner_radius=0); self.header=header; header.pack(fill="x")
        ctk.CTkLabel(header,text="ETHIOMOVE AI",text_color="white",font=("Segoe UI",18,"bold")).pack(side="left",padx=20,pady=16)
        self.theme_button=ctk.CTkButton(header,text="☾" if self.theme=="light" else "☀",width=48,
                      command=self._toggle_theme); self.theme_button.pack(side="right",padx=8,pady=10)
        self.language_button=ctk.CTkButton(header,text="🌐 EN" if self.language=="en" else "🌐 አማ",width=78,
                      command=self._toggle_language); self.language_button.pack(side="right",padx=4,pady=10)
        self.chat=ctk.CTkTextbox(self.root,wrap="word",fg_color=p["white"],text_color=p["ink"])
        self.chat.pack(fill="both",expand=True,padx=16,pady=14); self.chat.configure(state="disabled")
        bar=ctk.CTkFrame(self.root,fg_color="transparent"); bar.pack(fill="x",padx=16,pady=(0,6))
        self.status=ctk.CTkLabel(bar,text=self._status(),text_color=p["muted"]); self.status.pack(side="left")
        self.clear_button=ctk.CTkButton(bar,text=self.tr("Clear chat"),width=100,fg_color=p["nav2"],
                      command=self._clear); self.clear_button.pack(side="right")
        row=ctk.CTkFrame(self.root,fg_color="transparent"); row.pack(fill="x",padx=16,pady=(4,16))
        self.entry=ctk.CTkEntry(row,placeholder_text="Ask about a journey or route...")
        self.entry.pack(side="left",fill="x",expand=True,padx=(0,8),ipady=7)
        self.entry.bind("<Return>",lambda _e:self._send())
        self.send=ctk.CTkButton(row,text=self.tr("Send"),command=self._send,width=90)
        self.send.pack(side="right")

    def _status(self):
        if os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY"): return "AI provider configured · local transport data first"
        return "Offline mode · configure GROQ_API_KEY in .env for AI responses"

    def _append(self, who, message):
        self.chat.configure(state="normal"); self.chat.insert("end",who+"\n"+message.strip()+"\n\n")
        self.chat.configure(state="disabled"); self.chat.see("end")

    def _send(self):
        q=self.entry.get().strip()
        if not q or self.busy:return
        self.entry.delete(0,"end"); self._append("YOU",q); self.busy=True
        self.send.configure(state="disabled",text="...")
        threading.Thread(target=self._answer,args=(q,),daemon=True).start()

    def _answer(self,q):
        try: answer=self.agent.answer(q,self.language)
        except Exception as exc: answer="Unable to answer: "+str(exc)
        if not self._closing:
            self._answer_queue.put(answer)

    def _poll_answer_queue(self):
        if self._closing:
            return
        try:
            answer=self._answer_queue.get_nowait()
        except queue.Empty:
            answer=None
        if answer is not None:
            self._finish(answer)
        try:
            self.root.after(50, self._poll_answer_queue)
        except tk.TclError:
            self._closing=True

    def _finish(self,answer):
        if self._closing or not self.root.winfo_exists():return
        self._append("ETHIOMOVE",answer); self.busy=False
        self.send.configure(state="normal",text=self.tr("Send")); self.status.configure(text=self._status())

    def _clear(self):
        if messagebox.askyesno(self.tr("Clear chat"),self.tr("Delete messages in this conversation?")):
            self.agent.clear_history(); self.chat.configure(state="normal")
            self.chat.delete("1.0","end"); self.chat.configure(state="disabled")

    def _apply_preferences(self):
        # Update existing widgets in place. Destroying CTkButtons can race with
        # CustomTkinter's delayed focus_set callbacks.
        self.prefs={"theme":self.theme,"language":self.language}
        save_preferences(self.prefs)
        ctk.set_appearance_mode(self.theme)
        p=PALETTES[self.theme]
        self.root.configure(fg_color=p["bg"])
        self.header.configure(fg_color=p["nav"])
        self.chat.configure(fg_color=p["white"],text_color=p["ink"])
        self.status.configure(text=self._status(),text_color=p["muted"])
        self.theme_button.configure(text="☾" if self.theme=="light" else "☀")
        self.language_button.configure(text="🌐 EN" if self.language=="en" else "🌐 አማ")
        self.clear_button.configure(text=self.tr("Clear chat"),fg_color=p["nav2"])
        self.send.configure(text=self.tr("Send"))

    def _toggle_theme(self):
        self.theme="dark" if self.theme=="light" else "light"
        self._apply_preferences()

    def _toggle_language(self):
        self.language="am" if self.language=="en" else "en"
        self._apply_preferences()

    def _on_close(self):
        self._closing=True
        try:
            if self._rebuild_job is not None:
                self.root.after_cancel(self._rebuild_job)
        except tk.TclError:
            pass
        self.root.destroy()

    def run(self): self.root.mainloop()

if __name__=="__main__":
    EthioMoveAIApp(ctk.CTk()).run()
