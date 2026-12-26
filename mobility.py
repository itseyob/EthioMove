"""EthioMove planning, simulated capacity, analytics and optional Gemini AI helpers."""
from collections import defaultdict
import heapq
import json
import os
import urllib.request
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
        for route in self.db.get_routes():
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
        return sorted(unique.values(), key=lambda x: (x["minutes"], x["fare"], x["transfers"]))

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
        mentioned = [stop for stop in stops if stop.casefold() in q]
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
        return {
            "platform": "EthioMove Addis Ababa public transport desktop prototype",
            "technology": "Python, CustomTkinter GUI, SQLite database, tkintermapview map, GTFS importer",
            "roles": {
                "passenger": "Can browse routes, plan journeys, search fare estimates, view the map and ask the assistant.",
                "admin": "Can also import GTFS and manage routes, stops and local network data."
            },
            "features": ["Passenger workspace", "GTFS route directory with search and sorting",
                "GTFS trips and stop-time browser", "journey planner with up to two transfers",
                "searchable estimated fare guide", "map with route lines and simulated bus and taxi dots",
                "sixty simulated buses", "ten simulated taxis", "SQLite-backed local accounts",
                "role-restricted admin data management", "floating chatbot", "analytics"],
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
            "taxi_fleet": self.db.get_vehicles()
        }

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

    def answer_api(self, question):
        key = os.environ.get("GROQ_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if not key:
            return None
        model = os.environ.get("GROQ_MODEL", os.environ.get("OPENAI_MODEL", "openai/gpt-oss-20b"))
        base = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        context = self._platform_context(question)
        system = (
            "You are EthioMove's in-app guide and Addis Ababa public transport assistant. "
            "Explain the actual platform accurately, including its Python, CustomTkinter, SQLite and GTFS architecture. "
            "Answer platform help questions as well as route, stop, trip and fare questions. "
            "Use only the local data supplied. Never invent routes, trips, official fares or live vehicle data. "
            "Always describe taxi positions as simulated, never live GPS. Fares are estimates, not official tariffs. "
            "ROUTE ANSWERING RULES: Answer with ONE route only when the user asks for one route or names one route. "
            "Do not list the route catalogue or unrelated routes. The supplied route data has already been filtered "
            "for the question. If no route matches, ask for the route code/name or both origin and destination. "
            "Only provide up to five routes when the user clearly asks to compare options or list routes. "
            "Never respond to a singular route question with every route. Keep answers concise."
        )
        payload = {"model": model, "messages": [
            {"role": "system", "content": system + "\nPLATFORM DATA:\n" + json.dumps(context, ensure_ascii=False)},
            {"role": "user", "content": question}], "temperature": 0.3, "max_tokens": 900}
        req = urllib.request.Request(base + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            return result.get("choices", [{}])[0].get("message", {}).get("content", "").strip() or None
        except Exception:
            return None
