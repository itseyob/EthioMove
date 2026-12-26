# EthioMove
**Smart Public Transportation Planning and Information**

EthioMove is a Python desktop school-project prototype for exploring Addis Ababa public-transport routes, stops and trip information. It includes separate passenger and administrator workspaces, a journey planner, an interactive map, and an optional AI assistant.

## Start the desktop application (Windows)

Open Command Prompt in the repository folder and run:

```bat
py -m pip install -r requirements.txt
py main.py
```

On first launch, create the administrator account. The application stores local data in `ethiomove.db`. The map needs an internet connection to load OpenStreetMap tiles.

## Project structure

The Python files are now directly in the repository root. You do not need to open an extra `EthioMove-main` folder.

- `main.py` — application entry point and Tkinter interface.
- `auth.py` — passenger and administrator authentication.
- `database.py` — SQLite storage and data operations.
- `mobility.py` — journey planning, analytics and assistant logic.
- `map_view.py` — interactive Addis Ababa map.
- `gps_simulator.py` — simulated taxi movement.
- `gtfs_importer.py` — imports GTFS route and timetable data.
- `Data/gtfs/` — source GTFS text files.
- `requirements.txt` — Python dependencies.
- `.github/workflows/` — automated project checks.

## Main features

- Passenger workspace with saved journeys, favorite routes and profile management.
- Administrator workspace for routes, stops, taxi assignments, passenger accounts and GTFS tools.
- Map controls for bus, route and taxi layers, full-screen mode and circular vehicle markers.
- Exactly ten simulated taxis. This build does not include a real bus fleet or live GPS tracking.
- Fare guide limited to routes currently assigned to at least one taxi.
- Offline assistant with optional Groq OpenAI-compatible API integration.

## Optional AI assistant

Copy `.env.example` to `.env` in the repository root and add your own API key and model ID. Keep `.env` private; it is ignored by Git. Never commit or share your API key.

## Important limitations

This is a student prototype, not a live transport service. GTFS data is reference data. Travel times and fares are estimates, not official operator information. Taxi locations are simulated and do not represent real vehicles. The map's bus layer is ready for future bus data, but this build creates only ten taxis.

The Flask web version is maintained separately on the `web-version` branch.
