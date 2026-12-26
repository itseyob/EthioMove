# EthioMove
**Smart Public Transportation Planning and Information — desktop and web school-project prototype**

EthioMove includes a Python desktop app and a Flask web app. Both use the Addis Ababa GTFS 2026 feed in `Data/gtfs/` and import all bus route directions, stops, trips and stop-time rows. Exactly 10 taxi markers are simulated; the project does not generate a bus fleet.

## Features
- Redesigned desktop dashboard with a dark navigation rail, clean header, status indicators, and summary cards.
- Addis Ababa geographic street map using OpenStreetMap tiles, with illustrative stop markers, a sample route line and simulated vehicle markers. (The Overview still includes a compact schematic preview.)
- Dedicated passenger workspace with saved journey history, favorite routes and profile management; administrator workspace with route/stop editing, taxi assignments, passenger account directory and GTFS tools.
- Interactive map with full-screen mode, independent Bus / Routes / Taxi layer controls, a simple two-item Bus/Taxi legend and circular dot icons.
- Fare guide limited to routes currently assigned to at least one of the ten taxis.

- Journey planner that searches imported GTFS stop sequences (travel times are estimates).
- Route directory with bus route codes and calculated route distances where GTFS geometry is available.

- Fare information page with distance-based estimated ETB fares (not official operator tariffs).
- Platform-aware offline assistant and optional Groq OpenAI-compatible chat completions integration.
- Separate role-based Passenger Workspace and Administrator Workspace. Passengers get a personal profile, quick journey planning and saved journey history. Administrators get overview metrics, route/stop editing, taxi assignment controls and GTFS import tools.
- SQLite database that saves passenger profiles, saved journeys, route and stop changes, taxi assignments, and GTFS stops, routes, trips and stop-time rows.

## Run the desktop app on Windows
1. Download or clone the repository.
2. Keep all project files in the same folder, including `map_view.py` and `requirements.txt`.
3. Open Command Prompt in that folder.
4. Install the map widget dependency:

```bash
py -m pip install -r requirements.txt
```

5. Start the desktop app:

```bash
py main.py
```

On first launch, create the administrator account. The app stores local account data and transport data in `ethiomove.db`. The Addis Ababa street map needs an internet connection to load OpenStreetMap tiles.

## Project files
- `main.py` — Tkinter interface, pages, journey planner, assistant and admin tools.
- `database.py` — SQLite database and data operations.
- `Data/gtfs/` — source GTFS route, stop, trip, stop-time and shape files. `gtfs_importer.py` — imports all usable bus route directions and the complete bus GTFS timetable, and estimates fares.
- `gps_simulator.py` — simulated vehicle movement.
- `map_view.py` — Tkinter OpenStreetMap view centred on Addis Ababa.
- `requirements.txt` — third-party map widget dependency.

## Web app and Render
The Flask web app is on the `web-version` branch. Follow `README-WEB.md` for local use and `README-RENDER.md` for Render deployment. The web branch uses a persistent disk for SQLite on Render; configure the administrator environment variables and session secret before deployment.

## Important limitations
This is a school-project prototype, not a live transport service. GTFS route names, stop sequences and geometry are imported reference data. Estimated travel times are derived from distance, not official schedules. Fares are estimated from route geometry using distance bands and are not official operator tariffs. Vehicle IDs are simulated and do not identify physical buses. Taxi positions are simulated. The Live Map supports full-screen mode, independent route/bus/taxi layer visibility, a two-item bus/taxi legend, and circular dot icons. It defaults to street imagery and can switch to satellite tiles. Its currently rendered route and stop overlays are illustrative, not a complete GTFS geometry visualization. The assistant works offline with built-in responses. Optional Groq chat-completions mode can be enabled with `GROQ_API_KEY` and `GROQ_MODEL`. The default model is `openai/gpt-oss-20b`; set `GROQ_MODEL` to the exact model ID available to your Groq account. `GROQ_BASE_URL` can override the default OpenAI-compatible endpoint. Keep the key private and never commit it to GitHub. The AI assistant can only be used when an appropriate API key and internet connection are available. The app does not connect to real GPS devices, buses, transport operators, passenger-counting sensors, live traffic, or a real-time public transport feed.

A real deployment would require verified route and fare data, operator permission, authorized GPS/location feeds or hardware, reliable communications, privacy safeguards, and further testing.

## Suggested demonstration
1. Open Dashboard and show the overview.
2. Open Transport Map and observe the moving demo vehicle markers.
3. Use Journey Planner to search between Bole and Piassa.
4. Browse Routes and Fares.
5. Ask the Assistant about available routes.
6. Sign in as a passenger to demonstrate the personal workspace, save a journey and edit the profile. Then sign in as administrator to demonstrate route/stop editing, taxi assignments and GTFS data management.

## Optional AI assistant setup
Copy `.env.example` to `.env` in the same folder as `main.py`, then put your own Groq API key and exact model ID in that local file. `.env` is ignored by Git, so your secret is not committed. The app loads it automatically with `python-dotenv`.

You can also set the variables in Windows Command Prompt for the current terminal session:

```bat
set GROQ_API_KEY=your_private_key
set GROQ_MODEL=openai/gpt-oss-20b
py main.py
```

Never paste your key into source code, screenshots, README files or GitHub. If no key is configured or the API is temporarily unavailable, the built-in offline assistant remains available.

## Upgrade notes
- Journey search treats each route as travelling in the listed stop order. Reverse-direction service is not assumed.
- Transfer, wait, travel-time and fare calculations are estimates derived from sample route values.
- Passenger occupancy changes are random-like local simulation values and are not measured.
- Analytics summarize this prototype's local data; they are not operational transport statistics.
- Taxi records are stored in SQLite and the moving taxi markers are simulated. Taxi markers are yellow dots. Bus markers use red dots if a bus data source is connected in a future version. This build creates exactly ten taxis and no buses.

## GTFS 2026 route import
Sign in using the administrator account created on first launch. Open **Administrator workspace → GTFS data** and choose **Import / replace GTFS network**. The app reads the included local GTFS text files (`routes.txt`, `stops.txt`, `trips.txt`, `stop_times.txt` and `shapes.txt`) and imports every usable bus route direction plus all bus stops, trips and stop-time rows into SQLite. It creates exactly 10 clearly simulated taxi IDs, distributed across the imported routes. This operation replaces existing local route, stop and vehicle records, so confirm the prompt only when you intend to replace them.

Attribution: AddisMap + Digital Transport for Africa (DT4A), GTFS 2026, accessed through Dandii. See [Dandii GTFS 2026](https://github.com/rabira-hierpa/dandii/tree/main/data/gtfs-2026). The upstream GTFS feed may have terms separate from Dandii's software license; review those terms before redistributing the data.
