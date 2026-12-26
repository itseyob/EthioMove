"""Road-following Addis Ababa bus map using GTFS route geometry."""
import tkinter as tk

try:
    import tkintermapview
except ImportError as exc:
    raise ImportError(
        "The Addis Ababa map needs tkintermapview. Install it with: "
        "py -m pip install -r requirements.txt"
    ) from exc

class AddisMapView(tk.Frame):
    """Interactive Addis map with independent route, bus and taxi visibility."""
    def __init__(self, parent, database, simulator):
        super().__init__(parent, bg="#F7FAFD")
        from PIL import Image, ImageDraw, ImageTk
        self.database=database
        self.simulator=simulator
        self.route_paths={}
        # Keep every drawn path, including duplicate route keys, so none are orphaned.
        self._drawn_route_paths=[]
        self.route_geometries=[]
        self.vehicle_markers=[]
        self.vehicle_paths=[]
        self.fullscreen=False
        self.vehicle_filter=tk.StringVar(master=self,value="both")
        # These are independent layer switches, not a single radio selection.
        self.route_visibility={"all":tk.BooleanVar(value=True),
                               "active":tk.BooleanVar(value=False)}
        self._dot_icons={}
        for kind,color in (("bus","#E34B4B"),("taxi","#F2C230"),("out_of_service","#8A96A6")):
            icon=Image.new("RGBA",(20,20),(0,0,0,0))
            draw=ImageDraw.Draw(icon)
            draw.ellipse((2,2,18,18),fill=color,outline="#FFFFFF",width=2)
            # tkintermapview expects a Tk PhotoImage with height() and width() methods.
            # A PIL Image exposes height as an integer, which crashes marker creation.
            self._dot_icons[kind]=ImageTk.PhotoImage(icon, master=self)

        self.map_widget=tkintermapview.TkinterMapView(self,corner_radius=8)
        self.map_widget.pack(fill="both",expand=True)
        self.map_widget.set_position(9.022,38.752)
        self.map_widget.set_zoom(12)
        self._zoom_level=12
        self.layer="street"
        self.map_widget.set_tile_server("https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",max_zoom=19)

        self.legend=tk.Frame(self,bg="#FFFFFF",padx=11,pady=7,
                             highlightthickness=1,highlightbackground="#DCE5EF")
        self.legend.place(relx=0.0,rely=1.0,anchor="sw",x=12,y=-12)
        self._legend_item(self.legend,"#E34B4B","Bus")
        self._legend_item(self.legend,"#F2C230","Taxi")
        self._legend_item(self.legend,"#8A96A6","Out of service")

        controls=tk.Frame(self,bg="#FFFFFF",padx=9,pady=7,highlightthickness=1,highlightbackground="#DCE5EF")
        controls.place(relx=1.0,rely=0.0,anchor="ne",x=-12,y=12)
        tk.Label(controls,text="MAP LAYERS",bg="white",fg="#526579",
                 font=("Segoe UI",8,"bold")).pack(anchor="w")
        tk.Label(controls,text="VEHICLE TYPE",bg="white",fg="#526579",
                 font=("Segoe UI",8,"bold")).pack(anchor="w")
        for value,label in (("both","Both"),("buses","Buses only"),("taxis","Taxis only")):
            tk.Radiobutton(controls,text=label,variable=self.vehicle_filter,value=value,
                command=self._apply_visibility,bg="white",activebackground="white",
                fg="#26384D",selectcolor="#EAF1F8",font=("Segoe UI",9)).pack(anchor="w")
        tk.Label(controls,text="ROUTE DISPLAY",bg="white",fg="#526579",
                 font=("Segoe UI",8,"bold")).pack(anchor="w",pady=(7,1))
        tk.Checkbutton(controls,text="All routes",variable=self.route_visibility["all"],
            command=self._apply_visibility,bg="white",activebackground="white",
            fg="#26384D",selectcolor="#EAF1F8",font=("Segoe UI",9)).pack(anchor="w")
        tk.Checkbutton(controls,text="Active routes",variable=self.route_visibility["active"],
            command=self._apply_visibility,bg="white",activebackground="white",
            fg="#26384D",selectcolor="#EAF1F8",font=("Segoe UI",9)).pack(anchor="w")
        # Dedicated zoom controls stay visible over the map, independent of map layers.
        self.zoom_controls=tk.Frame(self,bg="#FFFFFF",padx=5,pady=5,
                                    highlightthickness=1,highlightbackground="#DCE5EF")
        self.zoom_controls.place(relx=1.0,rely=0.55,anchor="e",x=-12,y=0)
        tk.Button(self.zoom_controls,text="+",command=lambda:self._change_zoom(1),
            bg="#FFFFFF",fg="#192D45",activebackground="#EAF1F8",relief="flat",
            font=("Segoe UI",16,"bold"),width=2,pady=1).pack(fill="x")
        tk.Button(self.zoom_controls,text="−",command=lambda:self._change_zoom(-1),
            bg="#FFFFFF",fg="#192D45",activebackground="#EAF1F8",relief="flat",
            font=("Segoe UI",16,"bold"),width=2,pady=1).pack(fill="x")
        self.fullscreen_button=tk.Button(controls,text="⛶ Full screen",command=self.toggle_fullscreen,
            bg="#14263D",fg="white",relief="flat",font=("Segoe UI",9,"bold"),padx=9,pady=6)
        self.fullscreen_button.pack(fill="x",pady=(6,3))
        self.layer_button=tk.Button(controls,text="Satellite view",command=self.toggle_layer,
            bg="#EEF3F8",fg="#192D45",relief="flat",font=("Segoe UI",9,"bold"),padx=9,pady=6)
        self.layer_button.pack(fill="x")
        counts=self._vehicle_counts()
        self.status=tk.Label(self,text=f"GTFS routes · {counts['bus']} buses · {counts['taxi']} taxis · {counts['deactivated']} deactivated · {counts['out_of_service']} out of service · simulated",
            bg="#FFFFFF",fg="#526579",font=("Segoe UI",8),anchor="e",padx=8,pady=4)
        self.status.place(relx=1.0,rely=1.0,anchor="se")
        self.details_panel=tk.Frame(self,bg="#FFFFFF",padx=12,pady=10,
                                    highlightthickness=1,highlightbackground="#DCE5EF")
        details_head=tk.Frame(self.details_panel,bg="#FFFFFF")
        details_head.pack(fill="x")
        tk.Label(details_head,text="VEHICLE DETAILS",bg="#FFFFFF",fg="#526579",
                 font=("Segoe UI",8,"bold")).pack(side="left")
        tk.Button(details_head,text="×",command=self.details_panel.place_forget,
                  bg="#FFFFFF",fg="#526579",relief="flat",font=("Segoe UI",12,"bold")).pack(side="right")
        self.details_text=tk.StringVar(master=self,value="")
        tk.Label(self.details_panel,textvariable=self.details_text,bg="#FFFFFF",fg="#26384D",
                 font=("Segoe UI",9),justify="left",anchor="w",wraplength=230).pack(anchor="w",pady=(7,0))
        self._load_route_geometries()
        self._render_routes()
        self._create_vehicle_markers()
        self.bind_all("<Escape>",self._escape_fullscreen,add="+")

    def _vehicle_counts(self):
        vehicles=self.database.get_vehicles()
        return {"bus":sum(1 for v in vehicles if v.get("type")=="bus"),
                "taxi":sum(1 for v in vehicles if v.get("type","taxi")=="taxi"),
                "deactivated":sum(1 for v in vehicles if not v.get("active",True)),
                "out_of_service":sum(1 for v in vehicles
                    if v.get("active",True) and
                    str(v.get("service_status","In service")).casefold()=="out of service")}

    def _vehicle_is_visible(self, vehicle):
        selected=self.vehicle_filter.get()
        kind=vehicle.get("type","taxi")
        return selected=="both" or (selected=="buses" and kind=="bus") or (selected=="taxis" and kind=="taxi")

    def _show_vehicle_details(self, vehicle):
        kind="Bus" if vehicle.get("type")=="bus" else "Taxi"
        service=vehicle.get("service_status","In service")
        availability="Deactivated" if not vehicle.get("active",True) else service
        self.details_text.set(
            f"{vehicle.get('name','Vehicle')}  ·  {kind}\n"
            f"Assigned route: {vehicle.get('route') or 'Not assigned'}\n"
            f"Availability: {availability}\n"
            f"Position: {float(vehicle.get('position',0))*100:.1f}% along simulated route\n"
            "Location is simulated, not live GPS."
        )
        self.details_panel.place(relx=0.0,rely=0.0,anchor="nw",x=12,y=12)
        self.details_panel.lift()

    def _legend_item(self,parent,color,label):
        row=tk.Frame(parent,bg="white");row.pack(anchor="w",pady=1)
        dot=tk.Canvas(row,width=14,height=14,bg="white",highlightthickness=0)
        dot.pack(side="left",padx=(0,6))
        dot.create_oval(2,2,12,12,fill=color,outline=color)
        tk.Label(row,text=label,bg="white",fg="#26384D",
                 font=("Segoe UI",9,"bold")).pack(side="left")

    def _change_zoom(self, amount):
        try:
            current=int(getattr(self.map_widget,"zoom",self._zoom_level))
            self._zoom_level=max(1,min(19,current+amount))
            self.map_widget.set_zoom(self._zoom_level)
        except Exception:
            self._zoom_level=max(1,min(19,self._zoom_level+amount))
            self.map_widget.set_zoom(self._zoom_level)

    def toggle_fullscreen(self):
        root=self.winfo_toplevel()
        self.fullscreen=not self.fullscreen
        root.attributes("-fullscreen",self.fullscreen)
        self.fullscreen_button.configure(text="Exit full screen" if self.fullscreen else "⛶ Full screen")

    def _escape_fullscreen(self,event=None):
        if self.fullscreen:
            self.fullscreen=False
            self.winfo_toplevel().attributes("-fullscreen",False)
            if self.fullscreen_button.winfo_exists():
                self.fullscreen_button.configure(text="⛶ Full screen")

    def toggle_layer(self):
        if self.layer=="street":
            self.layer="satellite"
            self.map_widget.set_tile_server(
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                max_zoom=19)
            self.layer_button.configure(text="Street view")
        else:
            self.layer="street"
            self.map_widget.set_tile_server("https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",max_zoom=19)
            self.layer_button.configure(text="Satellite view")

    def _clear_route_paths(self):
        """Delete every currently drawn route line from the map canvas."""
        # A dictionary keyed by route can overwrite duplicate keys. Delete from
        # the full list so every line created on the map is removed.
        paths=list(self._drawn_route_paths)
        paths.extend(path for path in self.route_paths.values() if path not in paths)
        for path in paths:
            try:
                path.delete()
            except Exception:
                pass
        self._drawn_route_paths=[]
        self.route_paths={}

    def _load_route_geometries(self):
        self.route_geometries=[]
        for route in self.database.get_routes():
            points=[(float(p[0]),float(p[1])) for p in (route.get("shape") or []) if len(p)>=2]
            if len(points)>=2:
                self.route_geometries.append((route.get("code") or route["name"],points))
        self._clear_route_paths()

    def _active_route_keys(self):
        """Return GTFS route keys with at least one bus or taxi assigned."""
        routes=self.database.get_routes()
        assigned={str(v.get("route","")).strip().casefold()
                  for v in self.simulator.vehicles
                  if str(v.get("route","")).strip()
                  and str(v.get("service_status","In service")).casefold()=="in service"}
        active=set()
        for route in routes:
            code=str(route.get("code") or "").strip().casefold()
            name=str(route.get("name") or "").strip().casefold()
            if code in assigned or name in assigned:
                active.add(route.get("code") or route["name"])
        return active

    def _render_routes(self):
        # Always clear first: this prevents stale route lines remaining visible
        # when the selected filter changes or route visibility is switched off.
        self._clear_route_paths()
        show_all=self.route_visibility["all"].get()
        show_active=self.route_visibility["active"].get()
        # Both switches can be enabled together. The active layer is a subset
        # of all routes, so draw each route only once.
        if not show_all and not show_active:
            return
        active_keys=self._active_route_keys()
        selected=[(key,points) for key,points in self.route_geometries
                  if (show_all or (show_active and key in active_keys))]
        palette=["#3478F6","#159783","#D18B25","#8065C7","#D45B72","#238AAB"]
        for index,(key,points) in enumerate(selected):
            path=self.map_widget.set_path(
                points,color=palette[index%len(palette)],width=3)
            self.route_paths[key]=path
            self._drawn_route_paths.append(path)

    def _path_for_vehicle(self,vehicle):
        key=vehicle.get("route","")
        if key in self.route_paths:
            route=next((r for r in self.database.get_routes() if (r.get("code") or r["name"])==key),None)
            if route:
                return next((points for name,points in self.route_geometries if name==key),[])
        route=next((r for r in self.database.get_routes() if r["name"]==key),None)
        route_key=(route.get("code") or route["name"]) if route else ""
        return next((points for name,points in self.route_geometries if name==route_key),[])

    def _position_for(self,path,fraction):
        if not path:return (9.022,38.752)
        if len(path)==1:return path[0]
        fraction=max(0.0,min(0.9999,float(fraction)))
        lengths=[];total=0.0
        for a,b in zip(path,path[1:]):
            length=((b[0]-a[0])**2+(b[1]-a[1])**2)**0.5
            lengths.append(length);total+=length
        if total<=0:return path[0]
        target=fraction*total;travelled=0.0
        for index,length in enumerate(lengths):
            if travelled+length>=target:
                part=(target-travelled)/length if length else 0.0
                a,b=path[index],path[index+1]
                return (a[0]+(b[0]-a[0])*part,a[1]+(b[1]-a[1])*part)
            travelled+=length
        return path[-1]

    def _clear_vehicle_markers(self):
        for marker in self.vehicle_markers:
            try:marker.delete()
            except Exception:pass
        self.vehicle_markers=[];self.vehicle_paths=[]

    def _create_vehicle_markers(self):
        self._clear_vehicle_markers()
        for vehicle in self.simulator.vehicles:
            kind="taxi" if vehicle.get("type","taxi")=="taxi" else "bus"
            layer="taxis" if kind=="taxi" else "buses"
            if not self._vehicle_is_visible(vehicle):continue
            path=self._path_for_vehicle(vehicle)
            self.vehicle_paths.append(path)
            position=self._position_for(path,vehicle.get("position",0))
            out_of_service=str(vehicle.get("service_status","In service")).casefold()=="out of service"
            icon_key="out_of_service" if out_of_service else kind
            marker=self.map_widget.set_marker(position[0],position[1],text="",
                icon=self._dot_icons[icon_key],icon_anchor="center",
                command=lambda *args,v=vehicle:self._show_vehicle_details(v))
            self.vehicle_markers.append(marker)

    def _apply_visibility(self):
        self._render_routes()
        self._create_vehicle_markers()

    def refresh_positions(self):
        # Rebuild if the user has changed a layer or taxi assignment.
        visible=[v for v in self.simulator.vehicles if self._vehicle_is_visible(v)]
        if len(visible)!=len(self.vehicle_markers):
            self._create_vehicle_markers()
            return
        for marker,vehicle,path in zip(self.vehicle_markers,visible,self.vehicle_paths):
            lat,lon=self._position_for(path,vehicle.get("position",0))
            marker.set_position(lat,lon)
        counts=self._vehicle_counts()
        self.status.configure(text=f"GTFS routes · {counts['bus']} buses · {counts['taxi']} taxis · {counts['deactivated']} deactivated · {counts['out_of_service']} out of service · simulated")
