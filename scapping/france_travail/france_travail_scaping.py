import requests
from bs4 import BeautifulSoup
from datetime import datetime
import time
import json
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import queue

from api.scapping.france_travail.utils.build_url import build_url
from api.scapping.france_travail.utils.extract_links_and_dates import extract_links_and_dates
from api.scapping.france_travail.utils.scrap_offer_detail import scrap_offer_detail_threadsafe
from api.scapping.utils.is_today import is_today
from api.scapping.utils.log import log
from api.scapping.utils.users_agents import MAX_WORKERS, SLEEP_BETWEEN_PAGES, USER_AGENTS, MAX_EMPTY

# ------------------- CONFIG -------------------
INPUT_JSON = "/Users/marc./PycharmProjects/openWork/api/scapping/utils/mots_cles_emplois_france.json"
OUTPUT_JSON = "francetravail_jobs.json"
API_ENDPOINT = "https://ton-api.fr/jobs/"  # À adapter à ton API !
API_KEY = None  # Si besoin : "Bearer ..."
API_WORKERS = 3
QUEUE_SIZE = 1000
TIMEOUT_POST = 15
SAVE_FALLBACK_ON_FAIL = True
# ----------------------------------------------

offer_queue = queue.Queue(maxsize=QUEUE_SIZE)
done_event = threading.Event()
all_offers = []
seen_ids = set()
local_backup_lock = threading.Lock()

def post_offer_api_worker():
    """Worker API POST (asynchrone, thread-safe)"""
    while not done_event.is_set() or not offer_queue.empty():
        try:
            offer = offer_queue.get(timeout=2)
        except queue.Empty:
            continue
        try:
            # Filtre (company_name)
            company = offer.get("company_name")
            if not company or company.strip() == "" or company.strip().isdigit() or company.strip().upper().startswith("FRANCE") or company.strip().upper().startswith("75 -") or company.strip().upper().startswith("92 -"):
                log(f"[API SKIP] Company suspecte : {company!r}")
                offer_queue.task_done()
                continue

            headers = {"Content-Type": "application/json"}
            if API_KEY:
                headers["Authorization"] = API_KEY
            resp = requests.post(API_ENDPOINT, json=offer, headers=headers, timeout=TIMEOUT_POST)
            if resp.status_code not in (200, 201):
                log(f"[API ERROR] {resp.status_code} : {resp.text[:80]}")
                if SAVE_FALLBACK_ON_FAIL:
                    with local_backup_lock:
                        all_offers.append(offer)
            else:
                log(f"✅ Offre envoyée à l'API [{offer.get('title','')[:35]}...]")
        except Exception as e:
            log(f"[API EXC] {e}")
            if SAVE_FALLBACK_ON_FAIL:
                with local_backup_lock:
                    all_offers.append(offer)
        finally:
            offer_queue.task_done()

def main():
    # Lancement des workers API
    api_threads = []
    for _ in range(API_WORKERS):
        t = threading.Thread(target=post_offer_api_worker, daemon=True)
        t.start()
        api_threads.append(t)

    try:
        with open(INPUT_JSON, "r", encoding="utf-8") as f:
            secteurs_data = json.load(f)
    except Exception as e:
        log(f"[ERREUR] Lecture du fichier mots-clés : {e}")
        return

    total_new = 0

    for secteur_item in secteurs_data.get("secteurs_et_mots_cles", []):
        secteur = secteur_item["secteur"]
        for mot_cle in secteur_item["mots_cles"]:
            log(f"\n==> SCRAP '{mot_cle}' [secteur : {secteur}]")
            start = 0
            page_count = 0
            consecutive_empty = 0

            while True:
                url = build_url(mot_cle, start)
                page_count += 1
                headers = {
                    "User-Agent": random.choice(USER_AGENTS)
                }
                log(f"[{mot_cle}] [PAGE {page_count}] : {url}")
                try:
                    resp = requests.get(url, headers=headers, timeout=12)
                except Exception as ex:
                    log(f"[ERREUR] Impossible de charger la page ({ex}), arrêt.")
                    break
                if resp.status_code != 200:
                    log(f"[ERREUR] HTTP {resp.status_code}, arrêt du script.")
                    break

                soup = BeautifulSoup(resp.text, "html.parser")
                offres_page = extract_links_and_dates(soup)
                log(f"    {len(offres_page)} offres trouvées sur cette page.")

                # 🟢 Nouveau filtre : offres publiées aujourd’hui
                offres_today = [o for o in offres_page if is_today(o["pub_date"])]
                log(f"    {len(offres_today)} offres publiées aujourd'hui.")

                if not offres_today:
                    consecutive_empty += 1
                    log(f"    [INFO] Pages sans offre du jour consécutives : {consecutive_empty}")
                else:
                    consecutive_empty = 0

                if consecutive_empty >= MAX_EMPTY:
                    log("> Fin scraping pour ce mot-clé : trop de pages vides")
                    break

                # --- SCRAP DÉTAILS EN PARALLÈLE ---
                with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                    futures = []
                    for offre in offres_today:
                        if offre["id"] in seen_ids:
                            log(f"  - [SKIP] Offre déjà scrapée : {offre['id']}")
                            continue
                        futures.append(executor.submit(scrap_offer_detail_threadsafe, offre, mot_cle, secteur))

                    for future in as_completed(futures):
                        details = future.result()
                        if details and details["url"] not in seen_ids:
                            seen_ids.add(details["url"])
                            try:
                                offer_queue.put(details, timeout=10)
                                total_new += 1
                            except queue.Full:
                                log("[QUEUE FULL] Impossible d'ajouter l'offre à la queue (ralentis API workers ?)")

                start += 20
                log(f"[WAIT] Pause de {SLEEP_BETWEEN_PAGES} sec avant page suivante…\n")
                time.sleep(SLEEP_BETWEEN_PAGES)

    # Fin du scraping : attends que tous les jobs API soient flushés
    done_event.set()
    offer_queue.join()
    for _ in api_threads:
        offer_queue.put(None)

    # Fallback backup JSON
    if all_offers:
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(all_offers, f, ensure_ascii=False, indent=2)
        log(f"📦 Backup JSON enregistré : {OUTPUT_JSON} ({len(all_offers)} offres)")
    else:
        log("🎉 Toutes les offres envoyées à l'API ! (Pas de backup nécessaire)")

if __name__ == "__main__":
    main()