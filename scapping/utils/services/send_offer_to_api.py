import requests
from api.scapping.utils.log import log

def send_offer_to_api(offer, api_url, api_key=None):
    """
    Envoie une offre (ou un batch d'offres) à l'API cible.
    Args:
        offer: dict (ou list[dict]) à envoyer
        api_url: str, endpoint API (ex: http://localhost:8000/api/jobs/)
        api_key: str ou None, pour l'auth
    Returns:
        dict | None : réponse de l'API ou None en cas d'échec
    """
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        resp = requests.post(api_url, json=offer, headers=headers, timeout=15)
        if resp.status_code in (200, 201):
            return resp.json()
        else:
            log(f"[API ERROR] POST {api_url} => {resp.status_code}: {resp.text[:150]}")
            return None
    except Exception as e:
        log(f"[API ERROR] POST {api_url} : {e}")
        return None