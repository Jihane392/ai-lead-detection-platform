import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL


def send_email(to_email, subject, body_html, body_text=""):
    """
    Envoie un email à un destinataire.
    Retourne (succès, message_erreur).
    """
    if not SMTP_USER or not SMTP_PASSWORD:
        return False, "Identifiants SMTP non configurés. Veuillez configurer .env"

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = FROM_EMAIL or SMTP_USER
        msg["To"] = to_email

        if body_text:
            msg.attach(MIMEText(body_text, "plain", "utf-8"))
        msg.attach(MIMEText(body_html, "html", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, to_email, msg.as_string())

        return True, "Email envoyé avec succès"

    except smtplib.SMTPAuthenticationError:
        return False, "Erreur d'authentification SMTP"
    except smtplib.SMTPException as e:
        return False, f"Erreur SMTP : {str(e)}"
    except Exception as e:
        return False, f"Erreur inattendue : {str(e)}"


def send_bulk_emails(leads, subject, template_html, callback=None):
    """
    Envoie des emails en masse à une liste de leads.
    Template peut contenir {{nom}}, {{entreprise}}, {{prenom}}.
    Retourne (nb_succès, nb_erreurs, détails).
    """
    success_count = 0
    error_count = 0
    details = []

    for i, lead in enumerate(leads):
        if not lead.get("email"):
            error_count += 1
            details.append({"lead": lead.get("nom", "?"), "statut": "Pas d'email", "ok": False})
            continue

        # Personnalisation du template
        body = template_html
        body = body.replace("{{nom}}", lead.get("nom", ""))
        body = body.replace("{{prenom}}", lead.get("prenom", ""))
        body = body.replace("{{entreprise}}", lead.get("entreprise", ""))

        ok, msg = send_email(lead["email"], subject, body)

        if ok:
            success_count += 1
            details.append({"lead": lead.get("nom", "?"), "statut": "Envoyé", "ok": True})
        else:
            error_count += 1
            details.append({"lead": lead.get("nom", "?"), "statut": msg, "ok": False})

        if callback:
            callback(i + 1, len(leads))

    return success_count, error_count, details


# Templates d'email prédéfinis
EMAIL_TEMPLATES = {
    "Prospection initiale": {
        "sujet": "Collaboration potentielle avec {{entreprise}}",
        "corps": """
<html><body style="font-family: Arial, sans-serif; color: #333;">
<p>Bonjour {{prenom}},</p>
<p>Je me permets de vous contacter au sujet d'une opportunité de collaboration avec <strong>{{entreprise}}</strong>.</p>
<p>Notre solution peut vous aider à <strong>optimiser vos processus</strong> et <strong>augmenter votre chiffre d'affaires</strong>.</p>
<p>Seriez-vous disponible pour un appel de 20 minutes cette semaine ?</p>
<p>Cordialement,<br>L'équipe Lead Agent</p>
</body></html>"""
    },
    "Relance": {
        "sujet": "Suite à notre échange - {{entreprise}}",
        "corps": """
<html><body style="font-family: Arial, sans-serif; color: #333;">
<p>Bonjour {{prenom}},</p>
<p>Je souhaitais faire suite à notre précédent échange concernant <strong>{{entreprise}}</strong>.</p>
<p>Avez-vous eu l'occasion de réfléchir à notre proposition ?</p>
<p>Je reste à votre disposition pour toute question.</p>
<p>Cordialement,<br>L'équipe Lead Agent</p>
</body></html>"""
    },
    "Offre spéciale": {
        "sujet": "Offre exclusive pour {{entreprise}}",
        "corps": """
<html><body style="font-family: Arial, sans-serif; color: #333;">
<p>Bonjour {{prenom}},</p>
<p>Nous avons une <strong>offre exclusive</strong> réservée à {{entreprise}} ce mois-ci.</p>
<p>Contactez-nous avant la fin du mois pour en profiter.</p>
<p>Cordialement,<br>L'équipe Lead Agent</p>
</body></html>"""
    }
}