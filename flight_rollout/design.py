from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZONES = {
    "ATL": "America/New_York",
    "ORD": "America/Chicago",
    "DFW": "America/Chicago",
    "DEN": "America/Denver",
    "JFK": "America/New_York",
    "SFO": "America/Los_Angeles",
}
DESTINATIONS = set(ZONES) | {"LAX", "MCO", "SEA"}
SOURCE = "https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_{}.zip"
FEATURES = (
    "carrier",
    "origin",
    "destination",
    "hour",
    "minute",
    "weekday",
    "month",
    "scheduled_minutes",
)
ALERT = 0.35
PROMOTE = -0.001
ROLLBACK = 0.005
MIN_LABELS = 150
