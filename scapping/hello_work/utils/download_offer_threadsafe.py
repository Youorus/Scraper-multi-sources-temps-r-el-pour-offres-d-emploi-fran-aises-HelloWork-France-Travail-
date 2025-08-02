import random
import time

import requests

from api.scapping.hello_work.utils.extract_offer_from_html import extract_offer_from_html_content
from api.scapping.utils.is_today import is_today
from api.scapping.utils.log import log
from api.scapping.utils.users_agents import USER_AGENTS


def download_offer_threadsafe(offer_id, secteur):
    """Télécharge une offre en simulant un utilisateur aléatoire (User-Agent + délai)."""
    delay = random.uniform(0.3, 2.0)
    time.sleep(delay)
    headers = {
        "User-Agent": random.choice(USER_AGENTS)
    }
    url = f"https://www.hellowork.com/fr-fr/emplois/{offer_id}.html"
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            html = resp.text
            job_data = extract_offer_from_html_content(html, offer_url=url, secteur=secteur)
            if job_data.get("published_at") and is_today(job_data["published_at"]):
                return job_data
        else:
            log(f"[{resp.status_code}] Offre {offer_id} ignorée.")
    except Exception as e:
        log(f"Erreur sur l'offre {offer_id}: {e}")
    return None