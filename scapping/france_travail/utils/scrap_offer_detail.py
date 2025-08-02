import time
import random
import re
import requests
from bs4 import BeautifulSoup

from api.scapping.utils.geolocalisation.initialize_db import geocoder
from api.scapping.utils.log import log
from api.scapping.utils.normalize_contract_type import normalize_contract_type
from api.scapping.utils.users_agents import USER_AGENTS


def get_full_description(soup):
    """
    Retourne la description principale, nettoyée :
    - Remplace <br> par espace
    - Double saut de ligne pour <p>, mais jamais de \n isolés
    - Nettoie les multiples \n ou espaces en trop
    """
    desc_block = soup.select_one("div[itemprop='description'], .description, #jobDescriptionText, .offer-description")
    if desc_block:
        # Replace <br> by a space
        for br in desc_block.find_all("br"):
            br.replace_with(" ")
        # Double saut de ligne entre paragraphes (optionnel)
        for p in desc_block.find_all("p"):
            p.insert_after(soup.new_string("\n\n"))

        text = desc_block.get_text(separator=" ").replace('\xa0', ' ').strip()
        # Remove any leftover \n, compress spaces, keep only max 2 consecutive newlines
        text = re.sub(r"\n{2,}", "\n\n", text)  # Max 2 \n
        text = re.sub(r" +", " ", text)
        text = text.replace('\n', ' ').replace('\r', ' ')  # Option : tout remettre sur une ligne
        text = re.sub(r" {2,}", " ", text)
        return text.strip()
    else:
        return soup.get_text(separator=" ").strip()

def extract_published_date(soup):
    tag = soup.find(attrs={"itemprop": "datePosted"})
    if tag:
        if tag.has_attr("content"):
            date_str = tag["content"]
            if re.match(r"\d{4}-\d{2}-\d{2}", date_str):
                return date_str
        txt = tag.get_text(strip=True)
        m = re.search(r"(\d{2}) (\w+) (\d{4})", txt)
        if m:
            months = {
                "janvier": "01", "février": "02", "mars": "03", "avril": "04",
                "mai": "05", "juin": "06", "juillet": "07", "août": "08",
                "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12"
            }
            day, month_txt, year = m.groups()
            month = months.get(month_txt.lower(), "01")
            return f"{year}-{month}-{day.zfill(2)}"
    return None

def scrap_offer_detail_threadsafe(offre, mot_cle, secteur):
    time.sleep(random.uniform(0.2, 1.4))
    url = offre["url"]
    headers = {
        "User-Agent": random.choice(USER_AGENTS)
    }
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            log(f"    [ERREUR] Echec détail {url} [{resp.status_code}]")
            return None
        soup = BeautifulSoup(resp.text, "html.parser")

        def get_text(selector):
            el = soup.select_one(selector)
            return el.get_text(strip=True) if el else None

        # Titre
        title = get_text('span[itemprop="title"]') or offre.get("titre")

        # Localisation
        location_tag = soup.select_one('[itemprop="address"] [itemprop="name"]') \
            or get_text(".location")
        location_txt = location_tag.get_text(strip=True) if hasattr(location_tag, 'get_text') else location_tag
        location_clean = location_txt if location_txt else None

        # Géocodage
        lat, lon = geocoder.search(location_clean) if location_clean else (None, None)

        # Type de contrat
        contract_raw = None
        dl = soup.select_one('dl.icon-group')
        if dl:
            contract_dds = [dd.get_text(separator=" ").strip() for dd in dl.find_all('dd')]
            contract_raw = " ".join(contract_dds)
        if not contract_raw:
            contract_raw = get_text(".icon-group dd")
        contract_type = normalize_contract_type(contract_raw)

        # Description
        description = get_full_description(soup)

        # Date publication
        published_at = extract_published_date(soup)

        # --- Assemblage de l'objet résultat ---
        offre_details = {
            "source": "France Travail",
            "url": url,
            "title": title,
            "location": location_txt,
            "latitude": lat,
            "longitude": lon,
            "published_at": published_at,
            "contract_type": contract_type,
            "description": description,
            "secteur": secteur
        }

        print(offre_details)
        offre_details = {k: v for k, v in offre_details.items() if v not in [None, "", []]}
        return offre_details
    except Exception as ex:
        log(f"    [ERREUR] Exception détail {url} : {ex}")
        return None