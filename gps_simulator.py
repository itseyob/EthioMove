"""Simulated taxi movement along GTFS routes. No live GPS feed is connected."""
class VehicleSimulator:
    def __init__(self, vehicle_records=None):
        records = vehicle_records or []
        if not records:
            records = [{"name": f"TAXI-{i+1:02d}", "route": ""} for i in range(10)]
        speeds = (0.00018, 0.00022, 0.00016, 0.00020)
        starts = (0.12, 0.48, 0.82, 0.28)
        self.vehicles = [
            {"name": record["name"], "route": record.get("route", ""),
             "type": record.get("type", "taxi"), "position": starts[i % len(starts)],
             "speed": speeds[i % len(speeds)], "occupancy": 0, "capacity_level": "Taxi"}
            for i, record in enumerate(records)
        ]

    def advance(self):
        for vehicle in self.vehicles:
            vehicle["position"] += vehicle["speed"]
            if vehicle["position"] > 0.94:
                vehicle["position"] = 0.06
