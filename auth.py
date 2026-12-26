"""Simple local account authentication for EthioMove."""
import hashlib, hmac, os, secrets, sqlite3
from pathlib import Path
DB = Path(__file__).with_name("ethiomove.db")

def _hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 240000)
    return salt.hex(), digest.hex()

def setup():
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE NOT NULL,
            full_name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','user')),
            salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

def count_users():
    setup()
    with sqlite3.connect(DB) as con: return con.execute("SELECT COUNT(*) FROM users").fetchone()[0]

def create_user(username, password, full_name, email, phone, role="user"):
    setup()
    username, full_name = username.strip(), full_name.strip()
    if len(username) < 3 or len(password) < 8 or not full_name or not email.strip() or not phone.strip():
        raise ValueError("Enter all details. Username must be 3+ characters and password 8+ characters.")
    if role not in ("admin","user"): raise ValueError("Invalid account role.")
    salt, digest = _hash(password)
    with sqlite3.connect(DB) as con:
        con.execute("INSERT INTO users(username,full_name,email,phone,role,salt,password_hash) VALUES(?,?,?,?,?,?,?)",
                    (username,full_name,email.strip(),phone.strip(),role,salt,digest))

def verify(username, password):
    setup()
    with sqlite3.connect(DB) as con:
        row = con.execute("SELECT id,username,full_name,email,phone,role,salt,password_hash,created_at FROM users WHERE username=?",
                          (username.strip(),)).fetchone()
    if not row: return None
    _, digest = _hash(password, bytes.fromhex(row[6]))
    if not hmac.compare_digest(digest,row[7]): return None
    return {"id":row[0],"username":row[1],"full_name":row[2],"email":row[3],
            "phone":row[4],"role":row[5],"created_at":row[8]}

def update_profile(user_id, full_name, email, phone):
    full_name, email, phone = full_name.strip(), email.strip(), phone.strip()
    if not full_name or not email or not phone:
        raise ValueError("Name, email and phone are required.")
    with sqlite3.connect(DB) as con:
        con.execute("UPDATE users SET full_name=?,email=?,phone=? WHERE id=?",
                    (full_name,email,phone,int(user_id)))
    return get_profile(user_id)

def get_profile(user_id):
    setup()
    with sqlite3.connect(DB) as con:
        row=con.execute("SELECT id,username,full_name,email,phone,role,created_at FROM users WHERE id=?",
                        (int(user_id),)).fetchone()
    if not row: return None
    return {"id":row[0],"username":row[1],"full_name":row[2],"email":row[3],
            "phone":row[4],"role":row[5],"created_at":row[6]}

def list_users():
    """Return safe account-directory fields for the administrator workspace."""
    setup()
    with sqlite3.connect(DB) as con:
        rows=con.execute("""SELECT id,username,full_name,email,phone,role,created_at
            FROM users ORDER BY created_at DESC,username COLLATE NOCASE""").fetchall()
    return [{"id":r[0],"username":r[1],"full_name":r[2],"email":r[3],
             "phone":r[4],"role":r[5],"created_at":r[6]} for r in rows]


def authenticate(root):
    """Show a modal sign-in dialog and return the authenticated user or None."""
    import tkinter as tk
    from tkinter import messagebox
    import customtkinter as ctk

    setup()
    result = {"user": None}
    win = ctk.CTkToplevel(root)
    win.title("EthioMove | Sign in")
    win.geometry("470x700")
    win.resizable(False, False)
    win.configure(fg_color="#F3F6FA")
    win.transient(root)
    win.grab_set()
    win.protocol("WM_DELETE_WINDOW", win.destroy)

    brand = ctk.CTkFrame(win, fg_color="#14263D", corner_radius=0, height=150)
    brand.pack(fill="x")
    brand.pack_propagate(False)
    ctk.CTkLabel(brand, text="E", width=52, height=52, corner_radius=15,
                 fg_color="#3478F6", text_color="white",
                 font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold")
                 ).pack(pady=(22, 8))
    ctk.CTkLabel(brand, text="ETHIOMOVE", text_color="white",
                 font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold")
                 ).pack()
    ctk.CTkLabel(win, text="Public transport, made easier",
                 text_color="#738397",
                 font=ctk.CTkFont(family="Segoe UI", size=11)
                 ).pack(pady=(12, 8))

    form = ctk.CTkFrame(win, fg_color="white", corner_radius=18)
    form.pack(fill="x", padx=34, pady=2)
    ctk.CTkLabel(form, text="Welcome back", text_color="#192D45",
                 font=ctk.CTkFont(family="Segoe UI", size=21, weight="bold")
                 ).pack(anchor="w", padx=24, pady=(16, 3))
    ctk.CTkLabel(form, text="Sign in to your EthioMove workspace",
                 text_color="#738397",
                 font=ctk.CTkFont(family="Segoe UI", size=10)
                 ).pack(anchor="w", padx=24, pady=(0, 18))

    ctk.CTkLabel(form, text="USERNAME", text_color="#526579",
                 font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold")
                 ).pack(anchor="w", padx=24)
    username = ctk.CTkEntry(form, height=42, placeholder_text="Enter your username",
                            corner_radius=9, border_color="#DCE5EF")
    username.pack(fill="x", padx=24, pady=(5, 14))
    ctk.CTkLabel(form, text="PASSWORD", text_color="#526579",
                 font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold")
                 ).pack(anchor="w", padx=24)
    password = ctk.CTkEntry(form, height=42, show="•",
                            placeholder_text="Enter your password",
                            corner_radius=9, border_color="#DCE5EF")
    password.pack(fill="x", padx=24, pady=(5, 4))
    show_password = tk.BooleanVar(value=False)
    def toggle_password():
        password.configure(show="" if show_password.get() else "•")
    ctk.CTkCheckBox(form, text="Show password", variable=show_password,
                    command=toggle_password, font=ctk.CTkFont(size=10),
                    text_color="#526579").pack(anchor="w", padx=24, pady=(0, 7))
    msg = ctk.CTkLabel(form, text="", text_color="#C04444",
                       font=ctk.CTkFont(family="Segoe UI", size=10))
    msg.pack(anchor="w", padx=24, pady=(0, 2))

    def submit(event=None):
        try:
            user = verify(username.get(), password.get())
        except Exception as exc:
            msg.configure(text="Sign-in could not be completed: " + str(exc))
            return
        if not user:
            msg.configure(text="Incorrect username or password.")
            password.delete(0, "end")
            password.focus_set()
            return
        result["user"] = user
        win.grab_release()
        win.destroy()

    ctk.CTkButton(form, text="Sign in", height=43, corner_radius=10,
                  fg_color="#3478F6", hover_color="#2864D6",
                  font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                  command=submit).pack(fill="x", padx=24, pady=(8, 16))
    password.bind("<Return>", submit)

    def register():
        dialog = ctk.CTkToplevel(win)
        dialog.title("Create passenger account")
        dialog.geometry("430x560")
        dialog.resizable(False, False)
        dialog.transient(win)
        dialog.grab_set()
        fields = {}
        ctk.CTkLabel(dialog, text="Create passenger account",
                     font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold")
                     ).pack(anchor="w", padx=24, pady=(24, 12))
        for label, key, secret in [
            ("Full name", "name", False), ("Username", "username", False),
            ("Email", "email", False), ("Phone", "phone", False),
            ("Password (8+ characters)", "password", True)
        ]:
            ctk.CTkLabel(dialog, text=label, anchor="w").pack(fill="x", padx=24, pady=(9, 3))
            entry = ctk.CTkEntry(dialog, height=38, show="•" if secret else "")
            entry.pack(fill="x", padx=24)
            fields[key] = entry
            if secret:
                visible = tk.BooleanVar(value=False)
                ctk.CTkCheckBox(dialog, text="Show password", variable=visible,
                    command=lambda e=entry,v=visible:e.configure(show="" if v.get() else "•"),
                    font=ctk.CTkFont(size=10)).pack(anchor="w",padx=24,pady=(3,0))

        def save():
            try:
                create_user(fields["username"].get(), fields["password"].get(),
                            fields["name"].get(), fields["email"].get(),
                            fields["phone"].get(), "user")
                messagebox.showinfo("Account created", "You can now sign in.", parent=dialog)
                dialog.grab_release()
                dialog.destroy()
            except Exception as exc:
                messagebox.showerror("Registration", str(exc), parent=dialog)

        ctk.CTkButton(dialog, text="Create account", command=save,
                      height=42).pack(fill="x", padx=24, pady=22)

    ctk.CTkButton(win, text="New passenger?  Create your account",
                  fg_color="transparent", text_color="#3478F6",
                  hover_color="#E7EFFB", command=register
                  ).pack(pady=(8, 14))
    win.update_idletasks()
    x = max(0, (win.winfo_screenwidth() - win.winfo_width()) // 2)
    y = max(0, (win.winfo_screenheight() - win.winfo_height()) // 2)
    win.geometry(f"+{x}+{y}")
    username.focus_set()
    win.wait_window()
    return result["user"]

def create_first_admin(root):
    import tkinter as tk
    from tkinter import ttk, messagebox
    win=tk.Toplevel(root);win.title("Create first administrator");win.geometry("430x500");win.configure(bg="#F3F6FA");win.grab_set()
    tk.Label(win,text="INITIAL ADMIN SETUP",bg="#14263D",fg="white",font=("Segoe UI",15,"bold"),pady=18).pack(fill="x")
    fields={}
    for label,key,secret in [("Full name","name",False),("Username","username",False),("Email","email",False),("Phone","phone",False),("Password (8+ characters)","password",True)]:
        tk.Label(win,text=label,bg="#F3F6FA",fg="#192D45").pack(anchor="w",padx=24,pady=(12,2))
        e=tk.Entry(win,width=40,show="•" if secret else "");e.pack(padx=24,ipady=6);fields[key]=e
        if secret:
            visible=tk.BooleanVar(value=False)
            tk.Checkbutton(win,text="Show password",variable=visible,
                command=lambda entry=e,state=visible:entry.configure(show="" if state.get() else "•"),
                bg="#F3F6FA",fg="#192D45",activebackground="#F3F6FA").pack(anchor="w",padx=24)
    result={"ok":False}
    def save():
        try:
            create_user(fields["username"].get(),fields["password"].get(),fields["name"].get(),fields["email"].get(),fields["phone"].get(),"admin")
            result["ok"]=True;win.destroy()
        except Exception as ex:messagebox.showerror("Admin setup",str(ex),parent=win)
    ttk.Button(win,text="Create administrator",command=save).pack(pady=20)
    win.wait_window();return result["ok"]
