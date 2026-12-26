"""SQLite storage for EthioMove, including the complete imported GTFS timetable."""
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("ethiomove.db")

SEED_STOPS = ["Bole", "Megenagna", "Piassa", "Mexico", "Merkato"]
SEED_ROUTES = [
    ("Bole – Piassa", ["Bole", "Megenagna", "Piassa"], 35, 8, "Moderate", 25),
    ("Bole – Merkato", ["Bole", "Mexico", "Merkato"], 40, 6, "Busy", 30),
    ("Megenagna – Merkato", ["Megenagna", "Piassa", "Mexico", "Merkato"], 32, 10, "Available", 22),
    ("Piassa – Mexico", ["Piassa", "Mexico"], 18, 5, "Moderate", 15),
]

class TransportDB:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        self.initialize()

    def connect(self):
        return sqlite3.connect(self.path)

    def initialize(self):
        with self.connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS stops (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                latitude REAL, longitude REAL, gtfs_stop_id TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS routes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, stops_json TEXT NOT NULL,
                minutes INTEGER NOT NULL, wait_minutes INTEGER NOT NULL, capacity TEXT NOT NULL,
                fare REAL NOT NULL DEFAULT 0, route_code TEXT, distance_km REAL NOT NULL DEFAULT 0,
                source TEXT, shape_json TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
                route_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Simulated',
                vehicle_type TEXT NOT NULL DEFAULT 'taxi')""")
            con.execute("""CREATE TABLE IF NOT EXISTS gtfs_stops (
                stop_id TEXT PRIMARY KEY, stop_name TEXT, latitude REAL, longitude REAL,
                location_type INTEGER, parent_station TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS gtfs_routes (
                route_id TEXT PRIMARY KEY, short_name TEXT, long_name TEXT, route_type INTEGER)""")
            con.execute("""CREATE TABLE IF NOT EXISTS gtfs_trips (
                trip_id TEXT PRIMARY KEY, route_id TEXT NOT NULL, service_id TEXT,
                direction_id TEXT, trip_headsign TEXT, shape_id TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS gtfs_stop_times (
                id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT NOT NULL,
                arrival_time TEXT, departure_time TEXT, stop_id TEXT NOT NULL,
                stop_sequence INTEGER NOT NULL, stop_name TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS passenger_journeys (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
                origin TEXT NOT NULL, destination TEXT NOT NULL, minutes INTEGER NOT NULL,
                fare REAL NOT NULL, route_summary TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            con.execute("""CREATE TABLE IF NOT EXISTS passenger_favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
                route_id INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id,route_id))""")
            for table, additions in {
                "stops": (("latitude","REAL"),("longitude","REAL"),("gtfs_stop_id","TEXT")),
                "routes": (("route_code","TEXT"),("distance_km","REAL NOT NULL DEFAULT 0"),("source","TEXT"),("shape_json","TEXT"))
            }.items():
                existing={row[1] for row in con.execute("PRAGMA table_info("+table+")")}
                for column,kind in additions:
                    if column not in existing:
                        con.execute("ALTER TABLE "+table+" ADD COLUMN "+column+" "+kind)
            vcols={row[1] for row in con.execute("PRAGMA table_info(vehicles)")}
            if "vehicle_type" not in vcols:
                con.execute("ALTER TABLE vehicles ADD COLUMN vehicle_type TEXT NOT NULL DEFAULT 'taxi'")
            if "is_active" not in vcols:
                con.execute("ALTER TABLE vehicles ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")
            if "service_status" not in vcols:
                con.execute("ALTER TABLE vehicles ADD COLUMN service_status TEXT NOT NULL DEFAULT 'In service'")
            if con.execute("SELECT COUNT(*) FROM stops").fetchone()[0] == 0:
                con.executemany("INSERT INTO stops(name) VALUES(?)", [(x,) for x in SEED_STOPS])
            if con.execute("SELECT COUNT(*) FROM routes").fetchone()[0] == 0:
                con.executemany("INSERT INTO routes(name,stops_json,minutes,wait_minutes,capacity,fare) VALUES(?,?,?,?,?,?)",
                    [(n,json.dumps(stops),m,w,c,f) for n,stops,m,w,c,f in SEED_ROUTES])
            self._ensure_default_fleet(con)

    @staticmethod
    def _ensure_default_fleet(con):
        """Add missing demo vehicles without deleting administrator edits."""
        routes=[row[0] for row in con.execute("SELECT name FROM routes ORDER BY name").fetchall()] or ["Unassigned"]
        existing={row[0] for row in con.execute("SELECT name FROM vehicles")}
        additions=[]
        for i in range(10):
            name=f"TAXI-{i+1:02d}"
            if name not in existing:
                additions.append((name,routes[i%len(routes)],"Simulated","taxi"))
        for i in range(60):
            name=f"BUS-{i+1:03d}"
            if name not in existing:
                additions.append((name,routes[i%len(routes)],"Simulated","bus"))
        if additions:
            con.executemany("INSERT INTO vehicles(name,route_name,status,vehicle_type) VALUES(?,?,?,?)",additions)

    def get_stops(self):
        with self.connect() as con:
            return [r[0] for r in con.execute("SELECT name FROM stops ORDER BY name")]

    def add_stop(self, name):
        name=name.strip()
        if not name: raise ValueError("Enter a stop name.")
        with self.connect() as con: con.execute("INSERT INTO stops(name) VALUES(?)",(name,))

    def rename_stop(self, old_name, new_name):
        new_name=new_name.strip()
        if not new_name: raise ValueError("Enter a new stop name.")
        with self.connect() as con:
            exists=con.execute("SELECT 1 FROM stops WHERE name=? COLLATE NOCASE",(new_name,)).fetchone()
            if exists: raise ValueError("A stop with that name already exists.")
            row=con.execute("SELECT id FROM stops WHERE name=? COLLATE NOCASE",(old_name,)).fetchone()
            if not row: raise ValueError("The selected stop no longer exists.")
            routes=con.execute("SELECT id,stops_json FROM routes").fetchall()
            for route_id,raw in routes:
                names=json.loads(raw)
                changed=[new_name if x.casefold()==old_name.casefold() else x for x in names]
                if changed!=names:
                    con.execute("UPDATE routes SET stops_json=? WHERE id=?",(json.dumps(changed,ensure_ascii=False),route_id))
            con.execute("UPDATE stops SET name=? WHERE id=?",(new_name,row[0]))
            con.execute("UPDATE gtfs_stops SET stop_name=? WHERE stop_name=?",(new_name,old_name))
            con.execute("UPDATE gtfs_stop_times SET stop_name=? WHERE stop_name=?",(new_name,old_name))

    def delete_stop(self, name):
        with self.connect() as con:
            used=con.execute("SELECT COUNT(*) FROM routes WHERE stops_json LIKE ?",('%"'+name.replace('"','')+'"%',)).fetchone()[0]
            if used: raise ValueError("This stop is used by a route. Edit or remove that route first.")
            con.execute("DELETE FROM stops WHERE name=?",(name,))

    def get_routes(self):
        with self.connect() as con:
            rows=con.execute("SELECT id,name,stops_json,minutes,wait_minutes,capacity,fare,route_code,distance_km,source,shape_json FROM routes ORDER BY name").fetchall()
        return [{"id":r[0],"name":r[1],"stops":json.loads(r[2]),"minutes":r[3],"wait":r[4],
                 "capacity":r[5],"fare":r[6],"code":r[7] or "","distance_km":r[8] or 0,
                 "source":r[9] or "","shape":json.loads(r[10]) if r[10] else []} for r in rows]

    def save_route(self, route_id, name, stops, minutes, wait, capacity, fare):
        name=name.strip()
        if not name or len(stops)<2: raise ValueError("A route needs a name and at least two stops.")
        if len(set(stops))!=len(stops): raise ValueError("A route cannot repeat a stop.")
        if minutes<=0 or wait<0 or fare<0: raise ValueError("Journey time must be positive; wait and fare cannot be negative.")
        with self.connect() as con:
            values=(name,json.dumps(stops,ensure_ascii=False),minutes,wait,capacity,fare)
            if route_id:
                previous=con.execute("SELECT name FROM routes WHERE id=?",(route_id,)).fetchone()
                con.execute("UPDATE routes SET name=?,stops_json=?,minutes=?,wait_minutes=?,capacity=?,fare=? WHERE id=?",
                            values + (route_id,))
                if previous and previous[0] != name:
                    con.execute("UPDATE vehicles SET route_name=? WHERE route_name=?",(name,previous[0]))
            else:
                con.execute("INSERT INTO routes(name,stops_json,minutes,wait_minutes,capacity,fare) VALUES(?,?,?,?,?,?)",values)

    def delete_route(self, route_id):
        with self.connect() as con:
            row=con.execute("SELECT name FROM routes WHERE id=?",(route_id,)).fetchone()
            if row:
                remaining=con.execute("SELECT name FROM routes WHERE id<>? ORDER BY name LIMIT 1",(route_id,)).fetchone()
                if remaining:
                    con.execute("UPDATE vehicles SET route_name=? WHERE route_name=?",(remaining[0],row[0]))
                else:
                    con.execute("UPDATE vehicles SET route_name=? WHERE route_name=?",("Unassigned",row[0]))
            con.execute("DELETE FROM routes WHERE id=?",(route_id,))

    def get_vehicles(self):
        with self.connect() as con:
            return [{"name":r[0],"route":r[1],"status":r[2],"type":r[3],
                     "active":bool(r[4]),"service_status":r[5]}
                    for r in con.execute("SELECT name,route_name,status,vehicle_type,is_active,service_status FROM vehicles ORDER BY name")]

    def set_vehicle_service_status(self, name, service_status):
        service_status = str(service_status).strip().casefold()
        allowed = {"in service": "In service", "out of service": "Out of service"}
        if service_status not in allowed:
            raise ValueError("Service status must be In service or Out of service.")
        with self.connect() as con:
            cursor = con.execute("UPDATE vehicles SET service_status=? WHERE name=?",
                                 (allowed[service_status], str(name)))
            if cursor.rowcount == 0:
                raise ValueError("Vehicle not found: " + str(name))
        return allowed[service_status]

    def get_route_coverage(self):
        """Summarize route service using assigned vehicles that are operational."""
        routes = self.get_routes()
        vehicles = self.get_vehicles()
        report = []
        covered_stops = set()
        for route in routes:
            assigned = [v for v in vehicles if str(v.get("route") or "").strip().casefold()
                        == str(route["name"]).strip().casefold()]
            active = [v for v in assigned if v.get("active", True)]
            in_service = [v for v in active
                          if str(v.get("service_status", "In service")).casefold() == "in service"]
            out_of_service = [v for v in active if v not in in_service]
            deactivated = [v for v in assigned if not v.get("active", True)]
            stops = list(route.get("stops") or [])
            if in_service:
                covered_stops.update(str(stop).strip().casefold() for stop in stops if str(stop).strip())
            report.append({
                "name": route["name"],
                "buses": sum(v.get("type") == "bus" for v in in_service),
                "taxis": sum(v.get("type") == "taxi" for v in in_service),
                "in_service": len(in_service),
                "out_of_service": len(out_of_service),
                "deactivated": len(deactivated),
                "stops": len(stops),
                "covered_stops": len(stops) if in_service else 0,
            })
        all_stops = self.get_stops()
        covered_count = sum(1 for stop in all_stops if stop.casefold() in covered_stops)
        covered_routes = sum(1 for item in report if item["in_service"] > 0)
        return {
            "routes": report,
            "route_count": len(report),
            "covered_routes": covered_routes,
            "uncovered_routes": len(report) - covered_routes,
            "stop_count": len(all_stops),
            "covered_stops": covered_count,
            "coverage_percent": round(100 * covered_routes / len(report), 1) if report else 0.0,
        }

    def set_vehicle_active(self, name, active):
        with self.connect() as con:
            cursor = con.execute("UPDATE vehicles SET is_active=? WHERE name=?",
                                 (1 if active else 0, str(name)))
            if cursor.rowcount == 0:
                raise ValueError("Vehicle not found: " + str(name))
        return bool(active)

    def save_vehicle(self, old_name, name, route_name, status="Simulated", vehicle_type="taxi"):
        name=name.strip()
        if not name or not route_name: raise ValueError("Vehicle name and route are required.")
        with self.connect() as con:
            if old_name:
                con.execute("UPDATE vehicles SET name=?,route_name=?,status=?,vehicle_type=? WHERE name=?",
                            (name,route_name,status,vehicle_type,old_name))
            else:
                con.execute("INSERT INTO vehicles(name,route_name,status,vehicle_type) VALUES(?,?,?,?)",
                            (name,route_name,status,vehicle_type))

    def distribute_vehicles(self, vehicle_type):
        """Balance one vehicle class across routes while maximizing stop coverage."""
        vehicle_type = str(vehicle_type).strip().lower()
        if vehicle_type not in ("bus", "taxi"):
            raise ValueError("Vehicle type must be bus or taxi.")
        with self.connect() as con:
            vehicles = con.execute(
                "SELECT name FROM vehicles WHERE vehicle_type=? ORDER BY name",
                (vehicle_type,)
            ).fetchall()
            routes = con.execute(
                "SELECT name,stops_json FROM routes ORDER BY name"
            ).fetchall()
            if not vehicles:
                return {"vehicle_type": vehicle_type, "assigned": 0, "routes_used": 0,
                        "routes_total": len(routes), "stop_coverage": 0}
            if not routes:
                raise ValueError("Create at least one route before distributing vehicles.")

            route_data = []
            for name, raw_stops in routes:
                try:
                    stops = {str(stop).strip().casefold() for stop in json.loads(raw_stops or "[]")
                             if str(stop).strip()}
                except (TypeError, ValueError):
                    stops = set()
                route_data.append({"name": name, "stops": stops})

            # Select routes in descending marginal stop coverage. If there are
            # fewer vehicles than routes, this gives each vehicle the broadest
            # possible coverage rather than choosing routes alphabetically.
            remaining = list(route_data)
            selected = []
            covered = set()
            slots = min(len(vehicles), len(remaining))
            while remaining and len(selected) < slots:
                best = max(remaining, key=lambda item: (
                    len(item["stops"] - covered), len(item["stops"]), item["name"].casefold()
                ))
                selected.append(best)
                covered.update(best["stops"])
                remaining.remove(best)

            # Round-robin assignment keeps the vehicle count per selected route
            # balanced to within one vehicle. The update is atomic.
            counts = {item["name"]: 0 for item in selected}
            for index, (vehicle_name,) in enumerate(vehicles):
                route_name = selected[index % len(selected)]["name"]
                con.execute("UPDATE vehicles SET route_name=? WHERE name=?",
                            (route_name, vehicle_name))
                counts[route_name] += 1

        return {"vehicle_type": vehicle_type, "assigned": len(vehicles),
                "routes_used": len(selected), "routes_total": len(routes),
                "stop_coverage": len(covered), "assignments": counts}

    def delete_vehicle(self, name):
        with self.connect() as con: con.execute("DELETE FROM vehicles WHERE name=?",(name,))

    def save_passenger_journey(self, user_id, origin, destination, minutes, fare, route_summary):
        with self.connect() as con:
            con.execute("INSERT INTO passenger_journeys(user_id,origin,destination,minutes,fare,route_summary) VALUES(?,?,?,?,?,?)",
                        (int(user_id),origin,destination,int(minutes),float(fare),route_summary))

    def get_passenger_journeys(self, user_id, limit=10):
        with self.connect() as con:
            rows=con.execute("SELECT id,origin,destination,minutes,fare,route_summary,created_at FROM passenger_journeys WHERE user_id=? ORDER BY id DESC LIMIT ?",
                             (int(user_id),int(limit))).fetchall()
        return [{"id":r[0],"origin":r[1],"destination":r[2],"minutes":r[3],"fare":r[4],
                 "route_summary":r[5],"created_at":r[6]} for r in rows]

    def delete_passenger_journey(self, user_id, journey_id):
        with self.connect() as con:
            con.execute("DELETE FROM passenger_journeys WHERE id=? AND user_id=?",
                        (int(journey_id),int(user_id)))

    def get_passenger_favorites(self, user_id):
        with self.connect() as con:
            rows=con.execute("""SELECT r.id,r.name,r.route_code,r.distance_km,r.minutes,r.fare
                FROM passenger_favorites f JOIN routes r ON r.id=f.route_id
                WHERE f.user_id=? ORDER BY f.created_at DESC""",(int(user_id),)).fetchall()
        return [{"id":r[0],"name":r[1],"code":r[2] or "","distance_km":r[3] or 0,
                 "minutes":r[4],"fare":r[5]} for r in rows]

    def toggle_passenger_favorite(self, user_id, route_id):
        with self.connect() as con:
            row=con.execute("SELECT id FROM passenger_favorites WHERE user_id=? AND route_id=?",
                            (int(user_id),int(route_id))).fetchone()
            if row:
                con.execute("DELETE FROM passenger_favorites WHERE user_id=? AND route_id=?",
                            (int(user_id),int(route_id)))
                return False
            con.execute("INSERT INTO passenger_favorites(user_id,route_id) VALUES(?,?)",
                        (int(user_id),int(route_id)))
            return True
    def get_gtfs_route_catalog(self):
        with self.connect() as con:
            rows=con.execute("SELECT route_id,short_name,long_name,route_type FROM gtfs_routes ORDER BY short_name,long_name").fetchall()
        return [{"route_id":r[0],"short_name":r[1] or r[0],"long_name":r[2] or "","route_type":r[3]} for r in rows]

    def get_stop_catalog(self):
        with self.connect() as con:
            rows=con.execute("SELECT stop_id,stop_name,latitude,longitude,location_type,parent_station FROM gtfs_stops ORDER BY stop_name").fetchall()
        if rows:
            return [{"stop_id":r[0],"name":r[1] or r[0],"latitude":r[2],"longitude":r[3],
                     "location_type":r[4] or 0,"parent_station":r[5] or ""} for r in rows]
        return [{"stop_id":"","name":name,"latitude":None,"longitude":None,"location_type":0,"parent_station":""}
                for name in self.get_stops()]
    def get_trip_count(self):
        with self.connect() as con: return con.execute("SELECT COUNT(*) FROM gtfs_trips").fetchone()[0]

    def get_trip_summaries(self, limit=1000000):
        with self.connect() as con:
            rows=con.execute("""SELECT t.trip_id,t.route_id,t.direction_id,t.trip_headsign,
                COUNT(st.id),MIN(st.departure_time),MAX(st.arrival_time),
                GROUP_CONCAT(st.stop_name, ' → ')
                FROM gtfs_trips t LEFT JOIN gtfs_stop_times st ON st.trip_id=t.trip_id
                GROUP BY t.trip_id ORDER BY t.route_id,t.trip_id LIMIT ?""",(int(limit),)).fetchall()
        return [{"trip_id":r[0],"route_id":r[1],"direction":r[2] or "","headsign":r[3] or "",
                 "stop_count":r[4],"start":r[5] or "","end":r[6] or "","stops":r[7] or ""} for r in rows]

    def replace_gtfs_network(self, records, stop_details=None, route_details=None, trips=None, stop_times=None):
        """Replace the network with every supplied bus route, stop, trip and stop-time row."""
        stop_details=stop_details or []; route_details=route_details or []
        trips=trips or []; stop_times=stop_times or []
        with self.connect() as con:
            con.execute("DELETE FROM vehicles"); con.execute("DELETE FROM routes"); con.execute("DELETE FROM stops")
            con.execute("DELETE FROM gtfs_stop_times"); con.execute("DELETE FROM gtfs_trips"); con.execute("DELETE FROM gtfs_routes"); con.execute("DELETE FROM gtfs_stops")
            for s in stop_details:
                name=(s.get("name") or s.get("id") or "").strip()
                if name:
                    con.execute("INSERT OR IGNORE INTO stops(name,latitude,longitude,gtfs_stop_id) VALUES(?,?,?,?)",
                        (name,s.get("latitude"),s.get("longitude"),s.get("id")))
                    con.execute("INSERT OR REPLACE INTO gtfs_stops(stop_id,stop_name,latitude,longitude,location_type,parent_station) VALUES(?,?,?,?,?,?)",
                        (s.get("id"),name,s.get("latitude"),s.get("longitude"),
                         int(s.get("location_type") or 0),s.get("parent_station")))
            for stop in stop_details:
                if stop.get("id"):
                    con.execute("INSERT OR REPLACE INTO gtfs_stops(stop_id,stop_name,latitude,longitude,location_type,parent_station) VALUES(?,?,?,?,?,?)",
                        (stop.get("id"),stop.get("name"),stop.get("latitude"),stop.get("longitude"),
                         int(stop.get("location_type") or 0),stop.get("parent_station")))
            for route in route_details:
                con.execute("INSERT OR REPLACE INTO gtfs_routes(route_id,short_name,long_name,route_type) VALUES(?,?,?,?)",
                    (route.get("route_id",""),route.get("route_short_name",""),route.get("route_long_name",""),int(route.get("route_type") or 3)))
            for r in records:
                con.execute("""INSERT INTO routes(name,stops_json,minutes,wait_minutes,capacity,fare,route_code,distance_km,source,shape_json)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (r["name"],json.dumps(r["stops"],ensure_ascii=False),max(5,int(r.get("minutes") or 5)),5,
                     "Unverified",float(r.get("fare",0)),r["code"],float(r.get("distance_km",0)),r.get("source",""),
                     json.dumps(r.get("shape",[]))))
            for trip in trips:
                con.execute("INSERT OR REPLACE INTO gtfs_trips(trip_id,route_id,service_id,direction_id,trip_headsign,shape_id) VALUES(?,?,?,?,?,?)",
                    (trip.get("trip_id"),trip.get("route_id"),trip.get("service_id"),trip.get("direction_id"),
                     trip.get("trip_headsign"),trip.get("shape_id")))
            for item in stop_times:
                con.execute("INSERT INTO gtfs_stop_times(trip_id,arrival_time,departure_time,stop_id,stop_sequence,stop_name) VALUES(?,?,?,?,?,?)",
                    (item.get("trip_id"),item.get("arrival_time"),item.get("departure_time"),item.get("stop_id"),
                     int(item.get("stop_sequence") or 0),item.get("stop_name","")))
            route_names=[r["name"] for r in records] or ["Unassigned"]
            fleet=[(f"TAXI-{i+1:02d}",route_names[i%len(route_names)],"Simulated","taxi") for i in range(10)]
            fleet.extend((f"BUS-{i+1:03d}",route_names[i%len(route_names)],"Simulated","bus") for i in range(60))
            con.executemany("INSERT INTO vehicles(name,route_name,status,vehicle_type) VALUES(?,?,?,?)",fleet)
