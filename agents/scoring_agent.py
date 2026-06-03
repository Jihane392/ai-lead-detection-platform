from config import KEYWORDS

class ScoringAgent:

    def compute_score(self, signals):

        score = 0

        for signal in signals:

            if signal in KEYWORDS:
                score += KEYWORDS[signal]

        return min(score, 100)