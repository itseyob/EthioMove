"""EthioMove planning, simulated capacity, analytics and optional Gemini AI helpers."""
from collections import defaultdict
import difflib
import re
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

    def _platform_context(self, question="", role="passenger"):
        """Build a small, question-scoped context. Database records stay local unless needed."""
        q = str(question or "").casefold()
        context = {
            "routes": [],
            "platform": "EthioMove Addis Ababa public transport desktop prototype",
            "technology": "Python, CustomTkinter GUI, SQLite database and GTFS reference data",
            "user_role": role,
            "features": [
                "Passenger workspace", "GTFS route and stop directory",
                "Journey planner with up to two transfers", "Estimated fare guide",
                "Map with simulated vehicle locations", "Administrator data-management workspace"
            ],
            "important_limits": [
                "Vehicle movement and locations are simulated, not live GPS.",
                "Fares and journey times are estimates, not official information.",
                "GTFS routes, stops, trips and stop-time rows are imported reference data.",
                "The app has no live traffic or real-time operator vehicle feed."
            ]
        }

        asks_routes = any(word in q for word in (
            "route", "bus", "fare", "price", "cost", "from ", "to ", "journey", "trip"
        ))
        asks_stops = any(word in q for word in ("stop", "station", "from ", "to ", "journey"))
        asks_trips = any(word in q for word in ("trip", "schedule", "timetable", "departure", "headsign"))

        if asks_routes:
            selected = self._relevant_routes(question)
            context["routes"] = [
                {
                    "code": route.get("code", ""),
                    "name": route.get("name", ""),
                    "distance_km": route.get("distance_km", 0),
                    "minutes": route.get("minutes", 0),
                    "fare": route.get("fare", 0),
                    **({"stops": route.get("stops", [])[:12]} if asks_stops else {})
                }
                for route in selected[:5]
            ]

        if asks_stops:
            mentioned = []
            for stop in sorted(self.db.get_stops(), key=len, reverse=True):
                if stop.casefold() in q:
                    mentioned.append(stop)
            context["matching_stops"] = list(dict.fromkeys(mentioned))[:5]

        if asks_trips:
            # Only a tiny sample is fetched for timetable questions; no full timetable upload.
            context["trip_examples"] = self.db.get_trip_summaries(3)

        mentioned_stops = []
        if asks_stops:
            for stop in sorted(self.db.get_stops(), key=len, reverse=True):
                pos = q.find(stop.casefold())
                if pos >= 0:
                    mentioned_stops.append((pos, stop))
            mentioned_stops.sort()
            ordered = []
            for _, stop in mentioned_stops:
                if stop.casefold() not in [item.casefold() for item in ordered]:
                    ordered.append(stop)
            if len(ordered) >= 2:
                origin, destination = ordered[0], ordered[1]
                options = JourneyEngine(self.db).search(origin, destination)
                context["journey_request"] = {"origin": origin, "destination": destination}
                context["journey_options"] = [
                    {"minutes": item["minutes"], "fare": item["fare"],
                     "transfers": item["transfers"], "legs": item["legs"]}
                    for item in options[:5]
                ]

        if role == "admin" and any(word in q for word in (
            "fleet", "vehicle", "bus", "taxi", "assignment", "coverage", "availability"
        )):
            fleet = self.db.get_vehicles()
            active = [vehicle for vehicle in fleet if vehicle.get("active", True)]
            context["fleet_summary"] = {
                "total": len(fleet),
                "active": len(active),
                "deactivated": len(fleet) - len(active),
                "active_buses": sum(vehicle.get("type") == "bus" for vehicle in active),
                "active_taxis": sum(vehicle.get("type") == "taxi" for vehicle in active)
            }

        return context

    def answer_offline(self, question, role="passenger"):
        q = question.casefold()
        role = "admin" if str(role).casefold() == "admin" else "passenger"
        context = self._platform_context(question, role=role)
        routes = context.get("routes", [])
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
            if role == "admin":
                return "Vehicle records are available in the administrator workspace. Ask about vehicle status for local database counts and assignments. Map positions are simulated, not live GPS."
            return "The map can show simulated vehicle positions. These are demonstrations, not live GPS tracking or verified real-time vehicle status."
        if any(k in q for k in ("bus", "route", "number")):
            matches=[r for r in routes if r.get("code", "").casefold() in q or r.get("name", "").casefold() in q
                     or any(stop.casefold() in q for stop in r.get("stops", []))]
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
            stops = self.db.get_stops()
            return "Imported stops ("+str(len(stops))+"): " + ", ".join(stops[:80])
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
        context = self._platform_context(question, role=role)
        system = (
            "You are EthioMove's in-app guide and Addis Ababa public transport assistant. "
            "Explain the actual platform accurately, including its Python, CustomTkinter, SQLite and GTFS architecture. "
            "Act as a journey expert and passenger guide, and as a transport operations analyst for administrators only. "
            "The current user role is supplied in PLATFORM DATA. Never provide administrator-only information or actions to passengers. "
            "For administrators, assess route coverage, active fleet, assignments, service gaps and possible improvements. "
            "Use supplied database facts only; never claim live demand, GPS, traffic or passenger counts. "
            "For passengers, focus on clear journey choices, route guidance, fare estimates and app help. "
            "Use only the limited, question-specific data supplied. Never request or infer access to the full database. "
            "This assistant is READ-ONLY: it cannot create, edit, assign, delete or otherwise change database records. "
            "Never ask for passwords, API keys, passenger records or administrator credentials. "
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
        raw_role = str(self.user.get("role", "user")).casefold()
        self.role = "admin" if raw_role == "admin" else "passenger"
        self.user_id = self.user.get("id")
        self.route_catalogue_page = 0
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

    @staticmethod
    def _normalise_intent(question):
        """Correct common intent-word typos without altering stop or route names."""
        vocabulary = (
            "route", "routes", "vehicle", "vehicles", "passenger", "passengers",
            "assignment", "assignments", "fleet", "analytics", "statistics",
            "stop", "stops", "journey", "trip", "fare", "bus", "taxi",
            "status", "coverage", "available"
        )
        words = re.findall(r"[a-z0-9_-]+|[^a-z0-9_-]+", str(question or "").casefold())
        corrected = []
        for word in words:
            if word.isalpha() and word not in vocabulary:
                matches = difflib.get_close_matches(word, vocabulary, n=1, cutoff=0.68)
                corrected.append(matches[0] if matches else word)
            else:
                corrected.append(word)
        return "".join(corrected)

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

    def _route_catalogue_answer(self, question, language):
        """Show a small page of route codes locally; never send the full catalogue to AI."""
        q = self._normalise_intent(question)
        catalogue_phrases = (
            "show all routes", "list all routes", "all routes", "show routes",
            "list routes", "available routes", "routes available", "route catalogue",
            "route catalog", "any routes", "what routes", "display routes",
            "ሁሉንም መስመሮች", "መስመሮችን አሳይ", "ያሉ መስመሮች"
        )
        next_page = any(phrase in q for phrase in ("next routes", "more routes", "next page"))
        previous_page = any(phrase in q for phrase in ("previous routes", "prev routes", "back routes", "previous page"))
        list_words = any(word in q.split() for word in ("show", "list", "display", "available"))
        catalogue_request = (
            any(phrase in q for phrase in catalogue_phrases)
            or (list_words and "routes" in q.split())
            or next_page or previous_page
        )
        if not catalogue_request:
            return None

        routes = self.db.get_routes()
        if not routes:
            return "There are currently no routes in the local database."
        grouped = {}
        for route in routes:
            code = (route.get("code") or route.get("name") or "Uncoded route").strip()
            grouped.setdefault(code, []).append(route)
        ordered = sorted(grouped.items(), key=lambda item: item[0].casefold())

        if next_page:
            self.route_catalogue_page += 1
        elif previous_page:
            self.route_catalogue_page = max(0, self.route_catalogue_page - 1)
        else:
            self.route_catalogue_page = 0

        page_size = 20
        total_codes = len(ordered)
        total_pages = max(1, (total_codes + page_size - 1) // page_size)
        self.route_catalogue_page = min(self.route_catalogue_page, total_pages - 1)
        start = self.route_catalogue_page * page_size
        page = ordered[start:start + page_size]
        lines = [
            f"Routes {start + 1}-{start + len(page)} of {total_codes} route codes "
            f"(page {self.route_catalogue_page + 1} of {total_pages}):"
        ]
        for code, directions in page:
            lines.append(f"\n{code}")
            for route in sorted(directions, key=lambda item: item.get("name", "").casefold()):
                details = []
                if route.get("distance_km"):
                    details.append(f"{route['distance_km']:.2f} km")
                if route.get("minutes"):
                    details.append(f"{route['minutes']} min")
                if route.get("fare") is not None:
                    details.append(f"{route['fare']:.2f} ETB estimated")
                suffix = " | " + " | ".join(details) if details else ""
                lines.append(f"  • {route.get('name', 'Unnamed direction')}{suffix}")
        if self.route_catalogue_page + 1 < total_pages:
            lines.append("\nSay **next routes** to continue.")
        if self.route_catalogue_page > 0:
            lines.append("Say **previous routes** to go back.")
        lines.append("Fares and journey times are estimates, not official operator information.")
        return "\n".join(lines)

    def _route_answer(self, question, language):
        q = self._normalise_intent(question)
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
        q = self._normalise_intent(question)
        routes, stops, vehicles = self.db.get_routes(), self.db.get_stops(), self.db.get_vehicles()
        active = [v for v in vehicles if v.get("active", True)]
        inactive = [v for v in vehicles if not v.get("active", True)]
        in_service = [v for v in active
                      if str(v.get("service_status", "In service")).casefold() == "in service"]
        out_of_service = [v for v in active if v not in in_service]
        uncovered = sorted({r["name"] for r in routes} -
                           {v.get("route") for v in in_service if v.get("route")})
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
                                      "coverage", "service gap", "assignment", "vehicle status",
                                      "show vehicles", "list vehicles")):
            buses = sum(v.get("type") == "bus" for v in active)
            taxis = sum(v.get("type") == "taxi" for v in active)
            lines = [
                f"Fleet status: {len(vehicles)} total; {len(active)} active; {len(inactive)} deactivated.",
                f"Active service: {len(in_service)} in service and {len(out_of_service)} out of service.",
                f"Active vehicle types: {buses} buses and {taxis} taxis."
            ]
            show_records = any(word in q for word in ("vehicle status", "show vehicles", "list vehicles",
                                                       "active vehicle", "availability"))
            if show_records:
                lines.append("Vehicle records (first 12):")
                for vehicle in vehicles[:12]:
                    active_label = "active" if vehicle.get("active", True) else "deactivated"
                    service = vehicle.get("service_status", "In service")
                    lines.append(
                        f"• {vehicle.get('name', 'Unnamed')} | {vehicle.get('type', 'vehicle')} | "
                        f"route: {vehicle.get('route') or 'Unassigned'} | {active_label} | {service}"
                    )
                if len(vehicles) > 12:
                    lines.append(f"...and {len(vehicles) - 12} more records.")
            lines.append(
                "Routes with no in-service assigned vehicle: " + ", ".join(uncovered[:12])
                if uncovered else "Every route has at least one in-service assigned vehicle."
            )
            lines.append("These are local database records, not live GPS or real-time tracking.")
            if language == "am":
                return (f"የተሽከርካሪ ሁኔታ፦ {len(vehicles)} ጠቅላላ፣ {len(active)} ንቁ፣ "
                        f"{len(inactive)} የቦዘኑ። በአገልግሎት ላይ፦ {len(in_service)}፣ "
                        f"ከአገልግሎት ውጭ፦ {len(out_of_service)}። ይህ የአካባቢ ዳታቤዝ መረጃ ነው፣ ቀጥታ GPS አይደለም።")
            return "\n".join(lines)
        return None

    def answer(self, question, language="en"):
        question = str(question or "").strip()
        if not question:
            return "Please enter a question."
        self._save("user", question)
        q = self._normalise_intent(question)
        # The assistant has no write tools. Explicitly refuse requests to alter records.
        write_requests = (
            "assign bus", "assign taxi", "assignment bus", "assignment taxi",
            "reassign", "change route", "edit route",
            "delete route", "remove route", "add route", "create route",
            "deactivate vehicle", "activate vehicle", "set vehicle",
            "update vehicle", "edit vehicle", "delete vehicle", "add vehicle",
            "modify assignment", "change assignment", "update assignment",
            "change stop", "edit stop", "delete stop", "add stop"
        )
        if any(action in q for action in write_requests):
            answer = ("The EthioMove AI assistant is read-only. It can explain and review transport data, "
                      "but it cannot create, edit, assign, activate, deactivate or delete records. "
                      "Use the authorized administrator controls for permitted changes.")
            self._save("assistant", answer)
            return answer
        self.pending_action = None

        # Passengers cannot access administrator-only fleet, account or network analytics.
        admin_only_topics = (
            "analytics", "statistics", "assignment", "assignments", "fleet status",
            "vehicle status", "service gap", "coverage", "passenger accounts",
            "admin workspace", "manage data", "deactivated vehicle"
        )
        if self.role != "admin" and any(topic in q for topic in admin_only_topics):
            answer = ("That information is available only to administrator accounts. "
                      "As a passenger, you can view public route information, fare estimates "
                      "and simulated vehicle positions on the map.")
            self._save("assistant", answer)
            return answer

        catalogue_answer = self._route_catalogue_answer(question, language)
        if catalogue_answer is not None:
            self._save("assistant", catalogue_answer)
            return catalogue_answer

        # Keep administrator insights local and read-only.
        answer = self._admin_read(question, language)

        # Guide passengers to the dedicated Journey Planner instead of
        # calculating journeys in the assistant or sending them to external AI.
        journey_help_phrases = (
            "how can i get", "how do i get", "how to get from", "directions from",
            "journey from", "trip from", "plan a journey", "plan my journey",
            "find a journey", "find routes from", "route from",
            "እንዴት ልሄድ", "ጉዞ እንዴት"
        )
        if answer is None and (
            len(self._stops_in(question)) >= 2
            or any(phrase in q for phrase in journey_help_phrases)
        ):
            if language == "am":
                answer = ("ጉዞዎን ለማቀድ በEthioMove ምናሌ ውስጥ 'Plan a trip' ይክፈቱ። "
                          "መነሻና መድረሻ ያስገቡ፣ ከዚያ 'Find routes' ይጫኑ። "
                          "የጉዞ አማራጮችን፣ ቅያሬዎችን፣ ጊዜንና ግምታዊ ታሪፍን የJourney Planner ያሳያል።")
            else:
                answer = ("To plan this journey, open **Plan a trip** from the EthioMove navigation menu. "
                          "Enter your starting stop and destination, then select **Find routes**. "
                          "The Journey Planner will show available journey options, transfers, estimated "
                          "travel times and fares using the local transport database.")
        if answer is None:
            answer = self._route_answer(question, language)
        if answer is None:
            api_answer = self.fallback.answer_api(question, language, history=None, role=self.role)
            answer = api_answer
            if not answer:
                answer = self.fallback.answer_offline(question, role=self.role)
            if not api_answer and self.fallback.last_api_error:
                answer += ("\\n\\n[AI connection issue: " + self.fallback.last_api_error[:240] +
                           ". Showing the local/offline answer instead.]")
            if language == "am" and not api_answer and not os.environ.get("GROQ_API_KEY") and not os.environ.get("OPENAI_API_KEY"):
                if self._journey_answer(question, language) is None and self._route_answer(question, language) is None:
                    answer = "ይቅርታ፣ የአማርኛ መልስ ለዚህ ጥያቄ በኦፍላይን ሁኔታ አልተዘጋጀም። የመንገድ እና የታሪፍ ግምቶችን ግን ማቅረብ እችላለሁ።"
        self._save("assistant", answer)
        return answer
