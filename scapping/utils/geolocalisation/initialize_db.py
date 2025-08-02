# --- CONFIGURATION ---
from api.scapping.utils.geolocalisation.get_localisation import GeoCoder

CSV_PATH = "/Users/marc./PycharmProjects/openWork/api/scapping/utils/ban_adresses_formatees.csv"
DB_PATH = "/Users/marc./PycharmProjects/openWork/api/scapping/utils/ban_adresses.db"

# --- INITIALISATION UNIQUE (ne relit PAS le CSV si DB déjà là) ---
geocoder = GeoCoder(CSV_PATH, DB_PATH)