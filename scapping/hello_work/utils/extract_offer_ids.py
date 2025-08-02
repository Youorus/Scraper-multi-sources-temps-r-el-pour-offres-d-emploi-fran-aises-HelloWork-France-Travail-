import re

from bs4 import BeautifulSoup


def extract_offer_ids(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    ids = set()
    for a in soup.find_all("a", href=True):
        if "/emplois/" in a['href']:
            try:
                offer_id = a['href'].split("/emplois/")[1].split(".")[0]
                if offer_id.isdigit():
                    ids.add(offer_id)
            except Exception:
                pass
    for script in soup.find_all("script"):
        if "idOffre" in script.text:
            found = re.findall(r'"idOffre":"(\d+)"', script.text)
            for found_id in found:
                ids.add(found_id)
    return sorted(list(ids))