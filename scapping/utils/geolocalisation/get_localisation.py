import os
import sqlite3
import unicodedata
import pandas as pd
import time
import re
from collections import defaultdict

class GeoCoder:
    def __init__(self, csv_path, db_path):
        self.csv_path = csv_path
        self.db_path = db_path
        self.conn = None
        self.ville_centroides = {}

        if os.path.exists(self.db_path):
            print(f"🔎 Chargement rapide depuis la base SQLite existante : {self.db_path}")
            self.conn = sqlite3.connect(self.db_path)
            self._load_ville_centroides()
        else:
            print("Création de la base SQLite optimisée et des index...")
            self._build_db_and_indexes()
            self._load_ville_centroides()

    def normalize(self, s):
        if pd.isna(s):
            return ""
        s = str(s).upper().strip()
        s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
        s = s.replace('-', ' ')
        s = s.replace("'", " ").replace("’", " ")
        return ' '.join(s.split())

    def clean_city_name(self, s):
        """
        Nettoie et adapte le nom de ville pour matcher la base BAN :
        - Exemples :
            'Gif-sur-Yvette - 91'           -> 'GIF SUR YVETTE'
            'Saint-Brieuc - 22'             -> 'SAINT BRIEUC'
            'La Roche-sur-Yon - 85'         -> 'LA ROCHE SUR YON'
            'Paris 1er - 75'                -> 'PARIS 1ER ARRONDISSEMENT'
            'Saint-Lô - 50'                 -> 'SAINT LO'
            'Levallois-Perret - 92'         -> 'LEVALLOIS PERRET'
            'Marseille 1er - 13'            -> 'MARSEILLE 1ER ARRONDISSEMENT'
            'Hérouville-Saint-Clair - 14'   -> 'HEROUVILLE SAINT CLAIR'
            '92 - SURESNES'                 -> 'SURESNES'
        """
        if not s:
            return ""
        s = s.strip()
        # Cas '92 - SURESNES'
        match = re.match(r"^\d+\s*-\s*(.+)", s)
        if match:
            city = match.group(1).strip()
        else:
            # Cas 'SURESNES - 92'
            city = s.split('-')[0].strip()
        # Normalise (enlève accents, tirets, apostrophes, double espaces)
        city = unicodedata.normalize('NFD', city)
        city = ''.join(c for c in city if unicodedata.category(c) != 'Mn')
        city = city.replace('-', ' ')
        city = city.replace("'", " ").replace("’", " ")
        city = city.upper()
        city = ' '.join(city.split())
        # Cas Paris/Marseille/Lyon avec arrondissement
        m = re.match(r"^(PARIS|MARSEILLE|LYON)\s*(\d+)(ER|E|EME|ÈME)?", city, re.IGNORECASE)
        if m:
            ville = m.group(1).upper()
            arr = m.group(2)
            return f"{ville} {arr}E ARRONDISSEMENT"
        return city

    def _build_db_and_indexes(self):
        t0 = time.time()
        self.conn = sqlite3.connect(self.db_path)
        c = self.conn.cursor()
        c.execute("DROP TABLE IF EXISTS adresses")
        c.execute("""
            CREATE TABLE adresses (
                ville_norm TEXT,
                rue_norm TEXT,
                num_norm TEXT,
                lat REAL,
                lon REAL
            )
        """)
        c.execute("CREATE INDEX idx_ville_rue_num ON adresses(ville_norm, rue_norm, num_norm)")
        self.conn.commit()

        total = 0
        ville_coords = defaultdict(list)
        chunks = pd.read_csv(self.csv_path, sep=';', dtype=str, chunksize=500000, low_memory=False)
        for chunk in chunks:
            chunk['ville_norm'] = chunk['commune_nom'].map(self.normalize)
            chunk['rue_norm'] = chunk['voie_nom'].map(self.normalize)
            chunk['num_norm'] = chunk['numero'].fillna("").astype(str).str.strip()
            chunk['lat'] = chunk['lat'].astype(float)
            chunk['lon'] = chunk['long'].astype(float)

            chunk[['ville_norm', 'rue_norm', 'num_norm', 'lat', 'lon']].to_sql(
                'adresses', self.conn, if_exists='append', index=False
            )

            for _, row in chunk.iterrows():
                ville_coords[row['ville_norm']].append((row['lat'], row['lon']))
            total += len(chunk)

        self.ville_centroides = {
            ville: (sum(lats)/len(lats), sum(lons)/len(lons))
            for ville, coords in ville_coords.items()
            for lats, lons in [zip(*coords)] if coords
        }
        print(f"✅ {total:,} adresses chargées en {time.time()-t0:.1f}s")

    def _load_ville_centroides(self):
        c = self.conn.cursor()
        for row in c.execute("SELECT ville_norm, AVG(lat), AVG(lon) FROM adresses GROUP BY ville_norm"):
            self.ville_centroides[row[0]] = (row[1], row[2])

    def parse_address(self, address):
        """
        Prend 'Lyon 7e - 69', '92 - SURESNES', etc.
        Retourne (VILLE, '', '')
        """
        if not address:
            return "", "", ""
        parts = [x.strip() for x in address.split(",")]
        if len(parts) == 3:
            ville_raw, rue, numero = parts
        elif len(parts) == 2:
            ville_raw, rue = parts
            numero = ""
        else:
            ville_raw, rue, numero = parts[0], "", ""
        ville = self.clean_city_name(ville_raw)
        rue = self.normalize(rue)
        numero = str(numero).strip() if numero else ""
        return ville, rue, numero

    def search(self, address):
        ville, rue, numero = self.parse_address(address)
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        try:
            # 1. Recherche exacte (ville, rue, numero)
            res = c.execute(
                "SELECT lat, lon FROM adresses WHERE ville_norm=? AND rue_norm=? AND num_norm=? LIMIT 1",
                (ville, rue, numero)
            ).fetchone()
            if res:
                return res

            # 2. Recherche stricte (ville, rue)
            res = c.execute(
                "SELECT lat, lon FROM adresses WHERE ville_norm=? AND rue_norm=? LIMIT 1",
                (ville, rue)
            ).fetchone()
            if res:
                return res

            # 3. Recherche stricte (ville seulement)
            if ville in self.ville_centroides:
                return self.ville_centroides[ville]

            # 4. Fallbacks (LIKE) sur début de mot puis sur inclusion
            res = c.execute(
                "SELECT lat, lon FROM adresses WHERE ville_norm LIKE ? LIMIT 1",
                (ville + " %",)
            ).fetchone()
            if res:
                return res

            res = c.execute(
                "SELECT lat, lon FROM adresses WHERE ville_norm LIKE ? LIMIT 1",
                ("%" + ville + "%",)
            ).fetchone()
            if res:
                return res

            first_word = ville.split()[0]
            res = c.execute(
                "SELECT lat, lon FROM adresses WHERE ville_norm LIKE ? LIMIT 1",
                (first_word + "%",)
            ).fetchone()
            if res:
                return res

            # 5. Dernière chance : scan centroides
            for v in self.ville_centroides:
                if v.startswith(ville):
                    return self.ville_centroides[v]
                if ville in v:
                    return self.ville_centroides[v]

            return None, None
        finally:
            conn.close()