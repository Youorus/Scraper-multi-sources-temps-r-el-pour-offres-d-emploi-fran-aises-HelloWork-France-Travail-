from datetime import datetime
import re

def normalize_date(raw_date):
    """
    Prend un texte brut de date et retourne la date ISO (YYYY-MM-DD) ou None.
    Ex : 'Publié le 02 août 2025', 'Publiée le 02/08/2025', '2025-08-02'
    """
    if not raw_date:
        return None
    # 1. Format JJ/MM/AAAA
    m = re.search(r"(\d{2})[\/\-](\d{2})[\/\-](\d{4})", raw_date)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    # 2. Format JJ mois AAAA (en français)
    m = re.search(r"(\d{2})\s+([a-zéû]+)\s+(\d{4})", raw_date, re.IGNORECASE)
    if m:
        mois_fr = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
                   'août', 'septembre', 'octobre', 'novembre', 'décembre']
        mois = {mois_fr[i]: f"{i+1:02d}" for i in range(12)}
        mois_txt = m.group(2).lower().replace("û", "u").replace("é", "e")
        if mois_txt in mois:
            return f"{m.group(3)}-{mois[mois_txt]}-{m.group(1)}"
    # 3. Format ISO déjà présent
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw_date)
    if m:
        return m.group(0)
    return None