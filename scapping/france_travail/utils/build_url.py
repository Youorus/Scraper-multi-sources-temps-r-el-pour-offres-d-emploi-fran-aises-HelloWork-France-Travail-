import requests


def build_url(mots_cles, start=0):
    BASE_URL = "https://candidat.francetravail.fr/offres/recherche"
    params = {
        "motsCles": mots_cles,
        "rayon": 0,
        "offresPartenaires": "true",
        "range": f"{start}-{start+19}",
        "tri": "0",
    }
    return BASE_URL + "?" + "&".join(f"{k}={requests.utils.quote(str(v))}" for k, v in params.items())