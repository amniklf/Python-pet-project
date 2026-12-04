from dataclasses import dataclass

import pandas as pd
from scipy.stats import pearsonr

MIN_PAIRS = 10  # меньше пар считать корреляцию бессмысленно


@dataclass
class CorrelationResult:
    lag: int         # 0: тональность и доходность в один день; 1: доходность на следующий день
    r: float         # коэффициент корреляции Пирсона, от -1 до +1
    p_value: float   # вероятность получить такое r случайно, если связи нет
    n: int           # число пар (день с новостями, доходность)


def align_to_trading_days(daily: pd.DataFrame, trading_days: pd.DatetimeIndex) -> pd.Series:
    """
    Привязывает тональность к торговым дням. Новость, вышедшая в выходной,
    не может повлиять на цену до открытия биржи, поэтому уходит на ближайший
    следующий торговый день. Если в такой день несколько дат, усредняем с весом по числу новостей.
    """
    pos = trading_days.searchsorted(daily.index)  # индекс первого торгового дня >= даты новости
    valid = pos < len(trading_days)               # новости после последнего торгового дня отбрасываем
    d = daily[valid].copy()
    d["trading_day"] = trading_days[pos[valid]]
    d["weighted"] = d["sentiment"] * d["count"]
    g = d.groupby("trading_day").agg(weighted=("weighted", "sum"), count=("count", "sum"))
    return (g["weighted"] / g["count"]).rename("sentiment")


def sentiment_return_correlations(
    prices: pd.DataFrame, daily: pd.DataFrame, lags: tuple[int, ...] = (0, 1)
) -> list[CorrelationResult]:
    """
    Корреляция дневной тональности с дневной доходностью (изменение Close в процентах).
    Возвращает результаты только для лагов, где хватило данных.
    """
    if daily.empty:
        return []

    sentiment = align_to_trading_days(daily, prices.index)
    returns = prices["Close"].pct_change()

    results = []
    for lag in lags:
        # shift(-lag): в строке дня t лежит доходность дня t+lag
        df = pd.concat([sentiment, returns.shift(-lag)], axis=1, keys=["s", "r"]).dropna()
        if len(df) < MIN_PAIRS or df["s"].std() == 0 or df["r"].std() == 0:
            continue
        r, p = pearsonr(df["s"], df["r"])
        results.append(CorrelationResult(lag=lag, r=float(r), p_value=float(p), n=len(df)))
    return results


def describe_strength(r: float) -> str:
    """Словесная оценка силы связи по модулю r (условные границы)."""
    a = abs(r)
    if a < 0.1:
        strength = "связи практически нет"
    elif a < 0.3:
        strength = "слабая связь"
    elif a < 0.5:
        strength = "умеренная связь"
    else:
        strength = "заметная связь"
    if a >= 0.1:
        strength += ", прямая" if r > 0 else ", обратная"
    return strength