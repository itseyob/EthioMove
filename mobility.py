"""EthioMove planning, simulated capacity, analytics and optional Gemini AI helpers."""
from collections import defaultdict
import heapq
import json
import os
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from itertools import count

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"))
except ImportError:
    pass

class JourneyEngine:
    """Finds direct and one/two-transfer journeys from the local route database."""
    def __init__(self, db):
        self.db = db

    def search(self, origin, destination, max_transfers=2):
        if not origin or not destination or origin == destination:
            return []
        graph = defaultdict(list)
        if hasattr(self.db, "get_vehicles"):
            vehicles = self.db.get_vehicles()
            available_routes = {
                str(v.get("route") or "").strip().casefold()
                for v in vehicles
                if v.get("active", True)
                and str(v.get("service_status", "In service")).casefold() == "in service"
                and str(v.get("route") or "").strip()
            }
            routes = [r for r in self.db.get_routes()
                      if str(r.get("name") or "").strip().casefold() in available_routes]
        else:
            routes = self.db.get_routes()
        for route in routes:
            stops = route["stops"]
            for i, start in enumerate(stops):
                for j in range(i + 1, len(stops)):
                    end = stops[j]
                    span = j - i
                    total = max(1, len(stops) - 1)
                    graph[start].append({
                        "to": end, "route": route,
                        "minutes": max(1, round(route["minutes"] * span / total)),
                        "fare": round(route["fare"] * span / total, 2),
                        "wait": route["wait"] if i == 0 else 3,
                        "capacity": route["capacity"],
                        "stops": stops[i:j + 1],
                    })
        serial = count()
        queue = [(0, 0.0, 0.0, next(serial), origin, [], [origin], set())]
        found = []
        while queue:
            minutes, fare, wait, _, stop, legs, visited, used = heapq.heappop(queue)
            if stop == destination and legs:
                found.append({"minutes": minutes, "fare": fare, "wait": wait,
                              "legs": legs, "transfers": max(0, len(legs)-1),
                              "stops": visited})
                if len(found) >= 12:
                    break
                continue
            if len(legs) > max_transfers:
                continue
            for edge in graph.get(stop, []):
                nxt = edge["to"]
                rid = edge["route"]["id"]
                if nxt in visited or rid in used:
                    continue
                leg = {"route": edge["route"]["name"], "from": stop, "to": nxt,
                       "minutes": edge["minutes"], "fare": edge["fare"],
                       "wait": edge["wait"], "capacity": edge["capacity"],
                       "stops": edge["stops"]}
                heapq.heappush(queue, (minutes + edge["minutes"] + edge["wait"],
                    fare + edge["fare"], wait + edge["wait"], next(serial), nxt, legs + [leg],
                    visited + [nxt], used | {rid}))
        unique = {}
        for item in found:
            key = tuple((x["route"], x["from"], x["to"]) for x in item["legs"])
            unique[key] = item
        return sorted(unique.values(), key=lambda x: (x["transfers"], x["minutes"], x["fare"]))

class CapacityDemo:
    """Clearly simulated passenger occupancy; not sensor-derived."""
    LEVELS = ("Low", "Moderate", "Busy")
    def __init__(self, vehicles):
        self.vehicles = vehicles
        for i, v in enumerate(self.vehicles):
            v.setdefault("occupancy", (28, 56, 82)[i % 3])
            v.setdefault("capacity_level", self.level(v["occupancy"]))
    @staticmethod
    def level(value):
        return "Low" if value < 40 else ("Moderate" if value < 75 else "Busy")
    def advance(self):
        for i, v in enumerate(self.vehicles):
            value = v["occupancy"] + ((1 if int(v["position"] * 1000) % 2 else -1) * (1 + i))
            v["occupancy"] = max(8, min(96, value))
            v["capacity_level"] = self.level(v["occupancy"])

class Analytics:
    def __init__(self, db):
        self.db = db
    def snapshot(self, vehicles):
        routes = self.db.get_routes()
        levels = {x: sum(1 for v in vehicles if v.get("capacity_level") == x)
                  for x in CapacityDemo.LEVELS}
        return {"route_count": len(routes), "stop_count": len(self.db.get_stops()),
                "vehicle_count": len(vehicles), "average_fare":
                    round(sum(r["fare"] for r in routes) / len(routes), 2) if routes else 0,
                "capacity_levels": levels,
                "routes": sorted(routes, key=lambda r: r["minutes"]),
                "busy_routes": sorted(routes, key=lambda r: (r["capacity"] != "Busy", -r["minutes"]))}

class Assistant:
    """Groq/OpenAI-compatible platform assistant with a useful offline fallback."""
    def __init__(self, db):
        self.db = db

    def _relevant_routes(self, question, routes=None):
        """Return only route records relevant to this question; never dump the full network."""
        routes = list(routes if routes is not None else self.db.get_routes())
        q = question.casefold()
        # Prefer an explicitly named route code or route name.
        explicit = [route for route in routes if
                    (route.get("code") and route["code"].casefold() in q) or
                    route["name"].casefold() in q]
        if explicit:
            return explicit[:5] if any(word in q for word in ("compare", "list", "all routes", "show routes")) else explicit[:1]

        # If the user gives an origin and destination, match both in route order.
        stops = self.db.get_stops()
        mentioned = []
        for stop in stops:
            position = q.find(stop.casefold())
            if position >= 0:
                mentioned.append((position, stop))
        mentioned = [name for _, name in sorted(mentioned)]
        if len(mentioned) >= 2:
            origin, destination = mentioned[0], mentioned[1]
            candidates = []
            for route in routes:
                names = [name.casefold() for name in route.get("stops", [])]
                if origin.casefold() in names and destination.casefold() in names:
                    if names.index(origin.casefold()) < names.index(destination.casefold()):
                        candidates.append(route)
            if candidates:
                candidates.sort(key=lambda item: (item.get("minutes", 999999), item.get("fare", 999999)))
                return candidates[:5] if any(word in q for word in ("compare", "options", "routes")) else candidates[:1]
            return []

        if len(mentioned) == 1:
            candidates = [route for route in routes
                          if mentioned[0].casefold() in [s.casefold() for s in route.get("stops", [])]]
            return candidates[:3]

        # General questions get a small sample only, never the entire route catalogue.
        return routes[:3] if any(word in q for word in ("route", "bus", "fare", "transport")) else []

    def _platform_context(self, question=""):
        all_routes = self.db.get_routes()
        relevant_routes = self._relevant_routes(question, all_routes)
        fleet = self.db.get_vehicles()
        active_fleet = [v for v in fleet if v.get("active", True)]
        context = {
            "platform": "EthioMove Addis Ababa public transport desktop prototype",
            "technology": "Python, CustomTkinter GUI, SQLite database, tkintermapview map, GTFS importer",
            "roles": {
                "passenger": "Can browse routes, plan journeys, search fare estimates, view the map and ask the assistant.",
                "admin": "Can also import GTFS and manage routes, stops, vehicle assignments and availability."
            },
            "features": ["Passenger workspace", "GTFS route directory with search and sorting",
                "GTFS trips and stop-time browser", "journey planner with up to two transfers",
                "searchable estimated fare guide", "map with route lines and simulated bus and taxi dots",
                "sixty simulated buses", "ten simulated taxis", "SQLite-backed local accounts",
                "role-restricted admin data management", "floating chatbot", "analytics",
                "administrator vehicle activation and deactivation"],
            "important_limits": [
                "Sixty buses and ten taxis are simulated; they are not a live operator fleet.",
                "Vehicle movement and vehicle locations are simulated, not live GPS.",
                "Fare values are estimates, not official operator tariffs.",
                "Journey times are estimates derived from the imported feed.",
                "GTFS routes, stops, trips and stop-time rows are imported reference data.",
                "The app does not have live traffic, real passenger counts or a live vehicle feed."
            ],
            "routes": relevant_routes,
            "stops": self.db.get_stops(),
            "trips": self.db.get_trip_summaries(500),
            "fleet_summary": {
                "total": len(fleet),
                "active": len(active_fleet),
                "deactivated": len(fleet) - len(active_fleet),
                "active_buses": sum(v.get("type") == "bus" for v in active_fleet),
                "active_taxis": sum(v.get("type") == "taxi" for v in active_fleet),
                "routes_with_active_vehicles": sorted({v.get("route") for v in active_fleet if v.get("route")}),
                "routes_without_active_vehicles": sorted({r["name"] for r in all_routes} -
                    {v.get("route") for v in active_fleet if v.get("route")})
            }
        }
        mentioned = []
        q = question.casefold()
        for stop in sorted(self.db.get_stops(), key=len, reverse=True):
            position = q.find(stop.casefold())
            if position >= 0:
                mentioned.append((position, stop))
        mentioned.sort()
        non_overlapping = []
        for position, stop in mentioned:
            if not any(position < old_pos + len(old_stop) and old_pos < position + len(stop)
                       for old_pos, old_stop in non_overlapping):
                non_overlapping.append((position, stop))
        if len(non_overlapping) >= 2:
            origin, destination = non_overlapping[0][1], non_overlapping[1][1]
            options = JourneyEngine(self.db).search(origin, destination)
            context["journey_request"] = {"origin": origin, "destination": destination}
            context["journey_options"] = [
                {"minutes": x["minutes"], "fare": x["fare"], "transfers": x["transfers"],
                 "legs": x["legs"]} for x in options[:5]
            ]
        return context

    def answer_offline(self, question):
        q = question.casefold()
        context = self._platform_context(question)
        routes = context["routes"]
        if any(k in q for k in ("what is ethiomove", "about ethiomove", "what does this app", "platform")):
            return ("EthioMove is a Python desktop public-transport information prototype for Addis Ababa. "
                    "It uses CustomTkinter for its GUI, SQLite for local data, GTFS for route and timetable information, "
                    "and a map for route visualisation. It includes a journey planner, route and fare search, "
                    "an admin workspace and an AI assistant. Taxi positions are simulated, not live GPS.")
        if any(k in q for k in ("fare", "price", "cost")):
            matches=[r for r in routes if r["code"].casefold() in q or r["name"].casefold() in q]
            rows=matches or routes[:1]
            if not rows:
                return "Tell me the route code/name or the two stops (origin and destination), and I’ll check the matching route."
            return "Estimated fare (not an official tariff):\n" + "\n".join(
                f'{r["code"]} · {r["name"]}: {r["fare"]:.2f} ETB' for r in rows)
        if any(k in q for k in ("taxi", "fleet", "vehicle")):
            return "EthioMove has exactly 10 simulated taxis distributed across imported bus routes. Their yellow map dots move in a local simulation. They are not real-time GPS locations."
        if any(k in q for k in ("bus", "route", "number")):
            matches=[r for r in routes if r["code"].casefold() in q or r["name"].casefold() in q
                     or any(stop.casefold() in q for stop in r["stops"])]
            rows=matches or routes[:3]
            if not rows:
                return "I couldn't identify one matching route. Give me its route code/name, or tell me the starting stop and destination."
            if not any(word in q for word in ("compare", "options", "list routes", "all routes")):
                rows=rows[:1]
            heading = "Matching route:" if len(rows)==1 else "A few matching routes:"
            return heading + "\n" + "\n".join(
                f'{r["code"]} · {r["name"]} | {r["distance_km"]:.1f} km | {r["minutes"]} min | {r["fare"]:.2f} ETB estimate'
                for r in rows)
        if "stop" in q:
            return "Imported stops ("+str(len(context["stops"]))+"): " + ", ".join(context["stops"][:80])
        if "trip" in q or "schedule" in q:
            return f'The local database contains {self.db.get_trip_count()} imported GTFS trips and their stop-time rows. Open the Trips page to search trip IDs, route IDs, headsigns and time ranges.'
        if any(k in q for k in ("login", "account", "register", "password", "admin")):
            return "Passengers can create an account from the sign-in window. The first account created on a fresh database is the administrator. Admin-only data tools are hidden from passenger navigation."
        if any(k in q for k in ("how", "use", "navigate", "page", "feature")):
            return "Use the left navigation to open Overview, Live map, Plan a trip, Routes, Trips, Fares, Assistant or Analytics. Admin accounts also see Manage data. Use Back to return to the previous page and Log out to switch accounts."
        return "I can explain EthioMove, its Python/Tkinter design, accounts, GTFS routes and trips, taxis, fares, journey planning and its limitations. Ask me about a feature or route."

    def answer_api(self, question, language="en", history=None, role="passenger"):
        groq_key = os.environ.get("GROQ_API_KEY")
        openai_key = os.environ.get("OPENAI_API_KEY")
        key = groq_key or openai_key
        self.last_api_error = None
        if not key:
            return None
        if groq_key:
            model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
            base = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        else:
            model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
            base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        context = self._platform_context(question)
        context["user_role"] = role
        q_lower = question.casefold()
        asks_trips = any(word in q_lower for word in ("trip", "schedule", "timetable", "departure", "headsign"))
        asks_stops = any(word in q_lower for word in ("stop", "station", "from ", "to ", "journey", "route"))
        asks_fleet = any(word in q_lower for word in ("fleet", "vehicle", "bus", "taxi", "assignment", "coverage"))
        # Keep the request focused: ordinary questions should not upload the entire GTFS dataset.
        compact_routes = []
        for route in context.get("routes", [])[:5]:
            compact_routes.append({
                key: route[key] for key in ("code", "name", "distance_km", "minutes", "fare")
                if key in route
            } | ({"stops": route.get("stops", [])[:12]} if asks_stops else {}))
        context["routes"] = compact_routes if asks_stops or any(
            word in q_lower for word in ("route", "fare", "bus", "compare")
        ) else []
        context["stops"] = context.get("stops", [])[:30] if asks_stops else []
        context["trips"] = context.get("trips", [])[:5] if asks_trips else []
        if role == "admin" and asks_fleet:
            fleet = self.db.get_vehicles()
            active_fleet = [v for v in fleet if v.get("active", True)]
            context["fleet_summary"] = {
                "total": len(fleet), "active": len(active_fleet),
                "deactivated": len(fleet) - len(active_fleet),
                "active_buses": sum(v.get("type") == "bus" for v in active_fleet),
                "active_taxis": sum(v.get("type") == "taxi" for v in active_fleet),
                "routes_with_active_vehicles": sorted({v.get("route") for v in active_fleet if v.get("route")})
            }
            context["fleet_summary"]["routes_without_active_vehicles"] = sorted(
                {r["name"] for r in self.db.get_routes()} -
                set(context["fleet_summary"]["routes_with_active_vehicles"])
            )
        else:
            context.pop("fleet_summary", None)
        context["admin_capabilities"] = (
            ["Review route coverage, fleet availability, assignment balance and operational gaps. "
             "Separate database facts from estimates and recommendations. Never execute a write action without confirmation."]
            if role == "admin" else []
        )
        system = (
            "You are EthioMove's in-app guide and Addis Ababa public transport assistant. "
            "Explain the actual platform accurately, including its Python, CustomTkinter, SQLite and GTFS architecture. "
            "Act as a journey expert and passenger guide, and as a transport operations analyst for administrators only. "
            "The current user role is supplied in PLATFORM DATA. Never provide administrator-only information or actions to passengers. "
            "For administrators, assess route coverage, active fleet, assignments, service gaps and possible improvements. "
            "Use supplied database facts only; never claim live demand, GPS, traffic or passenger counts. "
            "For passengers, focus on clear journey choices, route guidance, fare estimates and app help. "
            "Use only the local data supplied. Never invent routes, trips, official fares or live vehicle data. "
            "Always describe taxi positions as simulated, never live GPS. Fares are estimates, not official tariffs. "
            "FEATURE ACCURACY RULES: The actual application and the PLATFORM DATA are the authority. "
            "Never invent a page, button, menu, form field, link, dialog, setting or user-interface label. "
            "Never claim that the app can save, export, print, share, bookmark or send something unless that exact capability is explicitly confirmed in PLATFORM DATA. "
            "When explaining how to use a feature, give only steps supported by the supplied platform information. "
            "If the exact button names or steps are not supplied, explain the feature at a general level and say you cannot verify the exact on-screen steps. "
            "Do not assume common app features exist just because they would be useful. "
            "Never claim you opened a page, changed a setting, saved data or performed an action unless an actual application tool confirms it. "
            "Clearly separate features that exist, simulated demonstrations, estimates and features that are not confirmed. "
            "ROUTE ANSWERING RULES: Answer with ONE route only when the user asks for one route or names one route. "
            "Do not list the route catalogue or unrelated routes. The supplied route data has already been filtered "
            "for the question. If no route matches, ask for the route code/name or both origin and destination. "
            "Only provide up to five routes when the user clearly asks to compare options or list routes. "
            "Never respond to a singular route question with every route. Keep answers concise. "
            "If journey_request and journey_options are supplied, use those computed options as the source "
            "of truth. Recommend the option with the fewest transfers, then shortest estimated time, then lowest fare. "
            "Explain each leg in order. Do not invent a route or timetable. "
            + ("Respond in Amharic (አማርኛ), while preserving route and stop names exactly." if language == "am"
               else "Respond in English.")
        )
        messages = [{"role": "system", "content": system + "\\nPLATFORM DATA:\\n" + json.dumps(context, ensure_ascii=False)}]
        for item in (history or [])[-9:-1]:
            role = item.get("role")
            content = str(item.get("content", "")).strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:3000]})
        messages.append({"role": "user", "content": question})
        payload = {"model": model, "messages": messages, "temperature": 0.3, "max_tokens": 900}
        req = urllib.request.Request(base + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + key,
                      "User-Agent": "EthioMove/1.0 (Python)"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            return result.get("choices", [{}])[0].get("message", {}).get("content", "").strip() or None
        except urllib.error.HTTPError as exc:
            # Preserve Groq's structured error body so permission/model problems
            # can be diagnosed instead of showing only "HTTP Error 403".
            try:
                raw_error = exc.read().decode("utf-8", errors="replace")
                details = json.loads(raw_error) if raw_error else {}
                error_info = details.get("error", {}) if isinstance(details, dict) else {}
                message = error_info.get("message") if isinstance(error_info, dict) else None
                error_type = error_info.get("type") if isinstance(error_info, dict) else None
                detail = message or raw_error or str(exc)
                if error_type:
                    detail = f"{error_type}: {detail}"
            except Exception:
                detail = str(exc)
            self.last_api_error = f"HTTP {exc.code}: {detail}"
            return None
        except Exception as exc:
            self.last_api_error = f"{type(exc).__name__}: {exc}"
            return None


class EthioMoveAgent:
    """Role-aware transport agent. Deterministic local tools run before optional AI prose."""
    def __init__(self, db, user):
        import sqlite3
        import uuid
        self.db = db
        self.user = dict(user or {})
        self.role = self.user.get("role", "user")
        self.user_id = self.user.get("id")
        self.journeys = JourneyEngine(db)
        self.fallback = Assistant(db)
        self.pending_action = None
        self._sqlite3 = sqlite3
        with sqlite3.connect(self.db.path) as con:
            con.execute("""CREATE TABLE IF NOT EXISTS ai_messages(
                id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL,
                user_id INTEGER, role TEXT NOT NULL, content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            latest = con.execute("SELECT conversation_id FROM ai_messages WHERE user_id=? ORDER BY id DESC LIMIT 1",
                                 (self.user_id,)).fetchone()
        self.conversation_id = latest[0] if latest else str(uuid.uuid4())

    def _save(self, role, content):
        with self._sqlite3.connect(self.db.path) as con:
            con.execute("INSERT INTO ai_messages(conversation_id,user_id,role,content) VALUES(?,?,?,?)",
                        (self.conversation_id, self.user_id, role, str(content)))

    def history(self, limit=30):
        with self._sqlite3.connect(self.db.path) as con:
            rows = con.execute("""SELECT role,content,created_at FROM ai_messages
                WHERE conversation_id=? AND user_id=? ORDER BY id DESC LIMIT ?""",
                (self.conversation_id, self.user_id, int(limit))).fetchall()
        return [{"role": r[0], "content": r[1], "created_at": r[2]} for r in reversed(rows)]

    def clear_history(self):
        with self._sqlite3.connect(self.db.path) as con:
            con.execute("DELETE FROM ai_messages WHERE conversation_id=? AND user_id=?",
                        (self.conversation_id, self.user_id))
        self.pending_action = None

    def _stops_in(self, question):
        q = question.casefold()
        found = []
        for stop in sorted(self.db.get_stops(), key=len, reverse=True):
            pos = q.find(stop.casefold())
            if pos >= 0:
                found.append((pos, stop))
        found.sort()
        result = []
        for _, name in found:
            if name.casefold() not in [x.casefold() for x in result]:
                result.append(name)
        return result

    def _journey_answer(self, question, language):
        stops = self._stops_in(question)
        if len(stops) < 2:
            return None
        origin, destination = stops[0], stops[1]
        options = self.journeys.search(origin, destination)
        if not options:
            return (f"No matching journey was found from {origin} to {destination}. "
                    "Please check the stop names or try another pair.")
        compare = any(word in question.casefold() for word in
                      ("compare", "options", "alternatives", "all routes", "አወዳድር", "አማራጭ"))
        # Transfers first, then estimated time, then estimated fare.
        options.sort(key=lambda item: (item["transfers"], item["minutes"], item["fare"]))
        shown = options[:5] if compare else options[:3]
        lines = [f"Recommended journey: {origin} → {destination}"]
        for index, item in enumerate(shown, 1):
            title = "Best option" if index == 1 else f"Alternative {index}"
            lines.append(f"\n{title}: {item['minutes']} min including estimated waits · "
                         f"{item['fare']:.2f} ETB estimated · {item['transfers']} transfer(s)")
            for leg in item["legs"]:
                lines.append(f"  • {leg['route']}: {leg['from']} → {leg['to']}")
        lines.append("\nTimes and fares are estimates based on the local route data.")
        answer = "\n".join(lines)
        if language == "am":
            answer = ("የተመከረ ጉዞ፦ " + origin + " → " + destination + "\n" +
                      "\n".join(f"{x['minutes']} ደቂቃ · {x['fare']:.2f} ብር ግምት · "
                                f"{x['transfers']} ቅያሬ" for x in shown) +
                      "\n\nጊዜና ታሪፉ ከአካባቢያዊ መረጃ የተገኙ ግምቶች ናቸው።")
        return answer

    def _route_answer(self, question, language):
        q = question.casefold()
        routes = self.db.get_routes()
        named = [r for r in routes if (r.get("code") and r["code"].casefold() in q)
                 or r["name"].casefold() in q]
        if not named:
            return None
        compare = any(word in q for word in ("compare", "options", "list", "all routes",
                                             "አወዳድር", "አማራጭ", "ዝርዝር"))
        rows = named[:5] if compare else named[:1]
        if language == "am":
            return "\n".join(f"{r['code'] or r['name']} · {r['name']} | {r['minutes']} ደቂቃ | "
                              f"{r['fare']:.2f} ብር ግምት" for r in rows) + "\nግምታዊ መረጃ ነው።"
        return "\n".join(f"{r['code'] or '—'} · {r['name']} | {r['minutes']} min | "
                          f"{r['fare']:.2f} ETB estimate" for r in rows)

    def _admin_read(self, question, language):
        if self.role != "admin":
            return None
        q = question.casefold()
        routes, stops, vehicles = self.db.get_routes(), self.db.get_stops(), self.db.get_vehicles()
        active = [v for v in vehicles if v.get("active", True)]
        inactive = [v for v in vehicles if not v.get("active", True)]
        uncovered = sorted({r["name"] for r in routes} -
                           {v.get("route") for v in active if v.get("route")})
        if any(word in q for word in ("statistics", "analytics", "how many routes", "how many stops",
                                      "ስንት መስመር", "ስንት ማቆሚያ")):
            buses = sum(v.get("type") == "bus" for v in vehicles)
            taxis = sum(v.get("type") == "taxi" for v in vehicles)
            if language == "am":
                return (f"የአስተዳደር ማጠቃለያ፦ {len(routes)} መስመሮች፣ {len(stops)} ማቆሚያዎች፣ "
                        f"{buses} አውቶቡሶች፣ {taxis} ታክሲዎች። ንቁ፦ {len(active)}፣ የተቦዘኑ፦ {len(inactive)}።")
            return (f"Network summary: {len(routes)} routes, {len(stops)} stops, {buses} buses and {taxis} taxis. "
                    f"Active vehicles: {len(active)}; deactivated: {len(inactive)}.")
        if any(word in q for word in ("fleet", "availability", "active vehicle", "deactivated",
                                      "coverage", "service gap", "assignment", "vehicle status")):
            if language == "am":
                return (f"የተሽከርካሪ ሁኔታ፦ {len(active)} ንቁ፣ {len(inactive)} የቦዘኑ። "
                        f"አውቶቡሶች፦ {sum(v.get('type') == 'bus' for v in active)}፣ "
                        f"ታክሲዎች፦ {sum(v.get('type') == 'taxi' for v in active)}። "
                        + ("ንቁ ተሽከርካሪ የሌላቸው መስመሮች፦ " + ", ".join(uncovered[:12]) if uncovered else "ሁሉም መስመሮች ቢያንስ አንድ ንቁ ተሽከርካሪ አላቸው።"))
            return (f"Fleet status: {len(active)} active and {len(inactive)} deactivated vehicles "
                    f"({sum(v.get('type') == 'bus' for v in active)} buses, "
                    f"{sum(v.get('type') == 'taxi' for v in active)} taxis). "
                    + ("Routes with no active assigned vehicle: " + ", ".join(uncovered[:12])
                       if uncovered else "Every route has at least one active assigned vehicle.")
                    + (" More routes may be listed in the admin assignment tables." if len(uncovered) > 12 else ""))
        return None

    def answer(self, question, language="en"):
        question = str(question or "").strip()
        if not question:
            return "Please enter a question."
        self._save("user", question)
        q = question.casefold()
        if self.pending_action:
            if q in ("confirm", "yes", "confirm action", "አረጋግጥ", "አዎ"):
                action = self.pending_action
                self.pending_action = None
                if self.role != "admin":
                    answer = "Access denied. Administrator permission is required."
                else:
                    self.db.save_vehicle(action["vehicle"], action["vehicle"],
                                         action["route"], "Simulated", action["type"])
                    answer = f"Confirmed. {action['vehicle']} is now assigned to {action['route']}."
            elif q in ("cancel", "no", "አቋርጥ", "አይ"):
                self.pending_action = None
                answer = "The proposed change was cancelled."
            else:
                answer = "There is a pending change. Reply 'confirm' to apply it or 'cancel' to discard it."
            self._save("assistant", answer)
            return answer

        if self.role == "admin" and any(x in q for x in ("assign bus", "assign taxi", "መድብ")):
            import re
            match = re.search(r"assign\s+(bus|taxi)\s+([\w-]+)\s+to\s+(.+)", question, re.I)
            if match:
                kind, vehicle, route = match.group(1).lower(), match.group(2).upper(), match.group(3).strip()
                valid_vehicle = any(v["name"].casefold() == vehicle.casefold() and v["type"] == kind
                                    for v in self.db.get_vehicles())
                valid_route = next((r["name"] for r in self.db.get_routes()
                                    if r["name"].casefold() == route.casefold()
                                    or r.get("code", "").casefold() == route.casefold()), None)
                if valid_vehicle and valid_route:
                    self.pending_action = {"type": kind, "vehicle": vehicle, "route": valid_route}
                    answer = (f"Proposed change: assign {vehicle} to {valid_route}. "
                              "Reply 'confirm' to apply it or 'cancel' to discard it.")
                    self._save("assistant", answer)
                    return answer

        answer = self._admin_read(question, language)
        if answer is None:
            api_answer = self.fallback.answer_api(question, language, self.history(limit=10), role=self.role)
            answer = api_answer
            if not answer:
                answer = self._journey_answer(question, language)
            if answer is None:
                answer = self._route_answer(question, language)
            if answer is None:
                answer = self.fallback.answer_offline(question)
            if not api_answer and self.fallback.last_api_error:
                answer += ("\\n\\n[AI connection issue: " + self.fallback.last_api_error[:240] +
                           ". Showing the local/offline answer instead.]")
            if language == "am" and not api_answer and not os.environ.get("GROQ_API_KEY") and not os.environ.get("OPENAI_API_KEY"):
                if self._journey_answer(question, language) is None and self._route_answer(question, language) is None:
                    answer = "ይቅርታ፣ የአማርኛ መልስ ለዚህ ጥያቄ በኦፍላይን ሁኔታ አልተዘጋጀም። የመንገድ እና የታሪፍ ግምቶችን ግን ማቅረብ እችላለሁ።"
        self._save("assistant", answer)
        return answer
