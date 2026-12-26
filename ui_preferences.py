"""Persistent appearance and bilingual UI preferences for EthioMove."""
import json
from pathlib import Path

PREFERENCE_FILE = Path(__file__).resolve().with_name("ethiomove_preferences.json")
DEFAULT_PREFERENCES = {"theme": "light", "language": "en"}

PALETTES = {
    "light": {
        "bg": "#F3F6FA", "white": "#FFFFFF", "nav": "#14263D",
        "nav2": "#213D5B", "ink": "#192D45", "muted": "#738397",
        "line": "#E3EAF2", "blue": "#3478F6", "teal": "#159783",
        "amber": "#D18B25"
    },
    "dark": {
        "bg": "#111827", "white": "#1F2937", "nav": "#0B1220",
        "nav2": "#26364D", "ink": "#E5EDF7", "muted": "#A6B4C5",
        "line": "#344256", "blue": "#4F8DF7", "teal": "#35B69E",
        "amber": "#E5AD4B"
    }
}

# Exact-label translation keeps user-entered names and route data unchanged.
TRANSLATIONS = {
    "WORKSPACE": "የሥራ ቦታ",
    "My workspace": "የእኔ ገጽ",
    "Admin workspace": "የአስተዳዳሪ ገጽ",
    "Overview": "አጠቃላይ እይታ",
    "Live map": "ቀጥታ ካርታ",
    "Plan a trip": "ጉዞ ዕቅድ",
    "Routes": "መስመሮች",
    "Stops": "ማቆሚያዎች",
    "Taxis": "ታክሲዎች",
    "Trips": "ጉዞዎች",
    "Fares": "ታሪፎች",
    "Assistant": "ረዳት",
    "Analytics": "ትንታኔ",
    "← Back": "← ተመለስ",
    "Log out": "ውጣ",
    "English": "English",
    "Amharic": "አማርኛ",
    "Light": "ብርሃን",
    "Dark": "ጨለማ",
    "Appearance": "ገጽታ",
    "Language": "ቋንቋ",
    "Settings": "ቅንብሮች",
    "ADDIS ABABA  /  TRANSPORT NETWORK": "አዲስ አበባ / የትራንስፖርት አውታረ መረብ",
    "ETHIOMOVE NETWORK": "የኢትዮሞቭ አውታረ መረብ",
    "GTFS route and timetable data  ·  Taxi movement is simulated, not live.": "የGTFS መስመርና የጊዜ ሰሌዳ መረጃ · የታክሲ እንቅስቃሴ ማስመሰያ ነው፣ ቀጥታ አይደለም።",
    "Passenger workspace": "የተሳፋሪ ገጽ",
    "Your personal travel dashboard. Plan journeys, save useful routes and manage your account.": "የግል የጉዞ ማዕከልዎ። ጉዞ ያቅዱ፣ ጠቃሚ መስመሮችን ያስቀምጡ እና መለያዎን ያስተዳድሩ።",
    "YOUR ETHIOMOVE ACCOUNT": "የእርስዎ የኢትዮሞቭ መለያ",
    "Plan a trip, keep your favourite routes and review your travel history.": "ጉዞ ያቅዱ፣ ተወዳጅ መስመሮችን ያስቀምጡ እና የጉዞ ታሪክዎን ይመልከቱ።",
    "AVAILABLE BUS ROUTES": "ያሉ የአውቶቡስ መስመሮች",
    "NETWORK STOPS": "የአውታረ መረብ ማቆሚያዎች",
    "SAVED JOURNEYS": "የተቀመጡ ጉዞዎች",
    "FAVORITE ROUTES": "ተወዳጅ መስመሮች",
    "Plan a journey": "ጉዞ ያቅዱ",
    "Choose two stops to find a route.": "መስመር ለማግኘት ሁለት ማቆሚያዎችን ይምረጡ።",
    "FROM": "ከ",
    "TO": "ወደ",
    "Find my journey  →": "ጉዞዬን ፈልግ →",
    "Quick access": "ፈጣን መዳረሻ",
    "Open the main passenger tools.": "ዋና የተሳፋሪ መሳሪያዎችን ይክፈቱ።",
    "Browse bus routes": "የአውቶቡስ መስመሮችን ይመልከቱ",
    "Open live map": "ቀጥታ ካርታን ይክፈቱ",
    "Ask EthioMove AI": "ኢትዮሞቭ AIን ይጠይቁ",
    "Recent journey": "የቅርብ ጊዜ ጉዞ",
    "Your latest saved trip.": "በቅርቡ ያስቀመጡት ጉዞ።",
    "Search routes": "መስመሮችን ፈልግ",
    "Search stops": "ማቆሚያዎችን ፈልግ",
    "Search": "ፈልግ",
    "Refresh": "አድስ",
    "Save": "አስቀምጥ",
    "Cancel": "ሰርዝ",
    "Add": "ጨምር",
    "Edit": "አስተካክል",
    "Delete": "ሰርዝ",
    "Update": "አዘምን",
    "Clear": "አጽዳ",
    "Send": "ላክ",
    "Clear chat": "ውይይቱን አጽዳ",
    "Select route": "መስመር ይምረጡ",
    "Select stop": "ማቆሚያ ይምረጡ",
    "Route name": "የመስመር ስም",
    "Estimated fare ETB": "ግምታዊ ታሪፍ በብር",
    "Journey minutes": "የጉዞ ደቂቃዎች",
    "Waiting minutes": "የመጠበቂያ ደቂቃዎች",
    "Passenger level": "የተሳፋሪ መጠን",
    "Stops (comma separated)": "ማቆሚያዎች (በኮማ ይለዩ)",
    "Taxi assignments": "የታክሲ ምደባ",
    "Bus assignments": "የአውቶቡስ ምደባ",
    "Passenger accounts": "የተሳፋሪ መለያዎች",
    "GTFS data": "የGTFS መረጃ",
    "Import / replace GTFS network": "የGTFS አውታረ መረብ አስገባ / ተካ",
    "Refresh accounts": "መለያዎችን አድስ",
    "Assign selected taxi": "የተመረጠውን ታክሲ መድብ",
    "Assign selected bus": "የተመረጠውን አውቶቡስ መድብ",
    "Route directory": "የመስመር ዝርዝር",
    "Stop directory": "የማቆሚያ ዝርዝር",
    "Journey planner": "የጉዞ ዕቅድ አውጪ",
    "Find journey": "ጉዞ ፈልግ",
    "Origin": "መነሻ",
    "Destination": "መዳረሻ",
    "Compare routes": "መስመሮችን አወዳድር",
    "Estimated fare": "ግምታዊ ታሪፍ",
    "Distance": "ርቀት",
    "Duration": "ቆይታ",
    "Transfers": "ቅያሬዎች",
    "No results found": "ውጤት አልተገኘም",
    "Admin workspace": "የአስተዳዳሪ ገጽ",
    "EthioMove student prototype  •  Python + CustomTkinter + SQLite": "የኢትዮሞቭ የተማሪ ፕሮቶታይፕ • Python + CustomTkinter + SQLite"
}

def load_preferences():
    try:
        data = json.loads(PREFERENCE_FILE.read_text(encoding="utf-8"))
        return {
            "theme": data.get("theme") if data.get("theme") in PALETTES else "light",
            "language": data.get("language") if data.get("language") in ("en", "am") else "en"
        }
    except (OSError, ValueError, TypeError):
        return dict(DEFAULT_PREFERENCES)

def save_preferences(preferences):
    safe = {
        "theme": preferences.get("theme", "light") if preferences.get("theme") in PALETTES else "light",
        "language": preferences.get("language", "en") if preferences.get("language") in ("en", "am") else "en"
    }
    try:
        PREFERENCE_FILE.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass

def translate(value, language):
    if language != "am" or not isinstance(value, str):
        return value
    return TRANSLATIONS.get(value, value)



TRANSLATIONS.update({
    "Choose appearance": "ገጽታ ይምረጡ", "Choose language": "ቋንቋ ይምረጡ",
    "Clear conversation": "ውይይቱን አጽዳ", "Delete messages in this conversation?": "በዚህ ውይይት ያሉ መልዕክቶችን ይሰርዙ?",
    "Passenger workspace": "የተሳፋሪ የሥራ ቦታ", "Journey assistant": "የጉዞ ረዳት",
    "Chat with EthioMove": "ከኢትዮሞቭ ጋር ይወያዩ", "Journey details": "የጉዞ ዝርዝሮች",
    "Find routes": "መስመሮችን ፈልግ", "Find journey": "ጉዞ ፈልግ",
    "Find my journey  →": "ጉዞዬን ፈልግ →", "No journey found between these stops. Try another pair.": "በእነዚህ ማቆሚያዎች መካከል ጉዞ አልተገኘም። ሌላ ጥንድ ይሞክሩ።",
    "Choose valid stops": "ትክክለኛ ማቆሚያዎችን ይምረጡ", "Select a stop": "ማቆሚያ ይምረጡ",
    "Select route": "መስመር ይምረጡ", "No results found": "ውጤት አልተገኘም",
    "Network analytics": "የአውታረ መረብ ትንታኔ", "Journey planner": "የጉዞ ዕቅድ አውጪ",
    "Route directory": "የመስመር ዝርዝር", "Stop directory": "የማቆሚያ ዝርዝር",
    "Taxi assignments": "የታክሲ ምደባ", "Bus assignments": "የአውቶቡስ ምደባ",
    "Passenger accounts": "የተሳፋሪ መለያዎች", "GTFS data": "የGTFS መረጃ",
    "Log out": "ውጣ", "Theme": "ገጽታ", "Language": "ቋንቋ",
    "Send": "ላክ", "Clear chat": "ውይይቱን አጽዳ",
    "Estimated fare": "ግምታዊ ታሪፍ", "Duration": "ቆይታ",
    "Transfers": "ቅያሬዎች", "Origin": "መነሻ", "Destination": "መዳረሻ",
})


TRANSLATIONS.update({
    "Both": "ሁለቱም",
    "Buses only": "አውቶቡሶች ብቻ",
    "Taxis only": "ታክሲዎች ብቻ",
    "Out of service": "ከአገልግሎት ውጭ",
    "In service": "በአገልግሎት ላይ",
    "Out of service / restore": "ከአገልግሎት ውጭ / መልስ",
    "Route coverage analysis": "የመስመር ሽፋን ትንተና",
    "Activate / deactivate selected": "የተመረጠውን አንቃ / አቦዝን",
    "AVAILABILITY": "ሁኔታ",
    "Vehicles": "ተሽከርካሪዎች",
    "Taxis": "ታክሲዎች",
    "Distribute all taxis evenly": "ሁሉንም ታክሲዎች በእኩል አከፋፍል",
    "Distribute all buses evenly": "ሁሉንም አውቶቡሶች በእኩል አከፋፍል",
    "COMPLETE STOP SEQUENCE": "ሙሉ የማቆሚያ ቅደም ተከተል",
    "JOURNEY MIN": "የጉዞ ደቂቃ",
    "WAIT MIN": "የመጠበቂያ ደቂቃ",
    "DISTANCE KM": "ርቀት በኪ.ሜ",
    "CAPACITY": "የተሳፋሪ መጠን",
    "DATA SOURCE": "የመረጃ ምንጭ",
    "GTFS ROUTE ID": "የGTFS መስመር መለያ",
    "No passenger accounts registered yet.": "እስካሁን ምንም የተሳፋሪ መለያ አልተመዘገበም።"
})
