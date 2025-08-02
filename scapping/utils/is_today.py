from datetime import datetime
import re
from unidecode import unidecode

def is_today(date_str: str) -> bool:
    """
    Détermine si une date donnée (sous forme texte) correspond à aujourd'hui.
    Gère :
    - "Aujourd’hui"
    - "Today"
    - "aujourd’hui à 13:45"
    - dates réelles : "2024-08-01" ou "01/08/2024"
    """
    if not date_str:
        return False

    # Supprimer les accents et mettre en minuscule
    normalized = unidecode(date_str.lower())

    # Cas textuel : "aujourd'hui", "today"
    if "aujourd" in normalized or "today" in normalized:
        return True

    today = datetime.today().date()

    # Cas format explicite
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            parsed = datetime.strptime(date_str.strip(), fmt)
            return parsed.date() == today
        except ValueError:
            continue

    # Extraction automatique (ex: "01/08/2025 à 13:22")
    date_match = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", date_str)
    if date_match:
        try:
            parsed = datetime.strptime(date_match.group(1), "%d/%m/%Y")
            return parsed.date() == today
        except ValueError:
            return False

    return False