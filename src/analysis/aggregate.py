import pandas as pd

from src.analysis.sentiment import score_sentiment

# Торговые дни считаются по времени биржи, поэтому группируем новости по дате в Нью-Йорке
MARKET_TZ = "America/New_York"


def add_sentiment(news: list[dict]) -> list[dict]:
    """Возвращает копии новостей с добавленным ключом 'sentiment'."""
    return [
        {**n, "sentiment": score_sentiment(f"{n['title']}. {n['summary']}")}
        for n in news
    ]


def daily_sentiment(scored_news: list[dict]) -> pd.DataFrame:
    """
    Средняя тональность и число новостей по дням.
    Индекс: дата (без времени и часового пояса). Колонки: sentiment, count.
    """
    if not scored_news:
        return pd.DataFrame(columns=["sentiment", "count"])

    df = pd.DataFrame(scored_news)
    # дата публикации (UTC) -> время биржи -> обрезаем до полуночи -> убираем пояс
    df["day"] = df["date"].dt.tz_convert(MARKET_TZ).dt.normalize().dt.tz_localize(None)

    daily = df.groupby("day").agg(
        sentiment=("sentiment", "mean"),
        count=("sentiment", "size"),
    )
    daily["sentiment_rel"] = daily["sentiment"] - daily["sentiment"].mean()
    return daily.sort_index()