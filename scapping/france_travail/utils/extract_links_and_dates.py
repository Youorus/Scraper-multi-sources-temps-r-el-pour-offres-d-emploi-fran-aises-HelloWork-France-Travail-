def extract_links_and_dates(soup):
    offres = []
    for li in soup.select("ul.result-list li.result"):
        date_tag = li.select_one("p.date")
        pub_date = date_tag.get_text(strip=True).lower() if date_tag else ""
        a = li.select_one("a.media")
        href = a.get("href") if a else None
        if href and href.startswith("/offres/recherche/detail/"):
            url = "https://candidat.francetravail.fr" + href
            titre = a.select_one(".media-heading-title")
            offres.append({
                "titre": titre.text.strip() if titre else "Sans titre",
                "url": url,
                "pub_date": pub_date,
                "id": href.split("/")[-1].split("?")[0]
            })
    return offres