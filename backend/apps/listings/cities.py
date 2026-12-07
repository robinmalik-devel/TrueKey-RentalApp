"""Cities where owners can list today, with a map centre for each.

A listing's pin must fall within MAX_DISTANCE_KM of its city's centre, which
catches pins dropped in the wrong city without needing city boundaries.
"""

MAX_DISTANCE_KM = 60

SUPPORTED_CITIES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
    "Hyderabad": (17.3850, 78.4867),
    "Delhi": (28.6139, 77.2090),
    "Gurugram": (28.4595, 77.0266),
    "Noida": (28.5355, 77.3910),
    "Chennai": (13.0827, 80.2707),
}
