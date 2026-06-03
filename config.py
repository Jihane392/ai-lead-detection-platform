# Configuration du projet Lead Agent
import os

# Base de données
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "leads.db")

# Paramètres de scraping
SCRAPING_DELAY = 1.5  # secondes entre les requêtes
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# Paramètres email (à configurer dans .env)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", "")

# Statuts des leads
LEAD_STATUSES = ["Nouveau", "Contacté", "En cours", "Qualifié", "Converti", "Perdu"]

# Industries disponibles
INDUSTRIES = [
    "Technologie", "Finance", "Santé", "Éducation", "Commerce",
    "Immobilier", "Marketing", "Industrie", "Transport", "Autre"
]
