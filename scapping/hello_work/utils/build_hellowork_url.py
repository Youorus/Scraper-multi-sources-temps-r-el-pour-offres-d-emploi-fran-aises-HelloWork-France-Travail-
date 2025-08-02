import requests


def build_hellowork_url(mots_cles, page=1):
    base = "https://www.hellowork.com/fr-fr/emploi/recherche.html"
    params = {
        "k": mots_cles,
        "k_autocomplete": "",
        "l": "",
        "l_autocomplete": "",
        "st": "date",
        "d": "all",
        "p": page
    }
    query = "&".join(f"{k}={requests.utils.quote(str(v))}" for k, v in params.items())
    return f"{base}?{query}"