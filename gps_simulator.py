"""Simulated bus and taxi movement along imported GTFS routes. No live GPS feed is connected."""
class VehicleSimulator:
    def __init__(self, vehicle_records=None):
        records = vehicle_records if vehicle_records is not None else (
            [{"name": f"TAXI-{i+1:02d}", "route": "", "type": "taxi"} for i in range(10)]
            + [{"name": f"BUS-{i+1:03d}", "route": "", "type": "bus"} for i in range(60)]
        )
        speeds = (0.00018, 0.00022, 0.00016, 0.00020)
        starts = (0.12, 0.48, 0.82, 0.28)
        self.vehicles = []
        for i, record in enumerate(records):
            if not record.get("active", True):
                continue
            kind = record.get("type", "taxi")
            service_status = record.get("service_status", "In service")
            out_of_service = str(service_status).casefold() == "out of service"
            self.vehicles.append({
                "name": record["name"], "route": record.get("route", ""),
                "type": kind, "position": starts[i % len(starts)],
                "speed": 0 if out_of_service else speeds[i % len(speeds)] * (0.72 if kind == "bus" else 1.0),
                "active": True, "service_status": service_status,
                "occupancy": 0, "capacity_level": "Bus" if kind == "bus" else "Taxi",
            })

    def advance(self):
        for vehicle in self.vehicles:
            vehicle["position"] += vehicle["speed"]
            if vehicle["position"] > 0.94:
                vehicle["position"] = 0.06
