from agents.scraper_agent import ScraperAgent
from agents.detection_agent import DetectionAgent
from agents.scoring_agent import ScoringAgent
from agents.email_agent import EmailAgent
from agents.database_agent import DatabaseAgent

scraper = ScraperAgent()
detector = DetectionAgent()
scorer = ScoringAgent()
emailer = EmailAgent()
database = DatabaseAgent()

pages = scraper.scrape()

for page in pages:

    print(f"Analyzing: {page['url']}")

    signals = detector.detect_signals(
        page["content"]
    )

    score = scorer.compute_score(signals)

    database.save(
        page["url"],
        signals,
        score
    )

    print(f"Signals: {signals}")
    print(f"Score: {score}")

    if score >= 70:

        emailer.send_alert(
            subject=f"🔥 Industrial Lead Detected ({score}/100)",
            body=f"""
            URL: {page['url']}

            Signals:
            {signals}

            Score:
            {score}
            """
        )