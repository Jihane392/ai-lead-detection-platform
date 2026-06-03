"""
detection_agent.py
Détecte les Appels d'Offres (AO) sur le portail Marocain des Marchés Publics
et sur d'autres sources de marchés publics.
"""

import requests
from bs4 import BeautifulSoup
import re
import time
from datetime import datetime

# ── CONSTANTES ────────────────────────────────────────────────────────────────
BASE_URL   = "https://www.marchespublics.gov.ma"
LIST_URL   = f"{BASE_URL}/index.php?page=entreprise.EntrepriseAdvancedSearch&AllCons&EnCours&searchAnnCons"
DETAIL_URL = f"{BASE_URL}/index.php?page=entreprise.EntrepriseDetailConsultation"

HEADERS = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,ar;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection":      "keep-alive",
    "Referer":         BASE_URL + "/pmmp/",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest":  "document",
    "Sec-Fetch-Mode":  "navigate",
    "Sec-Fetch-Site":  "same-origin",
    "Cache-Control":   "max-age=0",
}

# Mots-clés signalant une opportunité dans le titre/objet
KEYWORDS_AO = [
    "appel d'offres", "appel d offres", "aoo", "aor",
    "consultation", "marché", "marche", "fourniture",
    "travaux", "service", "prestation", "achat",
    "concours", "demande de prix", "ao ",
]

# ── SESSION PARTAGÉE ──────────────────────────────────────────────────────────
def _make_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    # Warm-up : visite la page d'accueil pour obtenir des cookies
    try:
        s.get(BASE_URL + "/pmmp/", timeout=15)
        time.sleep(0.8)
    except Exception:
        pass
    return s


# ── SCRAPER PRINCIPAL : marchespublics.gov.ma ─────────────────────────────────
def fetch_ao_marchespublics(categorie="", mots_cles="", max_pages=3):
    """
    Scrape le portail Marocain des Marchés Publics.
    Retourne une liste de dict AO, ou une erreur.
    """
    session = _make_session()
    all_ao  = []
    errors  = []

    for page_num in range(1, max_pages + 1):
        params = {
            "page":        "entreprise.EntrepriseAdvancedSearch",
            "AllCons":     "",
            "EnCours":     "",
            "searchAnnCons": "",
        }
        if categorie:
            params["typePrestation"] = categorie
        if mots_cles:
            params["motsCles"]       = mots_cles
        if page_num > 1:
            params["numPage"]        = page_num

        try:
            resp = session.get(BASE_URL + "/index.php", params=params, timeout=20)
            resp.raise_for_status()
        except requests.exceptions.HTTPError as e:
            errors.append(f"HTTP {e.response.status_code} sur page {page_num}")
            break
        except requests.exceptions.Timeout:
            errors.append(f"Timeout sur page {page_num}")
            break
        except Exception as e:
            errors.append(str(e))
            break

        soup = BeautifulSoup(resp.text, "lxml")

        # Cherche la table des résultats (plusieurs sélecteurs possibles)
        table = (
            soup.find("table", id=re.compile(r"tableauResultSearch", re.I))
            or soup.find("table", id=re.compile(r"resultSearch",     re.I))
            or soup.find("table", class_=re.compile(r"result",       re.I))
            or _find_ao_table_heuristic(soup)
        )

        if not table:
            # Si pas de table, cherche des cards / divs
            ao_divs = soup.find_all(["div","li"], class_=re.compile(r"(consultation|ao|marche|result)", re.I))
            for div in ao_divs:
                ao = _parse_generic_block(div)
                if ao:
                    all_ao.append(ao)
            if not ao_divs:
                errors.append(f"Aucune table de résultats trouvée page {page_num}")
            break

        # Extraire les lignes du tableau
        rows = table.find_all("tr")
        headers_row = rows[0] if rows else None
        col_names = []
        if headers_row:
            col_names = [th.get_text(strip=True).lower() for th in headers_row.find_all(["th","td"])]

        data_rows = rows[1:]
        if not data_rows:
            break  # Plus de données

        for row in data_rows:
            cells = row.find_all(["td","th"])
            if not cells:
                continue
            ao = _parse_table_row(cells, col_names)
            if ao:
                # Lien détail
                link = row.find("a", href=True)
                if link:
                    href = link["href"]
                    if not href.startswith("http"):
                        href = BASE_URL + ("/" if not href.startswith("/") else "") + href
                    ao["lien_detail"] = href
                all_ao.append(ao)

        time.sleep(0.8)

    return all_ao, errors


def _find_ao_table_heuristic(soup):
    """Trouve la table la plus probable contenant les AO."""
    tables = soup.find_all("table")
    best, best_score = None, 0
    for t in tables:
        txt   = t.get_text(" ").lower()
        score = sum(1 for kw in ["référence","objet","acheteur","date limite","procédure","catégorie"] if kw in txt)
        if score > best_score:
            best, best_score = t, score
    return best if best_score >= 2 else None


def _parse_table_row(cells, col_names):
    """Extrait les champs d'une ligne de tableau."""
    texts = [c.get_text(" ", strip=True) for c in cells]
    if not any(texts):
        return None

    ao = {
        "titre":         "",
        "reference":     "",
        "procedure":     "",
        "categorie":     "",
        "acheteur":      "",
        "lieu":          "",
        "date_pub":      "",
        "date_limite":   "",
        "lots":          "",
        "lien_detail":   "",
        "source":        "marchespublics.gov.ma",
    }

    # Mapping par nom de colonne
    mapping = {
        "procédure": "procedure",    "procedure":   "procedure",
        "catégorie": "categorie",    "categorie":   "categorie",
        "publié le": "date_pub",     "publie":      "date_pub",
        "référence": "reference",    "reference":   "reference",
        "objet":     "titre",
        "acheteur":  "acheteur",
        "lots":      "lots",
        "lieu":      "lieu",
        "date limite": "date_limite",
    }
    for i, name in enumerate(col_names):
        if i >= len(texts):
            break
        for key, field in mapping.items():
            if key in name:
                ao[field] = texts[i]
                break
        else:
            # Pas trouvé par colonne → fallback positionnel
            if i == 0 and not ao["procedure"]: ao["procedure"] = texts[i]
            elif i == 1 and not ao["categorie"]: ao["categorie"] = texts[i]

    # Si pas de mapping : fallback positionnel classique
    if not any([ao["titre"], ao["reference"], ao["acheteur"]]):
        if len(texts) >= 6:
            ao["procedure"]   = texts[0]
            ao["categorie"]   = texts[1]
            ao["date_pub"]    = texts[2]
            ao["reference"]   = texts[3]
            ao["titre"]       = texts[4]
            ao["acheteur"]    = texts[5]
        if len(texts) >= 9:
            ao["lots"]        = texts[6]
            ao["lieu"]        = texts[7]
            ao["date_limite"] = texts[8]

    # Nettoyer le titre (supprimer les espaces multiples)
    ao["titre"] = re.sub(r"\s+", " ", ao["titre"]).strip()

    return ao if (ao["titre"] or ao["reference"]) else None


def _parse_generic_block(div):
    """Extrait les infos d'un div/card générique."""
    txt = div.get_text(" ", strip=True)
    if len(txt) < 20:
        return None
    return {
        "titre":       txt[:200],
        "reference":   "",
        "procedure":   "",
        "categorie":   "",
        "acheteur":    "",
        "lieu":        "",
        "date_pub":    "",
        "date_limite": "",
        "lots":        "",
        "lien_detail": "",
        "source":      "marchespublics.gov.ma",
    }


# ── SCRAPER GÉNÉRIQUE : n'importe quel site de marchés publics ────────────────
def scrape_generic_ao(url):
    """
    Tente de détecter des Appels d'Offres sur une URL quelconque.
    Retourne (liste_ao, liste_erreurs).
    """
    session = _make_session()
    try:
        resp = session.get(url, timeout=20)
        resp.raise_for_status()
    except Exception as e:
        return [], [str(e)]

    soup = BeautifulSoup(resp.text, "lxml")
    ao_list = []

    # 1. Cherche une table avec mots-clés AO
    table = _find_ao_table_heuristic(soup)
    if table:
        rows = table.find_all("tr")
        col_names = []
        if rows:
            col_names = [th.get_text(strip=True).lower() for th in rows[0].find_all(["th","td"])]
        for row in rows[1:]:
            cells = row.find_all(["td","th"])
            ao = _parse_table_row(cells, col_names)
            if ao:
                link = row.find("a", href=True)
                if link:
                    href = link["href"]
                    if href.startswith("http"):
                        ao["lien_detail"] = href
                ao["source"] = url
                ao_list.append(ao)

    # 2. Cherche des liens/titres contenant des mots-clés AO
    if not ao_list:
        for tag in soup.find_all(["a","h2","h3","h4","li","p"]):
            txt_low = tag.get_text(" ", strip=True).lower()
            if any(kw in txt_low for kw in KEYWORDS_AO) and len(txt_low) > 15:
                title = tag.get_text(" ", strip=True)[:300]
                href  = ""
                if tag.name == "a" and tag.get("href"):
                    href = tag["href"]
                    if not href.startswith("http"):
                        from urllib.parse import urljoin
                        href = urljoin(url, href)
                ao_list.append({
                    "titre":       title,
                    "reference":   "",
                    "procedure":   "AO détecté",
                    "categorie":   "",
                    "acheteur":    "",
                    "lieu":        "",
                    "date_pub":    "",
                    "date_limite": "",
                    "lots":        "",
                    "lien_detail": href,
                    "source":      url,
                })

    # Dédupliquer par titre
    seen, unique = set(), []
    for ao in ao_list:
        key = ao["titre"][:80]
        if key and key not in seen:
            seen.add(key); unique.append(ao)

    return unique, []


# ── SCORING D'UN AO ───────────────────────────────────────────────────────────
def score_ao(ao, mots_cles_utilisateur=""):
    """
    Calcule un score de pertinence (0–100) pour un AO.
    """
    score  = 30  # Score de base
    titre  = (ao.get("titre","") + " " + ao.get("categorie","")).lower()
    kws    = [k.strip().lower() for k in mots_cles_utilisateur.split(",") if k.strip()]

    # +30 si mots-clés utilisateur présents
    if kws:
        matches = sum(1 for kw in kws if kw in titre)
        score += min(30, matches * 15)

    # +20 si date limite dans les 30 prochains jours
    dl = ao.get("date_limite","")
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            dl_dt = datetime.strptime(dl.strip(), fmt)
            jours = (dl_dt - datetime.now()).days
            if 0 <= jours <= 30:   score += 20
            elif 0 <= jours <= 60: score += 10
            break
        except Exception:
            continue

    # +10 si lien de détail disponible
    if ao.get("lien_detail"): score += 10
    # +10 si référence disponible
    if ao.get("reference"):   score += 10

    return min(100, score)