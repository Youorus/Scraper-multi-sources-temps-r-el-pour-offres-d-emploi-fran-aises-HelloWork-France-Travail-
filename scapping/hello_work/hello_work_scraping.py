import time
import json
import requests
import random
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import queue
import os

from api.scapping.hello_work.utils.download_offer_threadsafe import download_offer_threadsafe
from api.scapping.hello_work.utils.build_hellowork_url import build_hellowork_url
from api.scapping.hello_work.utils.extract_offer_ids import extract_offer_ids
from api.scapping.utils.log import log
from api.scapping.utils.users_agents import USER_AGENTS, MAX_WORKERS, SLEEP_BETWEEN_PAGES, MAX_EMPTY

# ----------------- CONFIG -----------------
INPUT_JSON = "/Users/marc./PycharmProjects/openWork/api/scapping/utils/mots_cles_emplois_france.json"
OUTPUT_JSON = "hellowork_jobs.json"  # fallback local backup
API_ENDPOINT = "https://ton-api.fr/jobs/"  # À adapter !
API_KEY = None  # ou "Bearer ..." si besoin
API_WORKERS = 3  # Nbre de threads API POST
QUEUE_SIZE = 1000
TIMEOUT_POST = 15
SAVE_FALLBACK_ON_FAIL = True
# ------------------------------------------

offer_queue = queue.Queue(maxsize=QUEUE_SIZE)
done_event = threading.Event()
local_backup_lock = threading.Lock()
all_jobs = []  # Pour dump final

def post_offer_api_worker():
    """Worker qui envoie chaque offre sur l'API cible dès qu'elle arrive."""
    while not done_event.is_set() or not offer_queue.empty():
        try:
            offer = offer_queue.get(timeout=2)
        except queue.Empty:
            continue
        try:
            headers = {"Content-Type": "application/json"}
            if API_KEY:
                headers["Authorization"] = API_KEY
            resp = requests.post(API_ENDPOINT, json=offer, headers=headers, timeout=TIMEOUT_POST)
            if resp.status_code not in (200, 201):
                log(f"[API ERROR] {resp.status_code} : {resp.text[:80]}")
                if SAVE_FALLBACK_ON_FAIL:
                    with local_backup_lock:
                        all_jobs.append(offer)
            else:
                log(f"✅ Offre envoyée à l'API [{offer.get('title','')[:35]}...]")
        except Exception as e:
            log(f"[API EXC] {e}")
            if SAVE_FALLBACK_ON_FAIL:
                with local_backup_lock:
                    all_jobs.append(offer)
        finally:
            offer_queue.task_done()

def main():
    # Lancement des threads API
    api_threads = []
    for _ in range(API_WORKERS):
        t = threading.Thread(target=post_offer_api_worker, daemon=True)
        t.start()
        api_threads.append(t)

    # Charge les secteurs/mots clés
    try:
        with open(INPUT_JSON, "r", encoding="utf-8") as f:
            secteurs_data = json.load(f)
    except Exception as e:
        log(f"[ERREUR] Lecture du fichier secteurs/mots-clés : {e}")
        return

    for secteur_item in secteurs_data.get("secteurs_et_mots_cles", []):
        secteur = secteur_item["secteur"]
        for mot_cle in secteur_item["mots_cles"]:
            log(f"\n==> SCRAP '{mot_cle}' [secteur : {secteur}]")
            page = 1
            consecutive_empty = 0

            while True:
                search_url = build_hellowork_url(mot_cle, page)
                log(f"📄 Scraping page {page}: {search_url}")

                headers = {"User-Agent": random.choice(USER_AGENTS)}
                try:
                    resp = requests.get(search_url, headers=headers, timeout=15)
                    if resp.status_code != 200:
                        log(f"Erreur HTTP {resp.status_code} sur {search_url}")
                        break

                    offer_ids = extract_offer_ids(resp.text)
                    if not offer_ids:
                        log("Aucune offre trouvée.")
                        break

                    page_has_today_offer = False

                    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                        futures = [executor.submit(download_offer_threadsafe, offer_id, secteur) for offer_id in offer_ids]
                        for future in as_completed(futures):
                            result = future.result()
                            if result:
                                try:
                                    offer_queue.put(result, timeout=10)
                                    page_has_today_offer = True
                                except queue.Full:
                                    log("[QUEUE FULL] Impossible d'ajouter l'offre à la queue (ralentis API workers ?)")

                    if not page_has_today_offer:
                        consecutive_empty += 1
                        log(f"❌ Aucune offre du jour sur cette page ({consecutive_empty}/{MAX_EMPTY} pages vides)")
                    else:
                        consecutive_empty = 0

                    if consecutive_empty >= MAX_EMPTY:
                        log("🚦 3 pages consécutives sans offre du jour. Fin du scraping pour ce mot-clé.")
                        break

                    page += 1
                    time.sleep(SLEEP_BETWEEN_PAGES)

                except Exception as e:
                    log(f"Erreur lors de l'exécution : {e}")
                    break

    # Signale la fin aux workers API et attend le flush complet
    done_event.set()
    offer_queue.join()
    for _ in api_threads:
        offer_queue.put(None)  # Pour vraiment stopper les threads si while True

    # Fallback : save tout ce qui n'a pas pu être envoyé
    if all_jobs:
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(all_jobs, f, ensure_ascii=False, indent=2)
        log(f"✅ {len(all_jobs)} offres sauvegardées localement dans {OUTPUT_JSON}")
    else:
        log("🎉 Toutes les offres envoyées à l'API ! (Pas de backup nécessaire)")

if __name__ == "__main__":
    main()