import json
import re
from datetime import datetime
from bs4 import BeautifulSoup
from api.scapping.utils.geolocalisation.initialize_db import geocoder

def extract_offer_from_html_content(html_content, offer_url=None, secteur=None):
    soup = BeautifulSoup(html_content, "html.parser")

    source = "Hello Work"
    url = offer_url if offer_url else None

    # --- Titre
    title = None
    company_name = None
    title_tag = soup.find("span", {"data-cy": "jobTitle"})
    if title_tag:
        title = title_tag.get_text(strip=True)
        company_span = None
        h1 = title_tag.find_parent("h1")
        if h1:
            for span in h1.find_all("span", class_="tw-contents tw-typo-m tw-text-grey-500"):
                if span != title_tag:
                    company_span = span
                    break
        if company_span:
            company_name = company_span.get_text(strip=True)
    else:
        for sel in ["h1.title", "div.title-offer h1", "h1"]:
            tag = soup.select_one(sel)
            if tag:
                title = tag.get_text(strip=True)
                break

    # --- Localisation & type de contrat
    spans = soup.select("span.tw-inline-flex.tw-typo-m.tw-text-grey-500")
    location = None
    contract_type = None
    if len(spans) >= 2:
        location = spans[0].get_text(strip=True)
        contract_type = spans[1].get_text(strip=True).upper()
    elif len(spans) == 1:
        location = spans[0].get_text(strip=True)

    # --- Description complète
    desc = soup.select_one(".description, #jobDescriptionText, .offer-description, [itemprop='description']")
    if desc:
        description = desc.get_text(separator="\n").strip()
    else:
        description = soup.get_text(separator="\n").strip()

    # --- Date de publication
    pub_date = None
    for span in soup.find_all("span", class_="tw-block tw-typo-xs tw-text-grey-500 tw-break-words"):
        txt = span.get_text(strip=True)
        m = re.search(r"Publiée le (\d{2}/\d{2}/\d{4})", txt)
        if m:
            pub_date = datetime.strptime(m.group(1), "%d/%m/%Y").date().isoformat()
            break
    if not pub_date:
        pub_tag = soup.find("meta", {"itemprop": "datePosted"})
        if pub_tag and pub_tag.get("content"):
            pub_date = pub_tag["content"]

    # --- Géocodage (latitude, longitude) ---
    lat, lon = geocoder.search(location) if location else (None, None)

    offer = {
        "source": source,
        "url": url,
        "title": title,
        "company_name": company_name,
        "location": location,
        "latitude": lat,
        "longitude": lon,
        "published_at": pub_date,
        "contract_type": contract_type,
        "description": description,
        "secteur": secteur,
    }
    # Pour debug :
    print(json.dumps(offer, ensure_ascii=False))
    offer = {k: v for k, v in offer.items() if v not in [None, "", []]}
    return offer