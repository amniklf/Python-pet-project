from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_analyzer = SentimentIntensityAnalyzer()

# VADER обучен на соцсетях и не знает финансового жаргона. Дописываем слова
# в его словарь (шкала от -4 до +4). Значения подобраны на глаз, их стоит
# подкрутить, посмотрев на реальные заголовки.
FINANCE_LEXICON = {
    "surge": 2.5, "surges": 2.5, "soar": 2.5, "soars": 2.5, "rally": 2.0,
    "rallies": 2.0, "beat": 1.5, "beats": 1.5, "upgrade": 2.0, "upgrades": 2.0,
    "bullish": 2.5, "outperform": 2.0, "record": 1.0, "growth": 1.5,
    "plunge": -2.5, "plunges": -2.5, "tumble": -2.0, "tumbles": -2.0,
    "slump": -2.0, "slumps": -2.0, "miss": -1.5, "misses": -1.5,
    "downgrade": -2.0, "downgrades": -2.0, "bearish": -2.5, "lawsuit": -1.5,
    "probe": -1.5, "recall": -1.5, "layoffs": -2.0, "underperform": -2.0,
}
_analyzer.lexicon.update(FINANCE_LEXICON)


def score_sentiment(text: str) -> float:
    """
    Оценка тональности текста: число от -1 (очень негативно) до +1 (очень позитивно).
    Это 'compound'-оценка VADER: сумма оценок слов, сжатая в диапазон [-1, 1].
    Реализация спрятана за этой функцией, чтобы потом заменить VADER на FinBERT.
    """
    if not text or not text.strip():
        return 0.0
    return _analyzer.polarity_scores(text)["compound"]