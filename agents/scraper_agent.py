import requests
from bs4 import BeautifulSoup
import time
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import SCRAPING_DELAY, DEFAULT_HEADERS


def scrape_website(url):
    """
    Scrape un site web et extrait les informations de contact.
    Retourne un dictionnaire avec les infos trouvées.
    """
    result = {
        "url": url,
        "nom_entreprise": "",
        "emails": [],
        "telephones": [],
        "description": "",
        "reseaux_sociaux": {},
        "erreur": None
    }

    try:
        # Normaliser l'URL
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        response = requests.get(url, headers=DEFAULT_HEADERS, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "lxml")

        # Nom de l'entreprise (title ou h1)
        if soup.title:
            result["nom_entreprise"] = soup.title.string.strip() if soup.title.string else ""
        if not result["nom_entreprise"]:
            h1 = soup.find("h1")
            if h1:
                result["nom_entreprise"] = h1.get_text(strip=True)

        # Extraction des emails
        text_content = soup.get_text()
        emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text_content)
        # Filtrer les emails non pertinents
        result["emails"] = list(set([
            e for e in emails
            if not any(x in e.lower() for x in ["example", "test", "noreply", "no-reply"])
        ]))[:5]

        # Extraction des téléphones
        phones = re.findall(
            r"(?:\+33|0033|0)[\s.-]?[1-9](?:[\s.-]?\d{2}){4}",
            text_content
        )
        result["telephones"] = list(set(phones))[:3]

        # Description (meta description)
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            result["description"] = meta_desc.get("content", "")[:300]

        # Réseaux sociaux
        social_patterns = {
            "linkedin": r"linkedin\.com/(?:company|in)/[\w-]+",
            "twitter": r"twitter\.com/[\w]+",
            "facebook": r"facebook\.com/[\w.-]+"
        }
        all_links = " ".join([a.get("href", "") for a in soup.find_all("a", href=True)])
        for network, pattern in social_patterns.items():
            match = re.search(pattern, all_links)
            if match:
                result["reseaux_sociaux"][network] = match.group(0)

        time.sleep(SCRAPING_DELAY)

    except requests.exceptions.Timeout:
        result["erreur"] = "Timeout : le site a mis trop de temps à répondre"
    except requests.exceptions.ConnectionError:
        result["erreur"] = "Erreur de connexion : site inaccessible"
    except requests.exceptions.HTTPError as e:
        result["erreur"] = f"Erreur HTTP : {e}"
    except Exception as e:
        result["erreur"] = f"Erreur inattendue : {str(e)}"

    return result


def scrape_multiple(urls, callback=None):
    """
    Scrape plusieurs URLs et retourne une liste de résultats.
    callback(i, total, url) est appelé après chaque scraping.
    """
    results = []
    total = len(urls)
    for i, url in enumerate(urls):
        result = scrape_website(url)
        results.append(result)
        if callback:
            callback(i + 1, total, url)
    return results


def extract_leads_from_results(results):
    """
    Transforme les résultats de scraping en données de leads.
    """
    leads = []
    for r in results:
        if r.get("erreur"):
            continue
        lead = {
            "entreprise": r.get("nom_entreprise", ""),
            "site_web": r.get("url", ""),
            "email": r["emails"][0] if r["emails"] else "",
            "telephone": r["telephones"][0] if r["telephones"] else "",
            "linkedin": r["reseaux_sociaux"].get("linkedin", ""),
            "notes": r.get("description", ""),
            "source": "Scraping Web",
        }
        leads.append(lead)
    return leads
