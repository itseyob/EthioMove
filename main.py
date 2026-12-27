"""EthioMove Addis Ababa public transport desktop prototype."""
import tkinter as tk
import sys
import traceback
import threading
import customtkinter as ctk
from tkinter import ttk, messagebox, simpledialog
from database import TransportDB
from gps_simulator import VehicleSimulator
from map_view import AddisMapView
from mobility import JourneyEngine, CapacityDemo, Analytics, Assistant, EthioMoveAgent
from auth import authenticate, create_first_admin, count_users, update_profile, list_users
from gtfs_importer import import_bus_feed
from ui_preferences import PALETTES, load_preferences, save_preferences, translate

P={"bg":"#F3F6FA","white":"#FFFFFF","nav":"#14263D","nav2":"#213D5B","ink":"#192D45","muted":"#738397","line":"#E3EAF2","blue":"#3478F6","teal":"#159783","amber":"#D18B25"}
FONT="Segoe UI"

class EthioMoveApp:
    PAGES=["My workspace","Admin workspace","Overview","Live map","Plan a trip","Routes","Stops","Vehicles","Trips","Fares","Assistant","Analytics"]
    def __init__(self,root,user=None):
        self.user=user or {'role':'user','full_name':'Passenger'}
        self.preferences=load_preferences()
        self.theme=self.preferences['theme']; self.language=self.preferences['language']
        global P, FONT
        P.update(PALETTES[self.theme])
        FONT = 'Nyala' if self.language == 'am' else 'Segoe UI'
        ctk.set_appearance_mode(self.theme)
        self.active=True
        self.root=root; root.title("EthioMove | Urban Mobility"); root.geometry("1380x860"); root.minsize(1100,720); root.configure(fg_color=P["bg"])
        self.db=TransportDB()
        # Import the local GTFS network automatically on first launch after the files are added.
        # Preserve an existing GTFS import so manual admin edits are not overwritten on every start.
        try:
            if self.db.get_trip_count() == 0:
                import_result = import_bus_feed(self.db)
                print("GTFS import complete:", import_result)
        except Exception as exc:
            print("GTFS auto-import skipped:", exc)
        self.sim=VehicleSimulator(self.db.get_vehicles()); self.capacity=CapacityDemo(self.sim.vehicles); self.journeys=JourneyEngine(self.db); self.analytics=Analytics(self.db); self.assistant=Assistant(self.db); self.ai_agent=EthioMoveAgent(self.db,self.user); self.page="My workspace" if self.user.get("role")=="user" else "Admin workspace"
        self.style=ttk.Style()
        try:self.style.theme_use("clam")
        except tk.TclError:pass
        self.style.configure("Treeview",rowheight=34,font=(FONT,9),background="white",fieldbackground="white",foreground=P["ink"])
        self.style.configure("Treeview.Heading",font=(FONT,9,"bold"),padding=9,background="#EEF3F8",foreground=P["muted"])
        self.style.configure("TButton",font=(FONT,9,"bold"),padding=8)
        self._shell(); self.show_page(self.page); self._tick()
    def _shell(self):
        side=ctk.CTkFrame(self.root,fg_color=P["nav"],corner_radius=0,width=238)
        side.pack(side="left",fill="y"); side.pack_propagate(False)
        brand=ctk.CTkFrame(side,fg_color="transparent")
        brand.pack(fill="x",padx=20,pady=(28,34))
        logo=tk.Canvas(brand,width=46,height=46,bg=P["nav"],highlightthickness=0)
        logo.pack(side="left")
        logo.create_rectangle(2,2,44,44,fill=P["blue"],outline=P["blue"])
        logo.create_line(11,33,19,24,27,29,36,12,fill="white",width=4,smooth=True,capstyle="round")
        logo.create_oval(30,7,40,17,fill="#F2C230",outline="white",width=1)
        ctk.CTkLabel(brand,text="EthioMove\nURBAN MOBILITY",justify="left",
                     text_color="white",font=ctk.CTkFont(family=FONT,size=15,weight="bold")
                     ).pack(side="left",padx=12)
        ctk.CTkLabel(side,text="WORKSPACE",text_color="#8FA5BC",
                     font=ctk.CTkFont(family=FONT,size=10,weight="bold")
                     ).pack(anchor="w",padx=22,pady=(0,10))
        self.nav={}
        icons=["⌂","⚙","⌂","⌖","⇄","▤","●","🚗","▤","◇","✦","▥"]
        if self.user.get("role")=="admin":
            visible_pages=[p for p in self.PAGES if p!="My workspace"]
        else:
            # Passengers only receive passenger-facing tools; network control and analytics stay private.
            restricted={"Admin workspace","Overview","Vehicles","Taxis","Analytics"}
            visible_pages=[p for p in self.PAGES if p not in restricted]
        nav_scroll=ctk.CTkScrollableFrame(side,fg_color="transparent",corner_radius=0)
        nav_scroll.pack(fill="both",expand=True,padx=5)
        for name in visible_pages:
            ico=icons[self.PAGES.index(name)]
            b=ctk.CTkButton(nav_scroll,text=f"{ico}   {self.tr(name)}",anchor="w",height=44,corner_radius=10,
                fg_color="transparent",hover_color=P["nav2"],text_color="#D6E1EC",
                font=ctk.CTkFont(family=FONT,size=13),
                command=lambda n=name:self.show_page(n))
            b.pack(fill="x",padx=7,pady=3); self.nav[name]=b
        foot=ctk.CTkFrame(side,fg_color=P["nav2"],corner_radius=14)
        foot.pack(side="bottom",fill="x",padx=14,pady=18)
        ctk.CTkLabel(foot,text="ETHIOMOVE NETWORK",text_color="#9BB9D3",
                     font=ctk.CTkFont(family=FONT,size=9,weight="bold")
                     ).pack(anchor="w",padx=14,pady=(12,3))
        ctk.CTkLabel(foot,text="GTFS 2026 · 60 buses · 10 taxis",text_color="white",
                     font=ctk.CTkFont(family=FONT,size=11)
                     ).pack(anchor="w",padx=14,pady=(0,12))
        main=ctk.CTkFrame(self.root,fg_color=P["bg"],corner_radius=0)
        main.pack(side="left",fill="both",expand=True)
        top=ctk.CTkFrame(main,fg_color=P["white"],corner_radius=0,height=66)
        top.pack(fill="x"); top.pack_propagate(False)
        ctk.CTkLabel(top,text="ADDIS ABABA  /  TRANSPORT NETWORK",text_color=P["muted"],
                     font=ctk.CTkFont(family=FONT,size=10,weight="bold")
                     ).pack(side="left",padx=22)
        ctk.CTkButton(top,text="☾ Theme",width=88,command=lambda:self._open_preferences_popup('theme'),
                      fg_color="#EEF3F8",text_color=P["ink"],hover_color="#DCE7F2").pack(side="right",padx=5,pady=10)
        ctk.CTkButton(top,text="🌐 EN" if self.language == "en" else "🌐 አማ",width=82,
                      command=lambda:self._open_preferences_popup('language'),
                      fg_color="#E8F1FF",text_color=P["blue"],hover_color="#DCE7F2").pack(side="right",padx=5,pady=10)
        ctk.CTkButton(top,text="← Back",width=76,command=self.go_back,
                      fg_color="#EEF3F8",text_color=P["ink"],hover_color="#DCE7F2").pack(side="right",padx=5,pady=10)
        ctk.CTkButton(top,text="Log out",width=76,command=self.logout,
                      fg_color=P["nav"],hover_color=P["nav2"]).pack(side="right",padx=5,pady=10)
        ctk.CTkLabel(top,text="●  "+self.user["role"].upper(),fg_color="#E5F6F2",
                     text_color=P["teal"],corner_radius=9,
                     font=ctk.CTkFont(family=FONT,size=10,weight="bold")
                     ).pack(side="right",padx=10,pady=12)
        notice=ctk.CTkFrame(main,fg_color="#FFF3DC",corner_radius=0,height=34)
        notice.pack(fill="x"); notice.pack_propagate(False)
        ctk.CTkLabel(notice,text="GTFS route and timetable data  ·  Taxi movement is simulated, not live.",
                     text_color="#805712",font=ctk.CTkFont(family=FONT,size=10,weight="bold")
                     ).pack(anchor="w",padx=24,pady=7)
        self.area=ctk.CTkScrollableFrame(main,fg_color=P["bg"],corner_radius=0)
        self.area.pack(fill="both",expand=True,padx=18,pady=12)
        self._floating_chat()
        ctk.CTkLabel(main,text="EthioMove student prototype  •  Python + CustomTkinter + SQLite",
                     text_color="#8B9AAC",font=ctk.CTkFont(family=FONT,size=9)
                     ).pack(side="bottom",pady=8)
    def tr(self, value):
        return translate(value, self.language)

    def _open_preferences_popup(self, kind):
        popup = ctk.CTkToplevel(self.root)
        popup.title(self.tr('Appearance') if kind == 'theme' else self.tr('Language'))
        popup.geometry('300x220' if kind == 'theme' else '300x200')
        popup.resizable(False, False)
        popup.transient(self.root)
        popup.grab_set()
        panel = ctk.CTkFrame(popup, fg_color=P['white'], corner_radius=18)
        panel.pack(fill='both', expand=True, padx=12, pady=12)
        heading = self.tr('Choose appearance' if kind == 'theme' else 'Choose language')
        ctk.CTkLabel(panel, text=heading, text_color=P['ink'],
                     font=ctk.CTkFont(family=FONT, size=16, weight='bold')).pack(anchor='w', padx=18, pady=(18, 12))
        choices = [('☀  Light', 'light'), ('☾  Dark', 'dark')] if kind == 'theme' else [('🇬🇧  English', 'en'), ('አማ  አማርኛ', 'am')]
        for label, value in choices:
            active = (self.theme == value) if kind == 'theme' else (self.language == value)
            ctk.CTkButton(panel, text=label, height=42, corner_radius=12,
                          fg_color=P['blue'] if active else P['bg'],
                          text_color='white' if active else P['ink'],
                          hover_color=P['nav2'] if active else P['line'],
                          command=lambda v=value, w=popup: (w.destroy(), self._set_preference(kind, v))
                          ).pack(fill='x', padx=16, pady=5)

    def _set_preference(self, kind, value):
        if kind == 'theme' and value in PALETTES: self.theme = value
        elif kind == 'language' and value in ('en', 'am'): self.language = value
        else: return
        self.preferences = {'theme': self.theme, 'language': self.language}
        save_preferences(self.preferences)
        global P, FONT
        P.update(PALETTES[self.theme])
        FONT = 'Nyala' if self.language == 'am' else 'Segoe UI'
        ctk.set_appearance_mode(self.theme)
        current_page = self.page
        for widget in self.root.winfo_children(): widget.destroy()
        self._shell()
        self.show_page(current_page)

    def _translate_tree(self, widget):
        try:
            if isinstance(widget, ttk.Treeview):
                for column in widget['columns']:
                    heading = widget.heading(column, 'text')
                    widget.heading(column, text=self.tr(heading))
            for option in ('text', 'placeholder_text'):
                try:
                    current = widget.cget(option); updated = self.tr(current)
                    if updated != current: widget.configure(**{option: updated})
                except (tk.TclError, TypeError, AttributeError, ValueError): pass
            if isinstance(widget, ttk.Combobox):
                values = widget.cget('values')
                if values: widget.configure(values=tuple(self.tr(v) for v in values))
        except (tk.TclError, TypeError, AttributeError, ValueError): pass
        try:
            children = widget.winfo_children()
        except (tk.TclError, RuntimeError):
            return
        for child in children:
            self._translate_tree(child)

    def _recolor_tree(self, widget):
        if self.theme != 'dark': return
        color_map = {
            'white': P['white'], '#FFFFFF': P['white'], '#ffffff': P['white'],
            '#FAFCFE': '#172334', '#F3F6FA': P['bg'], '#EEF3F8': '#263449',
            '#E3EAF2': P['line'], '#DCE7F2': '#34465E', '#EDF2F7': '#27364A',
            '#F5F7FA': '#1B293B', '#192D45': P['ink'], '#14263D': P['nav'],
            '#213D5B': P['nav2'], '#738397': P['muted'], '#8B9AAC': P['muted'],
            '#8495A8': P['muted'], '#D6E1EC': '#D7E2EF', '#AFC4D8': '#B7C9DD',
            '#9BB9D3': '#B7C9DD', '#8FA5BC': '#A6B8CB', '#805712': '#E8C77D'
        }
        for option in ('bg', 'fg', 'highlightbackground', 'selectbackground', 'insertbackground',
                       'fg_color', 'text_color', 'hover_color', 'border_color', 'placeholder_text_color'):
            try:
                value = widget.cget(option)
                if isinstance(value, str) and value in color_map: widget.configure(**{option: color_map[value]})
            except (tk.TclError, TypeError, AttributeError, ValueError): pass
        try:
            children = widget.winfo_children()
        except (tk.TclError, RuntimeError):
            return
        for child in children:
            self._recolor_tree(child)

    def go_back(self):
        self.show_page(getattr(self,"previous_page","My workspace" if self.user.get("role")=="user" else "Admin workspace"))

    def logout(self):
        if not messagebox.askyesno("Log out","Return to the sign-in screen?"): return
        self.active=False
        for widget in self.root.winfo_children(): widget.destroy()
        user=authenticate(self.root)
        if user:
            self.__init__(self.root,user)
        else:
            self.root.destroy()

    def _floating_chat(self):
        self.chat_button=ctk.CTkButton(self.root,text="🤖",width=54,height=54,
            corner_radius=27,fg_color=P["blue"],hover_color=P["nav2"],
            font=ctk.CTkFont(size=22),command=self._open_chat_popup)
        self.chat_button.place(relx=1.0,rely=1.0,x=-28,y=-28,anchor="se")

    def _open_chat_popup(self):
        if getattr(self,"chat_popup",None) is not None and self.chat_popup.winfo_exists():
            self.chat_popup.lift(); return
        self.chat_popup=ctk.CTkToplevel(self.root)
        self.chat_popup.title("EthioMove assistant"); self.chat_popup.geometry("390x470")
        panel=ctk.CTkFrame(self.chat_popup,fg_color="white"); panel.pack(fill="both",expand=True,padx=10,pady=10)
        self.floating_chat_log=tk.Text(panel,wrap="word",state="disabled",bg="#FAFCFE",bd=0)
        self.floating_chat_log.pack(fill="both",expand=True,padx=8,pady=8)
        row=ctk.CTkFrame(panel,fg_color="white"); row.pack(fill="x",padx=8,pady=8)
        self.floating_chat_entry=ctk.CTkEntry(row,placeholder_text="Ask about EthioMove")
        self.floating_chat_entry.pack(side="left",fill="x",expand=True,padx=(0,6))
        ctk.CTkButton(row,text="Send",width=65,command=self._send_floating_chat).pack(side="right")
        display_name=self.user.get("full_name") or self.user.get("username") or "there"
        if self.user.get("role")=="admin":
            greeting=(f"Welcome back, {display_name}! I’m your EthioMove Administration Assistant. "
                      "I can review route and stop information, vehicle records, assignments, network statistics "
                      "and service coverage. I have read-only access and cannot change records.")
        else:
            greeting=(f"Welcome to EthioMove, {display_name}! I can help you explore public routes and stops, "
                      "understand estimated fares, and use Plan a trip to find journey options. "
                      "Vehicle positions on the map are simulated, not live GPS.")
        self._append_floating_chat("EthioMove",greeting)

    def _append_floating_chat(self,who,message):
        self.floating_chat_log.configure(state="normal")
        self.floating_chat_log.insert("end",who+"\n"+message+"\n\n")
        self.floating_chat_log.configure(state="disabled"); self.floating_chat_log.see("end")

    def _send_floating_chat(self):
        question=self.floating_chat_entry.get().strip()
        if not question or getattr(self, "ai_busy", False): return
        self.floating_chat_entry.delete(0,"end")
        self._append_floating_chat("YOU",question)
        self.ai_busy=True
        threading.Thread(target=self._run_agent, args=(question, "floating"), daemon=True).start()

    def _run_agent(self, question, target):
        try:
            answer=self.ai_agent.answer(question, self.language)
        except Exception as exc:
            answer="I couldn't complete that request: " + str(exc)
        self.root.after(0, lambda:self._finish_agent(answer, target))

    def _finish_agent(self, answer, target):
        self.ai_busy=False
        try:
            if target=="floating" and getattr(self, "floating_chat_log", None) and self.floating_chat_log.winfo_exists():
                self._append_floating_chat("ETHIOMOVE",answer)
            elif target=="page" and getattr(self, "chat", None) and self.chat.winfo_exists():
                self.add_chat("ETHIOMOVE",answer)
            if getattr(self, "ai_send_button", None) and self.ai_send_button.winfo_exists():
                self.ai_send_button.configure(state="normal", text=self.tr("Send"))
        except tk.TclError:
            pass

    def clear(self):
        for w in self.area.winfo_children():w.destroy()
    def heading(self,title,sub):
        tk.Label(self.area,text=self.tr(title),bg=P["bg"],fg=P["ink"],font=(FONT,22,"bold")).pack(anchor="w")
        tk.Label(self.area,text=self.tr(sub),bg=P["bg"],fg=P["muted"],font=(FONT,9)).pack(anchor="w",pady=(4,17))
    def panel(self,parent,title=None,sub=None):
        f=ctk.CTkFrame(parent,fg_color=P["white"],corner_radius=16,border_width=0)
        if title:
            ctk.CTkLabel(f,text=self.tr(title),text_color=P["ink"],
                font=ctk.CTkFont(family=FONT,size=14,weight="bold")
                ).pack(anchor="w",padx=20,pady=(18,3))
            if sub:
                ctk.CTkLabel(f,text=self.tr(sub),text_color=P["muted"],
                    font=ctk.CTkFont(family=FONT,size=10)
                    ).pack(anchor="w",padx=20,pady=(0,8))
        return f
    def show_page(self,name):
        pages={"My workspace":self.passenger_workspace,"Admin workspace":self.admin_workspace,
               "Overview":self.dashboard,"Live map":self.map_page,"Plan a trip":self.planner,
               "Routes":self.routes_page,"Stops":self.stops_page,"Vehicles":self.fleet_page,"Taxis":self.fleet_page,"Trips":self.trips_page,"Fares":self.fares_page,
               "Assistant":self.assistant_page,"Analytics":self.analytics_page}
        restricted={"Admin workspace","Overview","Vehicles","Taxis","Analytics"}
        if self.user.get("role")!="admin" and name in restricted:
            messagebox.showerror("Access denied","This section is available to administrators only.")
            name="My workspace"
        if name not in pages:
            raise ValueError("Unknown EthioMove page: " + str(name))
        old_page=getattr(self,"page",name)
        if old_page != name:
            self.previous_page=old_page
        self.page=name
        for n,b in self.nav.items():
            b.configure(fg_color=P["nav2"] if n==name else "transparent",
                        text_color="white" if n==name else "#D6E1EC")
        self.clear()
        try:
            pages[name]()
            self._translate_tree(self.root)
            self._recolor_tree(self.root)
            if self.theme == 'dark':
                self.style.configure('Treeview', background=P['white'], fieldbackground=P['white'], foreground=P['ink'])
                self.style.configure('Treeview.Heading', background='#263449', foreground=P['muted'])
        except Exception:
            details=traceback.format_exc()
            try:
                from pathlib import Path
                with Path(__file__).resolve().with_name("startup_error.txt").open("a",encoding="utf-8") as log:
                    log.write("\n\n--- Page error: " + name + " ---\n" + details)
            except OSError:
                pass
            self.clear()
            card=ctk.CTkFrame(self.area,fg_color=P["white"],corner_radius=18)
            card.pack(fill="both",expand=True,padx=12,pady=12)
            ctk.CTkLabel(card,text=name + " could not be displayed",
                         text_color="#B54747",
                         font=ctk.CTkFont(family=FONT,size=21,weight="bold")
                         ).pack(anchor="w",padx=26,pady=(26,8))
            ctk.CTkLabel(card,text="The rest of EthioMove is still running. A diagnostic report was saved to startup_error.txt.",
                         text_color=P["muted"],font=ctk.CTkFont(family=FONT,size=11),
                         wraplength=700,justify="left"
                         ).pack(anchor="w",padx=26,pady=(0,18))
            ctk.CTkButton(card,text="Return to overview",
                          command=lambda:self.show_page("Overview"),
                          fg_color=P["blue"],hover_color=P["nav2"]
                          ).pack(anchor="w",padx=26,pady=(0,26))
    def draw_map(self,cv):
        cv.delete("all"); w=max(cv.winfo_width(),500); h=max(cv.winfo_height(),280)
        for x in range(20,w,48):cv.create_line(x,20,x,h-15,fill="#EDF2F7")
        for y in range(20,h,48):cv.create_line(10,y,w-10,y,fill="#EDF2F7")
        cv.create_text(14,12,text="SCHEMATIC ROUTE · NOT TO SCALE",anchor="nw",fill="#8495A8",font=(FONT,8,"bold"))
        all_stops=self.db.get_stops()
        if len(all_stops)<2:return
        # Keep the overview lightweight: show a representative sample instead
        # of drawing hundreds of overlapping labels on every refresh.
        stops=all_stops[::max(1,(len(all_stops)+29)//30)]
        y=int(h*.56); xs=[int(50+i*(w-100)/(len(stops)-1)) for i in range(len(stops))]
        cv.create_line(xs[0],y,xs[-1],y,fill="#D7E3F0",width=13,capstyle="round")
        cv.create_line(xs[0],y,xs[-1],y,fill=P["blue"],width=3)
        for x,s in zip(xs,stops):
            cv.create_oval(x-8,y-8,x+8,y+8,fill="white",outline=P["blue"],width=3)
            cv.create_text(x,y+23,text=s,fill=P["ink"],font=(FONT,8,"bold"))
        vehicles=self.sim.vehicles[::max(1,(len(self.sim.vehicles)+29)//30)]
        for i,v in enumerate(vehicles):
            x=int(50+v["position"]*(w-100)); yy=y-52-(i%2)*27
            dot="#F2C230" if v.get("type","taxi")=="taxi" else "#E34B4B"
            cv.create_oval(x-8,yy-8,x+8,yy+8,fill=dot,outline="white",width=2)
    def passenger_workspace(self):
        self.heading("Passenger workspace","Your personal travel dashboard. Plan journeys, save useful routes and manage your account.")
        profile=self.user
        tabs=ctk.CTkTabview(self.area,fg_color=P["bg"],segmented_button_selected_color=P["blue"],
                           segmented_button_selected_hover_color=P["nav2"],corner_radius=14)
        tabs.pack(fill="both",expand=True)
        for name in ("Overview","My journeys","Favorite routes","My profile"): tabs.add(name)

        overview=tabs.tab("Overview")
        welcome=ctk.CTkFrame(overview,fg_color=P["nav"],corner_radius=18)
        welcome.pack(fill="x",pady=(10,14))
        ctk.CTkLabel(welcome,text="YOUR ETHIOMOVE ACCOUNT",text_color="#AFC4D8",
                     font=ctk.CTkFont(size=10,weight="bold")).pack(anchor="w",padx=22,pady=(18,3))
        ctk.CTkLabel(welcome,text="Hello, "+(profile.get("full_name") or profile.get("username","Passenger")),
                     text_color="white",font=ctk.CTkFont(size=24,weight="bold")).pack(anchor="w",padx=22)
        ctk.CTkLabel(welcome,text="Plan a trip, keep your favourite routes and review your travel history.",
                     text_color="#D6E1EC",font=ctk.CTkFont(size=11)).pack(anchor="w",padx=22,pady=(3,18))
        routes=self.db.get_routes(); stops=self.db.get_stops()
        history=self.db.get_passenger_journeys(profile["id"],1000)
        favorites=self.db.get_passenger_favorites(profile["id"])
        stats=tk.Frame(overview,bg=P["bg"]);stats.pack(fill="x",pady=(0,14))
        for i,(label,value,color) in enumerate([
            ("AVAILABLE BUS ROUTES",len(routes),P["blue"]),("NETWORK STOPS",len(stops),P["teal"]),
            ("SAVED JOURNEYS",len(history),"#8065C7"),("FAVORITE ROUTES",len(favorites),P["amber"])]):
            card=tk.Frame(stats,bg="white",highlightthickness=1,highlightbackground=P["line"],padx=15,pady=12)
            tk.Label(card,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold")).pack(anchor="w")
            tk.Label(card,text=str(value),bg="white",fg=color,font=(FONT,21,"bold")).pack(anchor="w",pady=5)
            card.grid(row=0,column=i,sticky="nsew",padx=(0,8));stats.grid_columnconfigure(i,weight=1)
        row=tk.Frame(overview,bg=P["bg"]);row.pack(fill="x")
        plan=self.panel(row,"Plan a journey","Choose two stops to find a route.")
        plan.pack(side="left",fill="both",expand=True,padx=(0,10))
        form=tk.Frame(plan,bg="white");form.pack(fill="x",padx=16,pady=(8,16))
        self.passenger_origin=tk.StringVar(value=stops[0] if stops else "")
        self.passenger_destination=tk.StringVar(value=stops[-1] if len(stops)>1 else "")
        for i,(label,var) in enumerate([("FROM",self.passenger_origin),("TO",self.passenger_destination)]):
            cell=tk.Frame(form,bg="white");cell.grid(row=0,column=i,sticky="ew",padx=(0,10))
            tk.Label(cell,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold")).pack(anchor="w",pady=(0,5))
            self._stop_search_combo(cell,var,stops).pack(fill="x")
            form.grid_columnconfigure(i,weight=1)
        ctk.CTkButton(form,text="Find my journey  →",command=self.start_passenger_journey,
                      fg_color=P["blue"]).grid(row=1,column=0,columnspan=2,sticky="ew",pady=(12,0))
        quick=self.panel(row,"Quick access","Open the main passenger tools.")
        quick.pack(side="left",fill="y")
        for label,page in [("Browse bus routes","Routes"),("Open live map","Live map"),("Ask EthioMove AI","Assistant")]:
            ctk.CTkButton(quick,text=label,anchor="w",fg_color="#EEF3F8",text_color=P["ink"],
                          hover_color="#DCE7F2",command=lambda p=page:self.show_page(p)
                          ).pack(fill="x",padx=14,pady=6)
        recent=self.panel(overview,"Recent journey","Your latest saved trip.")
        recent.pack(fill="x",pady=(14,0))
        if history:
            item=history[0]
            tk.Label(recent,text=item["origin"]+"  →  "+item["destination"],bg="white",
                     fg=P["ink"],font=(FONT,12,"bold")).pack(anchor="w",padx=18,pady=(10,2))
            tk.Label(recent,text=f'{item["minutes"]} min · {item["fare"]:.2f} ETB estimate · {item["created_at"]}',
                     bg="white",fg=P["muted"],font=(FONT,9)).pack(anchor="w",padx=18,pady=(0,12))
        else:
            tk.Label(recent,text="No saved journeys yet. Your saved trips will appear here.",
                     bg="white",fg=P["muted"],font=(FONT,9)).pack(anchor="w",padx=18,pady=14)

        journeys_tab=tabs.tab("My journeys")
        jpanel=self.panel(journeys_tab,"Saved journey history","Only you can see and manage your saved journeys.")
        jpanel.pack(fill="both",expand=True,pady=(10,0))
        jf,jtree=self.tree(jpanel,("from","to","minutes","fare","routes","date"),
            ("FROM","TO","MINUTES","FARE ETB","ROUTES USED","SAVED AT"))
        jf.pack(fill="both",expand=True,padx=12,pady=8)
        for item in history:
            jtree.insert("","end",iid=str(item["id"]),values=(item["origin"],item["destination"],
                item["minutes"],f'{item["fare"]:.2f}',item["route_summary"],item["created_at"]))
        actions=tk.Frame(jpanel,bg="white");actions.pack(fill="x",padx=12,pady=(0,12))
        def repeat_selected():
            sel=jtree.selection()
            if not sel: messagebox.showinfo("Select journey","Choose a saved journey first.");return
            item=next((x for x in history if x["id"]==int(sel[0])),None)
            if item:self.repeat_passenger_journey(item)
        def delete_selected():
            sel=jtree.selection()
            if not sel: messagebox.showinfo("Select journey","Choose a saved journey first.");return
            self.db.delete_passenger_journey(profile["id"],int(sel[0]))
            self.show_page("My workspace")
        ttk.Button(actions,text="Plan this journey again",command=repeat_selected).pack(side="left",padx=(0,8))
        ttk.Button(actions,text="Delete selected",command=delete_selected).pack(side="left")

        favorites_tab=tabs.tab("Favorite routes")
        favpanel=self.panel(favorites_tab,"Your favorite bus routes","Save routes from the Routes page to keep them here.")
        favpanel.pack(fill="both",expand=True,pady=(10,0))
        ff,ftree=self.tree(favpanel,("code","name","km","minutes","fare"),
            ("BUS NO.","ROUTE","KM","MINUTES","FARE ETB"))
        ff.pack(fill="both",expand=True,padx=12,pady=8)
        for item in favorites:
            ftree.insert("","end",iid=str(item["id"]),values=(item["code"],item["name"],
                f'{item["distance_km"]:.2f}',item["minutes"],f'{item["fare"]:.2f}'))
        def remove_favorite():
            sel=ftree.selection()
            if not sel: messagebox.showinfo("Select route","Choose a favorite route first.");return
            self.db.toggle_passenger_favorite(profile["id"],int(sel[0]))
            self.show_page("My workspace")
        ttk.Button(favpanel,text="Remove selected favorite",command=remove_favorite).pack(anchor="w",padx=12,pady=(0,12))

        profile_tab=tabs.tab("My profile")
        account=self.panel(profile_tab,"Account details","Your personal passenger information.")
        account.pack(fill="x",pady=(10,0))
        for label,value in [("FULL NAME",profile.get("full_name","")),("USERNAME",profile.get("username","")),
                            ("EMAIL",profile.get("email","Not provided")),("PHONE",profile.get("phone","Not provided")),
                            ("ACCOUNT TYPE","Passenger"),("MEMBER SINCE",profile.get("created_at",""))]:
            line=tk.Frame(account,bg="white");line.pack(fill="x",padx=18,pady=7)
            tk.Label(line,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold"),width=18,anchor="w").pack(side="left")
            tk.Label(line,text=value,bg="white",fg=P["ink"],font=(FONT,9)).pack(side="left")
        ctk.CTkButton(account,text="Edit my profile",command=self.edit_passenger_profile,
                      fg_color=P["nav"],hover_color=P["nav2"]).pack(anchor="w",padx=18,pady=16)

    def start_passenger_journey(self):
        stops=self.db.get_stops()
        origin=self._canonical_stop(self.passenger_origin.get(),stops)
        destination=self._canonical_stop(self.passenger_destination.get(),stops)
        if not origin or not destination:
            messagebox.showinfo("Choose valid stops","Type a stop name and select an exact match from the suggestions.")
            return
        self.pending_origin=origin;self.pending_destination=destination
        self.show_page("Plan a trip")

    def repeat_passenger_journey(self,item):
        self.pending_origin=item["origin"];self.pending_destination=item["destination"]
        self.show_page("Plan a trip")

    def edit_passenger_profile(self):
        w=ctk.CTkToplevel(self.root);w.title("Edit passenger profile");w.geometry("430x420");w.transient(self.root);w.grab_set()
        fields={}
        ctk.CTkLabel(w,text="Update your details",font=ctk.CTkFont(size=20,weight="bold")).pack(anchor="w",padx=24,pady=(22,12))
        for label,key in [("Full name","full_name"),("Email","email"),("Phone","phone")]:
            ctk.CTkLabel(w,text=label).pack(anchor="w",padx=24,pady=(8,3))
            entry=ctk.CTkEntry(w,height=38);entry.pack(fill="x",padx=24)
            entry.insert(0,self.user.get(key,""));fields[key]=entry
        def save():
            try:
                self.user=update_profile(self.user["id"],fields["full_name"].get(),fields["email"].get(),fields["phone"].get())
                w.destroy();self.show_page("My workspace")
            except Exception as exc:messagebox.showerror("Profile update",str(exc),parent=w)
        ctk.CTkButton(w,text="Save changes",command=save).pack(fill="x",padx=24,pady=22)
    def dashboard(self):
        self.heading("Welcome to EthioMove","Explore Addis Ababa bus routes, stops and simulated transport vehicles.")
        stats=tk.Frame(self.area,bg=P["bg"]); stats.pack(fill="x",pady=(0,15))
        vals=[("BUS ROUTES",len(self.db.get_routes()),P["blue"]),("NETWORK STOPS",len(self.db.get_stops()),P["teal"]),("GTFS TRIPS",self.db.get_trip_count(),"#8065C7"),("BUSES",sum(1 for v in self.sim.vehicles if v["type"]=="bus"),"#D34C4C"),("TAXIS",sum(1 for v in self.sim.vehicles if v["type"]=="taxi"),P["amber"])]
        for i,(label,value,color) in enumerate(vals):
            c=tk.Frame(stats,bg="white",highlightthickness=1,highlightbackground=P["line"],padx=15,pady=13)
            tk.Label(c,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold")).pack(anchor="w")
            tk.Label(c,text=str(value),bg="white",fg=color,font=(FONT,21,"bold")).pack(anchor="w",pady=5)
            c.grid(row=0,column=i,sticky="nsew",padx=(0,10)); stats.grid_columnconfigure(i,weight=1)
        row=tk.Frame(self.area,bg=P["bg"]); row.pack(fill="both",expand=True)
        box=self.panel(row,"Network activity","Simulated bus and taxi markers on schematic route lines")
        box.pack(side="left",fill="both",expand=True,padx=(0,13))
        self.dashmap=tk.Canvas(box,bg="#FAFCFF",highlightthickness=0); self.dashmap.pack(fill="both",expand=True,padx=10,pady=10); self.draw_map(self.dashmap)
        right=tk.Frame(row,bg=P["bg"],width=240); right.pack(side="left",fill="y"); right.pack_propagate(False)
        quick=self.panel(right,"Quick actions"); quick.pack(fill="x",pady=(0,12))
        for text,page in [("Plan a journey  →","Plan a trip"),("Browse routes  →","Routes"),("Open transport map  →","Live map")]:
            tk.Button(quick,text=text,anchor="w",bg="white",fg=P["blue"],relief="flat",font=(FONT,9,"bold"),padx=15,pady=11,command=lambda p=page:self.show_page(p)).pack(fill="x")
        note=self.panel(right,"Prototype status"); note.pack(fill="x")
        tk.Label(note,text="SIMULATION ACTIVE",bg="#E5F6F2",fg=P["teal"],font=(FONT,8,"bold"),padx=9,pady=6).pack(anchor="w",padx=14,pady=12)
        tk.Label(note,text="60 bus and 10 taxi positions are simulated. No live GPS feed is connected.",bg="white",fg=P["muted"],wraplength=205,justify="left",font=(FONT,9)).pack(anchor="w",padx=14,pady=(0,14))
    def map_page(self):
        self.heading("Addis Ababa map","Red dots: 60 simulated buses. Yellow dots: 10 simulated taxis. No live GPS feed is connected.")
        p=self.panel(self.area,"Addis Ababa · OpenStreetMap","Map requires an internet connection. Markers and route lines are approximate GTFS route data.")
        p.pack(fill="both",expand=True)
        # Keep the map large and useful without taking over the entire application window.
        p.configure(height=650)
        p.pack_propagate(False)
        self.addis_map=AddisMapView(p,self.db,self.sim)
        self.addis_map.pack(fill="both",expand=True,padx=8,pady=8)
    def _stop_search_combo(self,parent,variable,stops):
        """Show all GTFS stops whose names begin with the text being typed."""
        combo=ttk.Combobox(parent,textvariable=variable,values=stops,state="normal")
        def filter_stops(event=None):
            if event and event.keysym in ("Up","Down","Left","Right","Return","Escape","Tab"):
                return
            query=variable.get().strip().casefold()
            matches=[stop for stop in stops if stop.casefold().startswith(query)] if query else stops
            combo.configure(values=matches)
            # Open the suggestion list as soon as matching results are available.
            if query and matches:
                combo.event_generate("<Down>")
        combo.bind("<KeyRelease>",filter_stops)
        combo.bind("<FocusIn>",lambda event:combo.configure(values=stops))
        return combo

    @staticmethod
    def _canonical_stop(value,stops):
        query=str(value or "").strip().casefold()
        return next((stop for stop in stops if stop.casefold()==query),None)

    def planner(self):
        self.heading("Plan your journey","Select an origin and destination to find journeys using the imported bus route network.")
        p=self.panel(self.area,"Journey details","Results use imported GTFS route directions. Travel times and fares are estimates."); p.pack(fill="x",pady=(0,14))
        form=tk.Frame(p,bg="white"); form.pack(fill="x",padx=16,pady=15)
        stops=self.db.get_stops(); self.start=tk.StringVar(value=getattr(self,"pending_origin",stops[0] if stops else "")); self.end=tk.StringVar(value=getattr(self,"pending_destination",stops[-1] if len(stops)>1 else "")); self.pending_origin=None; self.pending_destination=None
        for i,(label,var) in enumerate([("FROM",self.start),("TO",self.end)]):
            cell=tk.Frame(form,bg="white"); cell.grid(row=0,column=i,sticky="ew",padx=(0,14)); tk.Label(cell,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold")).pack(anchor="w",pady=(0,5)); self._stop_search_combo(cell,var,stops).pack(fill="x")
            form.grid_columnconfigure(i,weight=1)
        ttk.Button(form,text="Find routes",command=self.find_routes).grid(row=0,column=2,padx=5,pady=20)
        self.results=tk.Frame(self.area,bg=P["bg"]); self.results.pack(fill="both",expand=True); self.find_routes()
    def find_routes(self):
        if not hasattr(self,'results') or not self.results.winfo_exists(): return
        for w in self.results.winfo_children(): w.destroy()
        stops=self.db.get_stops()
        origin=self._canonical_stop(self.start.get(),stops)
        destination=self._canonical_stop(self.end.get(),stops)
        if not origin or not destination:
            messagebox.showinfo("Choose valid stops","Type a stop name and select an exact match from the suggestions.")
            return
        self.start.set(origin); self.end.set(destination)
        found=self.journeys.search(origin,destination)
        if not found:
            tk.Label(self.results,text='No journey found between these stops using routes with active vehicles. Try another pair or ask an administrator about fleet availability.',bg=P['bg'],fg=P['muted'],wraplength=760,justify="left").pack(anchor='w'); return
        found = sorted(found, key=lambda item: (item["transfers"], item["minutes"], item["fare"]))
        for i,j in enumerate(found):
            title = "RECOMMENDED · " if i == 0 else "ALTERNATIVE · "
            c=self.panel(self.results,title + '{} · {} TRANSFER(S)'.format(i+1,j['transfers'])); c.pack(fill='x',pady=5)
            row=tk.Frame(c,bg='white'); row.pack(fill='x',padx=15,pady=11)
            left=tk.Frame(row,bg='white'); left.pack(side='left',fill='x',expand=True)
            for leg in j['legs']:
                tk.Label(left,text='{}: {} → {}'.format(leg['route'],leg['from'],leg['to']),bg='white',fg=P['ink'],font=(FONT,10,'bold')).pack(anchor='w')
                tk.Label(left,text='Via: {} · {} passenger level (simulated)'.format(' → '.join(leg['stops']),leg['capacity']),bg='white',fg=P['muted'],font=(FONT,8)).pack(anchor='w',pady=(1,5))
            side=tk.Frame(row,bg="white");side.pack(side="right",anchor="e",padx=(12,0))
            metrics=tk.Frame(side,bg="white");metrics.pack(anchor="e")
            for label,value in (("TIME",f"{j['minutes']} min"),("FARE",f"{j['fare']:.2f} ETB"),
                                ("TRANSFERS",str(j["transfers"]))):
                metric=tk.Frame(metrics,bg="#F3F6FA",padx=10,pady=7)
                metric.pack(side="left",padx=(5,0))
                tk.Label(metric,text=label,bg="#F3F6FA",fg=P["muted"],
                         font=(FONT,7,"bold")).pack(anchor="center")
                tk.Label(metric,text=value,bg="#F3F6FA",fg=P["ink"],
                         font=(FONT,9,"bold")).pack(anchor="center",pady=(3,0))
            tk.Label(side,text="Estimated journey time includes waits",bg="white",
                     fg=P["muted"],font=(FONT,8)).pack(anchor="e",pady=(5,0))
            if self.user.get("role")=="user":
                ttk.Button(side,text="Save journey",command=lambda item=j:self.save_passenger_journey(item)).pack(anchor="e",pady=(7,0))
    def save_passenger_journey(self,item):
        try:
            summary=" | ".join(leg["route"] for leg in item["legs"])
            self.db.save_passenger_journey(self.user["id"],self.start.get(),self.end.get(),item["minutes"],item["fare"],summary)
            messagebox.showinfo("Journey saved","This journey is now available in your Passenger Workspace.")
        except Exception as exc:messagebox.showerror("Could not save journey",str(exc))
    def tree(self,parent,cols,heads):
        frame=tk.Frame(parent,bg="white",highlightthickness=1,highlightbackground=P["line"])
        t=ttk.Treeview(frame,columns=cols,show="headings")
        ybar=ttk.Scrollbar(frame,orient="vertical",command=t.yview)
        xbar=ttk.Scrollbar(frame,orient="horizontal",command=t.xview)
        t.configure(yscrollcommand=ybar.set,xscrollcommand=xbar.set)
        for c,h in zip(cols,heads):t.heading(c,text=h);t.column(c,width=140,anchor="w",stretch=True)
        t.grid(row=0,column=0,sticky="nsew");ybar.grid(row=0,column=1,sticky="ns");xbar.grid(row=1,column=0,sticky="ew")
        frame.grid_rowconfigure(0,weight=1);frame.grid_columnconfigure(0,weight=1)
        return frame,t
    def routes_page(self):
        self.heading("Route directory","Search every imported GTFS bus route and sort by distance, journey time or fare.")
        controls=tk.Frame(self.area,bg=P["bg"]); controls.pack(fill="x",pady=(0,10))
        query=tk.StringVar(); sort=tk.StringVar(value="Route name")
        tk.Entry(controls,textvariable=query,font=(FONT,10),width=34).pack(side="left",ipady=7,padx=(0,8))
        ttk.Combobox(controls,textvariable=sort,state="readonly",width=18,
                     values=["Route name","Bus number","Distance (km)","Estimated time","Fare"]).pack(side="left",padx=5)
        frame,t=self.tree(self.area,("code","name","distance","stops","minutes","fare"),
            ("BUS NO.","ROUTE","KM","STOPS","MIN","FARE ETB"))
        frame.pack(fill="both",expand=True)
        if self.user.get("role")=="user":
            def save_route_favorite():
                selected=t.selection()
                if not selected:
                    messagebox.showinfo("Select route","Choose a route from the table first.");return
                route_id=int(selected[0])
                saved=self.db.toggle_passenger_favorite(self.user["id"],route_id)
                messagebox.showinfo("Favorites","Route added to favorites." if saved else "Route removed from favorites.")
            ctk.CTkButton(self.area,text="☆ Save / remove selected route",command=save_route_favorite,
                          fg_color=P["nav"],hover_color=P["nav2"]).pack(anchor="w",pady=(8,12))
        def refresh(*_):
            for item in t.get_children(): t.delete(item)
            rows=self.db.get_routes(); term=query.get().casefold()
            rows=[x for x in rows if term in x["name"].casefold() or term in x["code"].casefold()
                  or any(term in stop.casefold() for stop in x["stops"])]
            key={"Route name":lambda x:x["name"].casefold(),"Bus number":lambda x:x["code"].casefold(),
                 "Distance (km)":lambda x:x["distance_km"],"Estimated time":lambda x:x["minutes"],
                 "Fare":lambda x:x["fare"]}[sort.get()]
            for route in sorted(rows,key=key):
                t.insert("","end",iid=str(route["id"]),values=(route["code"] or "—",route["name"],
                    "{:.2f}".format(route["distance_km"])," → ".join(route["stops"]),
                    route["minutes"],"{:.2f}".format(route["fare"])))
        query.trace_add("write",refresh); sort.trace_add("write",refresh); refresh()
        source=self.panel(self.area,"Complete GTFS route catalog","All bus route records from routes.txt, including routes without a usable stop sequence.")
        source.pack(fill="x",pady=(14,0))
        catalog_frame,catalog_tree=self.tree(source,("id","short","long","type"),
            ("GTFS ROUTE ID","ROUTE NUMBER","ROUTE NAME","TYPE"))
        catalog_frame.pack(fill="both",expand=True,padx=10,pady=10)
        for item in self.db.get_gtfs_route_catalog():
            catalog_tree.insert("","end",values=(item["route_id"],item["short_name"],item["long_name"],item["route_type"]))

    def stops_page(self):
        self.heading("Stop directory","Search every stop from the GTFS source, including stop IDs and coordinates.")
        query=tk.StringVar()
        tk.Entry(self.area,textvariable=query,font=(FONT,10),width=42).pack(anchor="w",ipady=7,pady=(0,10))
        frame,t=self.tree(self.area,("id","name","lat","lon","type","parent"),
            ("STOP ID","STOP NAME","LATITUDE","LONGITUDE","TYPE","PARENT STATION"))
        frame.pack(fill="both",expand=True)
        def refresh(*_):
            for item in t.get_children():t.delete(item)
            term=query.get().casefold()
            for stop in self.db.get_stop_catalog():
                if term and term not in " ".join(str(v) for v in stop.values()).casefold():continue
                t.insert("","end",values=(stop["stop_id"],stop["name"],
                    "" if stop["latitude"] is None else stop["latitude"],
                    "" if stop["longitude"] is None else stop["longitude"],
                    stop["location_type"],stop["parent_station"]))
        query.trace_add("write",refresh); refresh()
    def trips_page(self):
        self.heading("GTFS trips","Imported trip records and stop-time sequences from the source timetable.")
        controls=tk.Frame(self.area,bg=P["bg"]); controls.pack(fill="x",pady=(0,10))
        query=tk.StringVar()
        tk.Entry(controls,textvariable=query,font=(FONT,10),width=40).pack(side="left",ipady=7)
        frame,t=self.tree(self.area,("trip","route","direction","headsign","sequence","count","start","end"),
            ("TRIP ID","ROUTE ID","DIRECTION","HEADSIGN","STOP SEQUENCE","STOP COUNT","START","END"))
        frame.pack(fill="both",expand=True)
        def refresh(*_):
            for item in t.get_children():t.delete(item)
            term=query.get().casefold()
            for trip in self.db.get_trip_summaries(1000000):
                if term and term not in " ".join(str(v) for v in trip.values()).casefold():continue
                t.insert("","end",values=(trip["trip_id"],trip["route_id"],trip["direction"],
                    trip["headsign"],trip.get("stops",""),trip["stop_count"],trip["start"],trip["end"]))
        query.trace_add("write",refresh); refresh()

    def fleet_page(self):
        self.heading("Bus and taxi network","60 simulated buses and 10 simulated taxis are distributed across imported GTFS route directions.")
        grid=tk.Frame(self.area,bg=P["bg"]); grid.pack(fill="x")
        for i,v in enumerate(self.db.get_vehicles()):
            card=self.panel(grid); card.grid(row=i//2,column=i%2,sticky="nsew",padx=6,pady=6)
            is_bus=v.get("type")=="bus"
            tk.Label(card,text="● {}  ·  SIMULATED".format("BUS" if is_bus else "TAXI"),
                     bg="white",fg="#D34C4C" if is_bus else "#B18A00",font=(FONT,8,"bold")).pack(anchor="w",padx=15,pady=(14,5))
            tk.Label(card,text=v["name"],bg="white",fg=P["ink"],font=(FONT,15,"bold")).pack(anchor="w",padx=15)
            availability=("Deactivated" if not v.get("active",True)
                          else v.get("service_status","In service"))
            tk.Label(card,text="Route: "+(v.get("route") or "Not assigned"),bg="white",fg=P["muted"],font=(FONT,9)).pack(anchor="w",padx=15,pady=(3,2))
            tk.Label(card,text="Availability: "+availability,bg="white",
                     fg="#8A96A6" if availability!="In service" else P["teal"],
                     font=(FONT,8,"bold")).pack(anchor="w",padx=15,pady=(0,12))
            grid.grid_columnconfigure(i%2,weight=1)
        tk.Label(self.area,text="Red dots represent buses; yellow dots represent taxis. All positions are simulated, not live GPS.",bg=P["bg"],fg=P["amber"],font=(FONT,9,"bold")).pack(anchor="w",pady=12)
    def fares_page(self):
        self.heading("Fare guide","Show fare estimates for routes currently assigned to at least one simulated taxi.")
        query=tk.StringVar()
        tk.Entry(self.area,textvariable=query,font=(FONT,10),width=48).pack(anchor="w",ipady=7,pady=(0,12))
        results=tk.Frame(self.area,bg=P["bg"]);results.pack(fill="both",expand=True)
        def refresh(*_):
            for widget in results.winfo_children():widget.destroy()
            assigned={v["route"] for v in self.db.get_vehicles()}
            served=[route for route in self.db.get_routes() if route["name"] in assigned]
            term=query.get().casefold()
            matches=[route for route in served if term in " ".join([route["name"],route["code"]]+route["stops"]).casefold()]
            if not matches:
                tk.Label(results,text="No served routes match your search." if served else
                    "No routes are currently assigned to a taxi. Assign a taxi to a route in the Admin workspace.",
                    bg=P["bg"],fg=P["muted"],font=(FONT,10),wraplength=700,justify="left").pack(anchor="w",pady=12)
                return
            for route in matches:
                card=self.panel(results);card.pack(fill="x",pady=4)
                tk.Label(card,text=(route["code"]+"  ·  " if route["code"] else "")+route["name"],
                         bg="white",fg=P["ink"],font=(FONT,10,"bold")).pack(side="left",padx=15,pady=13)
                tk.Label(card,text="{:.2f} ETB · ESTIMATE".format(route["fare"]),
                         bg="white",fg=P["teal"],font=(FONT,10,"bold")).pack(side="right",padx=15)
                tk.Label(card,text="Taxi assigned · "+str(len([v for v in self.db.get_vehicles() if v["route"]==route["name"]]))+" taxi(es)",
                         bg="white",fg=P["muted"],font=(FONT,8)).pack(anchor="w",padx=15,pady=(0,10))
        query.trace_add("write",refresh);refresh()

    def assistant_page(self):
        self.heading("Journey assistant","Ask about journeys, routes, stops, fares and EthioMove. Admin tools require administrator access.")
        p=self.panel(self.area,"Chat with EthioMove");p.pack(fill="both",expand=True)
        history_bar=ctk.CTkFrame(p,fg_color="transparent");history_bar.pack(fill="x",padx=12,pady=(8,0))
        ctk.CTkButton(history_bar,text=self.tr("Clear conversation"),width=140,fg_color=P["bg"],text_color=P["ink"],
                      command=self._clear_ai_conversation).pack(side="right")
        self.chat=tk.Text(p,wrap="word",state="disabled",font=(FONT,10),bg="#FAFCFE",bd=0,padx=15,pady=12);self.chat.pack(fill="both",expand=True,padx=10,pady=10)
        for item in self.ai_agent.history():
            self.add_chat("YOU" if item["role"]=="user" else "ETHIOMOVE",item["content"])
        row=tk.Frame(p,bg="white");row.pack(fill="x",padx=12,pady=(0,12));self.entry=tk.Entry(row,font=(FONT,10));self.entry.pack(side="left",fill="x",expand=True,ipady=9,padx=(0,8));self.entry.bind("<Return>",lambda e:self.reply())
        self.ai_send_button=ctk.CTkButton(row,text=self.tr("Send"),command=self.reply,width=85);self.ai_send_button.pack(side="right")
        display_name=self.user.get("full_name") or self.user.get("username") or "there"
        greeting=((f"Welcome back, {display_name}! I’m your EthioMove Administration Assistant. "
                    "I can review routes, stops, vehicle records, assignments and network statistics. "
                    "I have read-only access and cannot change records.") if self.user.get("role")=="admin"
                  else (f"Welcome to EthioMove, {display_name}! I can help you explore routes and stops, "
                        "understand estimated fares, and use Plan a trip. Vehicle positions are simulated, not live GPS."))
        if not self.ai_agent.history(): self.add_chat("EthioMove",greeting)

    def add_chat(self,who,msg):
        self.chat.configure(state="normal");self.chat.insert("end",who+"\n"+msg+"\n\n");self.chat.configure(state="disabled");self.chat.see("end")
    def reply(self):
        q=self.entry.get().strip()
        if not q or getattr(self,"ai_busy",False): return
        self.entry.delete(0,'end'); self.add_chat('YOU',q)
        self.ai_busy=True
        if getattr(self,"ai_send_button",None): self.ai_send_button.configure(state="disabled",text="...")
        threading.Thread(target=self._run_agent,args=(q,"page"),daemon=True).start()

    def _clear_ai_conversation(self):
        if messagebox.askyesno(self.tr("Clear conversation"),self.tr("Delete messages in this conversation?")):
            self.ai_agent.clear_history()
            if getattr(self,"chat",None) and self.chat.winfo_exists():
                self.chat.configure(state="normal"); self.chat.delete("1.0","end"); self.chat.configure(state="disabled")

    def analytics_page(self):
        self.heading("Network analytics", "Statistics from the imported GTFS network and 70-vehicle simulation.")
        data = self.analytics.snapshot(self.sim.vehicles)

        cards = tk.Frame(self.area, bg=P["bg"])
        cards.pack(fill="x", pady=(0, 15))
        metrics = [
            ("BUS ROUTES", data["route_count"], P["blue"]),
            ("NETWORK STOPS", data["stop_count"], P["teal"]),
            ("BUSES", sum(1 for v in self.sim.vehicles if v["type"]=="bus"), "#D34C4C"),
            ("TAXIS", sum(1 for v in self.sim.vehicles if v["type"]=="taxi"), "#8065C7"),
            ("AVERAGE ESTIMATED FARE", f'{data["average_fare"]:.2f} ETB', P["amber"]),
        ]
        for i, (label, value, color) in enumerate(metrics):
            card = tk.Frame(cards, bg="white", highlightthickness=1,
                            highlightbackground=P["line"], padx=15, pady=13)
            tk.Label(card, text=label, bg="white", fg=P["muted"],
                     font=(FONT, 8, "bold")).pack(anchor="w")
            tk.Label(card, text=str(value), bg="white", fg=color,
                     font=(FONT, 18, "bold")).pack(anchor="w", pady=6)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 10))
            cards.grid_columnconfigure(i, weight=1)

        lower = tk.Frame(self.area, bg=P["bg"])
        lower.pack(fill="both", expand=True)
        occupancy = self.panel(lower, "Bus and taxi simulation",
                               "60 buses and 10 taxis move along GTFS route geometry; all positions are simulated.")
        occupancy.pack(side="left", fill="both", expand=True, padx=(0, 12))
        tk.Label(occupancy,text="60 buses · 10 taxis",bg="white",fg=P["teal"],
                 font=(FONT,18,"bold")).pack(anchor="w",padx=16,pady=12)
        tk.Label(occupancy,text="Red bus dots and yellow taxi dots move along route geometry in this local demonstration.",
                 bg="white",fg=P["muted"],font=(FONT,9),wraplength=320,justify="left").pack(anchor="w",padx=16,pady=(0,12))

        routes = self.panel(lower, "Route summary",
                            "Routes ordered by estimated journey duration.")
        routes.pack(side="left", fill="both", expand=True)
        for route in data["routes"]:
            tk.Label(routes,
                     text=f'{route["name"]}  ·  {route["minutes"]} min  ·  {route["fare"]:.2f} ETB estimate',
                     bg="white", fg=P["ink"], font=(FONT, 9),
                     anchor="w").pack(fill="x", padx=15, pady=7)

    def admin_workspace(self):
        if self.user.get("role")!="admin":
            messagebox.showerror("Access denied","Administrator access is required.")
            self.show_page("My workspace");return
        self.heading("Administrator workspace","Control the network, review passenger accounts, manage route data and monitor the demo fleet.")
        tabs=ctk.CTkTabview(self.area,fg_color=P["bg"],segmented_button_selected_color=P["blue"],
                           segmented_button_selected_hover_color=P["nav2"],corner_radius=14)
        tabs.pack(fill="both",expand=True)
        for name in ("Overview","Routes","Stops","Taxi assignments","Bus assignments","Passenger accounts","GTFS data"):tabs.add(name)

        overview=tabs.tab("Overview")
        cards=tk.Frame(overview,bg=P["bg"]);cards.pack(fill="x",pady=10)
        values=[("BUS ROUTES",len(self.db.get_routes()),P["blue"]),("NETWORK STOPS",len(self.db.get_stops()),P["teal"]),
                ("GTFS TRIPS",self.db.get_trip_count(),"#8065C7"),("PASSENGER ACCOUNTS",sum(1 for account in list_users() if account["role"]=="user"),P["amber"]),
                ("SIMULATED TAXIS",sum(1 for v in self.db.get_vehicles() if v["type"]=="taxi"),"#D18B25"),
                ("SIMULATED BUSES",sum(1 for v in self.db.get_vehicles() if v["type"]=="bus"),"#D34C4C")]
        for i,(label,value,color) in enumerate(values):
            card=tk.Frame(cards,bg="white",highlightthickness=1,highlightbackground=P["line"],padx=13,pady=12)
            tk.Label(card,text=label,bg="white",fg=P["muted"],font=(FONT,8,"bold")).pack(anchor="w")
            tk.Label(card,text=str(value),bg="white",fg=color,font=(FONT,20,"bold")).pack(anchor="w",pady=5)
            card.grid(row=0,column=i,sticky="nsew",padx=(0,7));cards.grid_columnconfigure(i,weight=1)
        summary=self.panel(overview,"System control centre","Administrator-only tools and current platform status.")
        summary.pack(fill="x",pady=(8,12))
        tk.Label(summary,text="GTFS source data is stored locally. 60 buses and 10 taxis are simulated across imported route directions. Vehicle movement is not live GPS.",
                 bg="white",fg=P["muted"],font=(FONT,10),wraplength=820,justify="left").pack(anchor="w",padx=18,pady=(4,14))

        coverage=self.panel(overview,"Route coverage analysis",
            "A route is covered only when it has at least one active vehicle marked In service.")
        coverage.pack(fill="both",expand=True,pady=(0,12))
        self.coverage_summary_label=tk.Label(coverage,text="",bg="white",fg=P["teal"],
            font=(FONT,9,"bold"),anchor="w")
        self.coverage_summary_label.pack(fill="x",padx=16,pady=(8,5))
        coverage_frame,self.route_coverage_tree=self.tree(coverage,
            ("route","buses","taxis","in_service","out_of_service","deactivated","stops"),
            ("ROUTE","BUSES","TAXIS","IN SERVICE","OUT OF SERVICE","DEACTIVATED","STOPS"))
        self.route_coverage_tree.configure(height=7)
        coverage_frame.pack(fill="both",expand=True,padx=12,pady=(0,12))
        actions=tk.Frame(overview,bg=P["bg"]);actions.pack(fill="x")
        for label,fn in [("＋ Add bus route",self.route_dialog),("＋ Add network stop",self.add_stop),
                         ("Import GTFS data",self.import_gtfs)]:
            ctk.CTkButton(actions,text=label,command=fn,fg_color=P["nav"],hover_color=P["nav2"]).pack(side="left",padx=(0,8))
        recent=self.panel(overview,"Recent passenger accounts","Latest registered accounts. Use the Passenger accounts tab for the full directory.")
        recent.pack(fill="x",pady=(14,0))
        passenger_accounts=[account for account in list_users() if account.get("role")=="user"]
        for account in passenger_accounts[:5]:
            tk.Label(recent,text=f'{account["full_name"]}  ·  @{account["username"]}  ·  {account["created_at"]}',
                     bg="white",fg=P["ink"],font=(FONT,9),anchor="w").pack(fill="x",padx=18,pady=6)
        if not passenger_accounts:
            tk.Label(recent,text="No passenger accounts registered yet.",
                     bg="white",fg=P["muted"],font=(FONT,9),anchor="w").pack(fill="x",padx=18,pady=6)

        route_tab=tabs.tab("Routes")
        bar=tk.Frame(route_tab,bg=P["bg"]);bar.pack(fill="x",pady=(10,8))
        self.admin_route_query=tk.StringVar()
        tk.Entry(bar,textvariable=self.admin_route_query,font=(FONT,9),width=28).pack(side="left",ipady=6,padx=(0,8))
        for label,fn in [("＋ Add route",self.route_dialog),("Edit selected",self.edit_route),("Delete selected",self.delete_route)]:
            ttk.Button(bar,text=label,command=fn).pack(side="left",padx=(0,7))
        f,self.admin_tree=self.tree(route_tab,
            ("name","code","stops","minutes","wait","fare","distance","capacity","source","route_id"),
            ("ROUTE","BUS NO.","COMPLETE STOP SEQUENCE","JOURNEY MIN","WAIT MIN","FARE ETB","DISTANCE KM","CAPACITY","DATA SOURCE","GTFS ROUTE ID"))
        f.pack(fill="both",expand=True)
        for column,width in {"name":190,"code":95,"stops":440,"minutes":105,"wait":90,
                             "fare":105,"distance":110,"capacity":125,"source":135,"route_id":150}.items():
            self.admin_tree.column(column,width=width,minwidth=75,stretch=column=="stops")

        stop_tab=tabs.tab("Stops")
        stopbar=tk.Frame(stop_tab,bg=P["bg"]);stopbar.pack(fill="x",pady=(10,8))
        self.admin_stop_query=tk.StringVar()
        tk.Entry(stopbar,textvariable=self.admin_stop_query,font=(FONT,9),width=28).pack(side="left",ipady=6,padx=(0,8))
        for label,fn in [("＋ Add stop",self.add_stop),("Rename selected",self.rename_stop),("Delete selected",self.delete_stop)]:
            ttk.Button(stopbar,text=label,command=fn).pack(side="left",padx=(0,7))
        stopframe=tk.Frame(stop_tab,bg="white");stopframe.pack(fill="both",expand=True)
        self.stop_list=tk.Listbox(stopframe,height=16,exportselection=False,font=(FONT,10),bd=0,selectbackground=P["blue"])
        self.stop_list.pack(side="left",fill="both",expand=True,padx=12,pady=10)
        self.admin_route_query.trace_add("write",lambda *_:self.refresh_admin())
        self.admin_stop_query.trace_add("write",lambda *_:self.refresh_admin())

        taxis=tabs.tab("Taxi assignments")
        tk.Label(taxis,text="10 simulated taxis are maintained. Select a taxi and assign it to a route.",
                 bg=P["bg"],fg=P["muted"],font=(FONT,9)).pack(anchor="w",pady=(10,8))
        tf,self.taxi_tree=self.tree(taxis,("name","route","status","availability"),("TAXI ID","ASSIGNED ROUTE","STATUS","AVAILABILITY"))
        tf.pack(fill="both",expand=True)
        assign=tk.Frame(taxis,bg=P["bg"]);assign.pack(fill="x",pady=10)
        self.taxi_route_var=tk.StringVar()
        self.taxi_route_combo=ttk.Combobox(assign,textvariable=self.taxi_route_var,state="normal",width=48,
                                           values=[r["name"] for r in self.db.get_routes()])
        self.taxi_route_combo.pack(side="left",padx=(0,8))
        self.taxi_route_combo.bind("<KeyRelease>",lambda event:self._filter_route_combo(event,self.taxi_route_combo))
        ttk.Button(assign,text="Assign selected taxi",command=self.assign_taxi_route).pack(side="left")
        ttk.Button(assign,text="Distribute all taxis evenly",command=lambda:self.distribute_fleet("taxi")).pack(side="left",padx=(8,0))
        ttk.Button(assign,text="Activate / deactivate selected",command=lambda:self.toggle_vehicle_active("taxi")).pack(side="left",padx=(8,0))
        ttk.Button(assign,text="Out of service / restore",command=lambda:self.toggle_vehicle_service_status("taxi")).pack(side="left",padx=(8,0))

        buses=tabs.tab("Bus assignments")
        tk.Label(buses,text="60 simulated buses are maintained. They are distributed across all imported GTFS route directions. Select a bus and assign it to a route.",
                 bg=P["bg"],fg=P["muted"],font=(FONT,9),wraplength=900,justify="left").pack(anchor="w",pady=(10,8))
        bf,self.bus_tree=self.tree(buses,("name","route","status","availability"),("BUS ID","ASSIGNED ROUTE","STATUS","AVAILABILITY"))
        bf.pack(fill="both",expand=True)
        bus_assign=tk.Frame(buses,bg=P["bg"]);bus_assign.pack(fill="x",pady=10)
        self.bus_route_var=tk.StringVar()
        self.bus_route_combo=ttk.Combobox(bus_assign,textvariable=self.bus_route_var,state="normal",width=48,
                                           values=[r["name"] for r in self.db.get_routes()])
        self.bus_route_combo.pack(side="left",padx=(0,8))
        self.bus_route_combo.bind("<KeyRelease>",lambda event:self._filter_route_combo(event,self.bus_route_combo))
        ttk.Button(bus_assign,text="Assign selected bus",command=self.assign_bus_route).pack(side="left")
        ttk.Button(bus_assign,text="Distribute all buses evenly",command=lambda:self.distribute_fleet("bus")).pack(side="left",padx=(8,0))
        ttk.Button(bus_assign,text="Activate / deactivate selected",command=lambda:self.toggle_vehicle_active("bus")).pack(side="left",padx=(8,0))
        ttk.Button(bus_assign,text="Out of service / restore",command=lambda:self.toggle_vehicle_service_status("bus")).pack(side="left",padx=(8,0))

        passengers=tabs.tab("Passenger accounts")
        account_panel=self.panel(passengers,"Registered accounts","Read-only account directory. Passwords and password hashes are never displayed.")
        account_panel.pack(fill="both",expand=True,pady=(10,0))
        account_bar=tk.Frame(account_panel,bg="white");account_bar.pack(fill="x",padx=12,pady=(8,0))
        self.account_query=tk.StringVar()
        tk.Entry(account_bar,textvariable=self.account_query,font=(FONT,9),width=34).pack(side="left",ipady=6)
        ttk.Button(account_bar,text="Refresh accounts",command=self.refresh_account_directory).pack(side="left",padx=8)
        af,self.account_tree=self.tree(account_panel,("username","name","email","phone","role","created"),
            ("USERNAME","FULL NAME","EMAIL","PHONE","ROLE","CREATED"))
        af.pack(fill="both",expand=True,padx=12,pady=8)
        self.account_query.trace_add("write",lambda *_:self.refresh_account_directory())

        gtfs=tabs.tab("GTFS data")
        info=self.panel(gtfs,"GTFS import and data refresh","Import the local bus feed to replace route, stop and timetable records.")
        info.pack(fill="x",pady=(12,10))
        for label,value in [("Bus route records",len(self.db.get_gtfs_route_catalog())),
                            ("GTFS stops",len(self.db.get_stop_catalog())),("Trips",self.db.get_trip_count())]:
            tk.Label(info,text=f"{label}: {value:,}",bg="white",fg=P["ink"],font=(FONT,11,"bold")).pack(anchor="w",padx=18,pady=5)
        ctk.CTkButton(info,text="Import / replace GTFS network",command=self.import_gtfs,fg_color=P["blue"]).pack(anchor="w",padx=18,pady=15)
        tk.Label(gtfs,text="Importing replaces route, stop and timetable data. It recreates 60 simulated buses and 10 simulated taxis.",
                 bg=P["bg"],fg=P["muted"],font=(FONT,9),wraplength=780,justify="left").pack(anchor="w")
        self.refresh_admin()
        self.refresh_account_directory()

    def refresh_account_directory(self):
        if not hasattr(self,"account_tree") or not self.account_tree.winfo_exists():return
        for item in self.account_tree.get_children():self.account_tree.delete(item)
        term=getattr(self,"account_query",tk.StringVar()).get().casefold()
        for account in list_users():
            values=(account["username"],account["full_name"],account["email"],account["phone"],
                    account["role"],account["created_at"])
            if term and term not in " ".join(str(v) for v in values).casefold():continue
            self.account_tree.insert("","end",iid=str(account["id"]),values=values)

    def _filter_route_combo(self,event,combo):
        """Filter route choices as an administrator types a route name or code."""
        term=combo.get().strip().casefold()
        routes=self.db.get_routes()
        matches=[r["name"] for r in routes
                 if not term or term in r["name"].casefold() or term in str(r.get("code","")).casefold()]
        combo.configure(values=matches)

    def assign_taxi_route(self):
        selected=self.taxi_tree.selection() if hasattr(self,"taxi_tree") else ()
        if not selected:
            messagebox.showinfo("Select taxi","Choose a taxi from the table first.");return
        values=self.taxi_tree.item(selected[0],"values")
        taxi_name=values[0];route_name=self.taxi_route_var.get().strip()
        if not route_name:
            messagebox.showinfo("Choose route","Select a route to assign.");return
        try:
            self.db.save_vehicle(taxi_name,taxi_name,route_name,"Simulated","taxi")
            self.sim=VehicleSimulator(self.db.get_vehicles());self.capacity=CapacityDemo(self.sim.vehicles)
            self.refresh_admin()
            messagebox.showinfo("Assignment saved",taxi_name+" is now assigned to "+route_name+".")
        except Exception as exc:messagebox.showerror("Assignment failed",str(exc))
    def assign_bus_route(self):
        selected=self.bus_tree.selection() if hasattr(self,"bus_tree") else ()
        if not selected:
            messagebox.showinfo("Select bus","Choose a bus from the table first.");return
        bus_name=self.bus_tree.item(selected[0],"values")[0]
        route_name=self.bus_route_var.get().strip()
        if not route_name:
            messagebox.showinfo("Choose route","Select a route to assign.");return
        try:
            self.db.save_vehicle(bus_name,bus_name,route_name,"Simulated","bus")
            self.sim=VehicleSimulator(self.db.get_vehicles());self.capacity=CapacityDemo(self.sim.vehicles)
            self.refresh_admin()
            messagebox.showinfo("Assignment saved",bus_name+" is now assigned to "+route_name+".")
        except Exception as exc:messagebox.showerror("Assignment failed",str(exc))
    def toggle_vehicle_active(self, vehicle_type):
        tree = self.taxi_tree if vehicle_type == "taxi" else self.bus_tree
        selected = tree.selection() if tree and tree.winfo_exists() else ()
        if not selected:
            messagebox.showinfo("Select vehicle", "Choose a " + vehicle_type + " from the assignment table first.")
            return
        vehicle_name = tree.item(selected[0], "values")[0]
        record = next((v for v in self.db.get_vehicles() if v["name"] == vehicle_name
                       and v["type"] == vehicle_type), None)
        if not record:
            messagebox.showerror("Vehicle not found", "Refresh the assignment list and try again.")
            return
        new_state = not record.get("active", True)
        label = "active" if new_state else "deactivated"
        if not messagebox.askyesno("Change vehicle availability",
                f"Set {vehicle_name} to {label}? Its route assignment will be kept."):
            return
        try:
            self.db.set_vehicle_active(vehicle_name, new_state)
            self.sim = VehicleSimulator(self.db.get_vehicles())
            self.capacity = CapacityDemo(self.sim.vehicles)
            self.refresh_admin()
            messagebox.showinfo("Availability updated",
                vehicle_name + (" is now active." if new_state else " is now deactivated."))
        except Exception as exc:
            messagebox.showerror("Availability update failed", str(exc))

    def toggle_vehicle_service_status(self, vehicle_type):
        tree=self.taxi_tree if vehicle_type=="taxi" else self.bus_tree
        selected=tree.selection() if tree and tree.winfo_exists() else ()
        if not selected:
            messagebox.showinfo("Select vehicle","Choose a "+vehicle_type+" from the assignment table first.")
            return
        vehicle_name=tree.item(selected[0],"values")[0]
        record=next((v for v in self.db.get_vehicles()
                     if v["name"]==vehicle_name and v["type"]==vehicle_type),None)
        if not record:
            messagebox.showerror("Vehicle not found","Refresh the assignment list and try again.")
            return
        current=str(record.get("service_status","In service")).casefold()
        new_status="In service" if current=="out of service" else "Out of service"
        if not messagebox.askyesno("Change service status",
                f"Set {vehicle_name} to {new_status}?"):
            return
        try:
            self.db.set_vehicle_service_status(vehicle_name,new_status)
            self.sim=VehicleSimulator(self.db.get_vehicles())
            self.capacity=CapacityDemo(self.sim.vehicles)
            self.refresh_admin()
            messagebox.showinfo("Service status updated",vehicle_name+" is now "+new_status+".")
        except Exception as exc:
            messagebox.showerror("Service status update failed",str(exc))

    def distribute_fleet(self, vehicle_type):
        label = "buses" if vehicle_type == "bus" else "taxis"
        if not messagebox.askyesno("Distribute vehicles",
            f"Reassign all {label} across the route network? This replaces their current route assignments."):
            return
        try:
            result = self.db.distribute_vehicles(vehicle_type)
            self.sim = VehicleSimulator(self.db.get_vehicles())
            self.capacity = CapacityDemo(self.sim.vehicles)
            self.refresh_admin()
            messagebox.showinfo("Distribution complete",
                f"Assigned {result['assigned']} {label} across {result['routes_used']} of "
                f"{result['routes_total']} routes.\n"
                f"Covered {result['stop_coverage']} distinct stops.\n"
                "Assignments are balanced as evenly as possible.")
        except Exception as exc:
            messagebox.showerror("Distribution failed", str(exc))

    @staticmethod
    def _vehicle_availability(record):
        if not record.get("active",True):
            return "Deactivated"
        return record.get("service_status","In service")

    def _refresh_route_coverage(self):
        if not hasattr(self,"route_coverage_tree") or not self.route_coverage_tree.winfo_exists():
            return
        report=self.db.get_route_coverage()
        self.coverage_summary_label.configure(text=(
            f"Routes covered: {report['covered_routes']}/{report['route_count']} "
            f"({report['coverage_percent']:.1f}%)  ·  "
            f"Stops on covered routes: {report['covered_stops']}/{report['stop_count']}  ·  "
            f"Uncovered routes: {report['uncovered_routes']}"
        ))
        for item in self.route_coverage_tree.get_children():
            self.route_coverage_tree.delete(item)
        for item in report["routes"]:
            self.route_coverage_tree.insert("","end",values=(
                item["name"],item["buses"],item["taxis"],item["in_service"],
                item["out_of_service"],item["deactivated"],item["stops"]))

    def refresh_admin(self):
        if not hasattr(self,"admin_tree") or not self.admin_tree.winfo_exists():return
        route_term=getattr(self,"admin_route_query",None)
        route_term=route_term.get().casefold() if route_term else ""
        for item in self.admin_tree.get_children():self.admin_tree.delete(item)
        route_catalog=self.db.get_gtfs_route_catalog()
        for route in self.db.get_routes():
            searchable=" ".join([route["name"],route["code"],route["source"]]+route["stops"]).casefold()
            if route_term and route_term not in searchable:continue
            catalog=next((item for item in route_catalog
                          if str(item.get("short_name") or "")==str(route["code"])
                          or str(item.get("long_name") or "")==str(route["name"])),{})
            self.admin_tree.insert("","end",iid=str(route["id"]),values=(route["name"],route["code"] or "—",
                " → ".join(route["stops"]),route["minutes"],route["wait"],
                "{:.2f}".format(route["fare"]),"{:.2f}".format(route["distance_km"]),
                route["capacity"],route["source"] or "Manual / local",catalog.get("route_id","—")))
        if hasattr(self,"stop_list") and self.stop_list.winfo_exists():
            self.stop_list.delete(0,"end")
            stop_term=getattr(self,"admin_stop_query",None)
            stop_term=stop_term.get().casefold() if stop_term else ""
            for stop in self.db.get_stops():
                if not stop_term or stop_term in stop.casefold():self.stop_list.insert("end",stop)
        if hasattr(self,"taxi_tree") and self.taxi_tree.winfo_exists():
            for item in self.taxi_tree.get_children():self.taxi_tree.delete(item)
            for taxi in self.db.get_vehicles():
                if taxi["type"]=="taxi":
                    self.taxi_tree.insert("","end",values=(taxi["name"],taxi["route"],taxi["status"],
                        self._vehicle_availability(taxi)))
            if hasattr(self,"taxi_route_combo"):
                self.taxi_route_combo.configure(values=[r["name"] for r in self.db.get_routes()])
        if hasattr(self,"bus_tree") and self.bus_tree.winfo_exists():
            for item in self.bus_tree.get_children():self.bus_tree.delete(item)
            for bus in self.db.get_vehicles():
                if bus["type"]=="bus":
                    self.bus_tree.insert("","end",values=(bus["name"],bus["route"],bus["status"],
                        self._vehicle_availability(bus)))
            if hasattr(self,"bus_route_combo"):
                self.bus_route_combo.configure(values=[r["name"] for r in self.db.get_routes()])
        self._refresh_route_coverage()

    def route_dialog(self,r=None):
        w=tk.Toplevel(self.root);w.title("Edit route" if r else "Add route");w.configure(bg=P["bg"]);w.transient(self.root);w.grab_set();fields={}
        defaults={"name":r["name"] if r else "","stops":", ".join(r["stops"]) if r else "","minutes":str(r["minutes"]) if r else "30","wait":str(r["wait"]) if r else "5","capacity":r["capacity"] if r else "Moderate","fare":str(r["fare"]) if r else "20"}
        for i,(label,key) in enumerate([("Route name","name"),("Stops (comma separated)","stops"),("Journey minutes","minutes"),("Waiting minutes","wait"),("Passenger level","capacity"),("Estimated fare ETB","fare")]):
            tk.Label(w,text=label,bg=P["bg"],fg=P["ink"],font=(FONT,9,"bold")).grid(row=i,column=0,padx=12,pady=7,sticky="w");e=tk.Entry(w,width=32);e.insert(0,defaults[key]);e.grid(row=i,column=1,padx=12,pady=7);fields[key]=e
        def save():
            try:
                stops=[x.strip() for x in fields["stops"].get().split(",") if x.strip()]
                missing=[x for x in stops if x.casefold() not in [s.casefold() for s in self.db.get_stops()]]
                if missing:raise ValueError("Add these stops first: "+", ".join(missing))
                self.db.save_route(r["id"] if r else None,fields["name"].get(),stops,int(fields["minutes"].get()),int(fields["wait"].get()),fields["capacity"].get(),float(fields["fare"].get()))
                self.sim=VehicleSimulator(self.db.get_vehicles()); self.capacity=CapacityDemo(self.sim.vehicles)
                self.journeys=JourneyEngine(self.db); self.analytics=Analytics(self.db)
                w.destroy();self.refresh_admin()
            except Exception as ex:messagebox.showerror("Cannot save route",str(ex),parent=w)
        ttk.Button(w,text="Save route",command=save).grid(row=6,column=1,padx=12,pady=12,sticky="e")
    def selected_route(self):
        sel=self.admin_tree.selection()
        if not sel:messagebox.showinfo("Select route","Choose a route first.");return None
        return next((r for r in self.db.get_routes() if r["id"]==int(sel[0])),None)
    def edit_route(self):
        r=self.selected_route()
        if r:self.route_dialog(r)
    def delete_route(self):
        r=self.selected_route()
        if r and messagebox.askyesno("Confirm",f'Delete {r["name"]}?'):
            self.db.delete_route(r["id"])
            self.sim=VehicleSimulator(self.db.get_vehicles()); self.capacity=CapacityDemo(self.sim.vehicles)
            self.journeys=JourneyEngine(self.db); self.analytics=Analytics(self.db)
            self.refresh_admin()
    def add_stop(self):
        s=simpledialog.askstring("Add stop","Enter stop name:",parent=self.root)
        if s:
            try:self.db.add_stop(s);self.refresh_admin()
            except Exception as ex:messagebox.showerror("Cannot add stop",str(ex))
    def rename_stop(self):
        selected=self.stop_list.curselection()
        if not selected:
            messagebox.showinfo("Select stop","Choose a stop first."); return
        old=self.stop_list.get(selected[0])
        new=simpledialog.askstring("Rename stop","New name for "+old+":",initialvalue=old,parent=self.root)
        if not new:return
        try:
            self.db.rename_stop(old,new)
            self.refresh_admin()
            self.journeys=JourneyEngine(self.db)
        except Exception as exc:
            messagebox.showerror("Cannot rename stop",str(exc))

    def delete_stop(self):
        sel=self.stop_list.curselection()
        if not sel:messagebox.showinfo("Select stop","Choose a stop first.");return
        s=self.stop_list.get(sel[0])
        if messagebox.askyesno("Confirm",f"Delete {s}?"):
            try:self.db.delete_stop(s);self.refresh_admin()
            except Exception as ex:messagebox.showerror("Cannot delete stop",str(ex))
    def _tick(self):
        if not self.active or not self.root.winfo_exists(): return
        if self.page=="Overview" and hasattr(self,"dashmap") and self.dashmap.winfo_exists():self.draw_map(self.dashmap)
        if self.page=="Live map" and hasattr(self,"addis_map") and self.addis_map.winfo_exists():self.addis_map.refresh_positions()
        self.sim.advance();self.capacity.advance();self.root.after(2500,self._tick)

    def import_gtfs(self):
        if not messagebox.askyesno("Import GTFS 2026","Replace local route, stop and timetable records with the complete local GTFS bus feed? This will recreate 60 simulated buses and 10 simulated taxis."): return
        try:
            result=import_bus_feed(self.db)
            self.sim=VehicleSimulator(self.db.get_vehicles()); self.capacity=CapacityDemo(self.sim.vehicles)
            self.journeys=JourneyEngine(self.db); self.analytics=Analytics(self.db)
            messagebox.showinfo("Import complete",str(result["routes"])+" route directions, "+str(result["stops"])+" stops, "+str(result.get("buses",60))+" simulated buses, "+str(result.get("taxis",10))+" simulated taxis, "+str(result.get("trips",0))+" trips and "+str(result.get("stop_times",0))+" stop-time rows. "+result["attribution"])
            self.show_page("Admin workspace")
        except Exception as ex: messagebox.showerror("GTFS import failed",str(ex))

if __name__ == "__main__":
    from pathlib import Path
    import traceback

    startup_preferences = load_preferences()
    P.update(PALETTES[startup_preferences['theme']])
    FONT = 'Nyala' if startup_preferences['language'] == 'am' else 'Segoe UI'
    ctk.set_appearance_mode(startup_preferences['theme'])
    ctk.set_default_color_theme("blue")

    root = ctk.CTk()
    root.title("EthioMove | Urban Mobility")
    root.geometry("1380x860")
    root.minsize(1100, 720)
    root.configure(fg_color=P["bg"])

    error_file = Path(__file__).resolve().with_name("startup_error.txt")
    startup_log = Path(__file__).resolve().with_name("startup_trace.txt")

    def trace_startup(message):
        try:
            with startup_log.open("a", encoding="utf-8") as log:
                log.write(message + "\n")
        except OSError:
            pass

    def report_startup_error(title, details):
        trace_startup("ERROR: " + title)
        try:
            error_file.write_text(title + "\n\n" + details, encoding="utf-8")
        except OSError:
            pass

    startup_panel = ctk.CTkFrame(root, fg_color=P["bg"], corner_radius=0)
    startup_panel.pack(fill="both", expand=True)

    ctk.CTkLabel(
        startup_panel, text="E", width=64, height=64, corner_radius=18,
        fg_color=P["blue"], text_color="white",
        font=ctk.CTkFont(family=FONT, size=30, weight="bold")
    ).pack(pady=(220, 18))
    ctk.CTkLabel(
        startup_panel, text="EthioMove", text_color=P["ink"],
        font=ctk.CTkFont(family=FONT, size=28, weight="bold")
    ).pack()
    ctk.CTkLabel(
        startup_panel, text="Preparing secure sign-in...",
        text_color=P["muted"], font=ctk.CTkFont(family=FONT, size=12)
    ).pack(pady=(8, 0))

    def show_error_screen(title, details):
        report_startup_error(title, details)
        for widget in root.winfo_children():
            widget.destroy()

        panel = ctk.CTkFrame(root, fg_color=P["white"], corner_radius=18)
        panel.pack(fill="both", expand=True, padx=70, pady=60)
        ctk.CTkLabel(
            panel, text="EthioMove could not start",
            text_color="#B54747",
            font=ctk.CTkFont(family=FONT, size=22, weight="bold")
        ).pack(anchor="w", padx=28, pady=(28, 10))
        ctk.CTkLabel(
            panel,
            text=title + "\n\nDetails saved in:\n" + str(error_file),
            text_color=P["muted"], justify="left",
            font=ctk.CTkFont(family=FONT, size=12)
        ).pack(anchor="w", padx=28, pady=(0, 24))
        ctk.CTkButton(
            panel, text="Close EthioMove", command=root.destroy,
            fg_color=P["nav"], hover_color=P["nav2"]
        ).pack(anchor="w", padx=28, pady=(0, 28))

    def start_application(user):
        try:
            trace_startup("Creating dashboard.")
            startup_panel.destroy()
            app = EthioMoveApp(root, user)
            root.app = app
            trace_startup("Dashboard initialized successfully.")
        except Exception:
            details = traceback.format_exc()
            show_error_screen("Dashboard initialization failed", details)

    def launch_authentication():
        try:
            trace_startup("Checking local accounts.")
            if count_users() == 0:
                if not create_first_admin(root):
                    trace_startup("Initial administrator setup cancelled.")
                    root.destroy()
                    return

            trace_startup("Opening login dialog.")
            user = authenticate(root)
            if not user:
                trace_startup("Login cancelled or no user returned.")
                root.destroy()
                return

            trace_startup("Authentication succeeded.")
            root.after(150, lambda: start_application(user))
        except Exception:
            show_error_screen(
                "Authentication or startup failed",
                traceback.format_exc()
            )

    def handle_callback_exception(exc_type, exc_value, exc_tb):
        details = "".join(
            traceback.format_exception(exc_type, exc_value, exc_tb)
        )
        show_error_screen("Unexpected Tkinter callback error", details)

    root.report_callback_exception = handle_callback_exception

    trace_startup("Application starting.")
    trace_startup("Scheduling authentication.")
    root.after(150, launch_authentication)

    # Enter Tk's main event loop before showing the modal login window.
    trace_startup("Entering Tk main event loop.")
    root.mainloop()
    trace_startup("Application closed.")
