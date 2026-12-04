from dataclasses import dataclass

import pandas as pd

from src.analysis.indicators import rsi, sma

# Веса компонентов. Подобраны на глаз и не проверены на истории: это допущение модели.
# Новости весят меньше, пока корреляция с ценой не подтверждена.
WEIGHTS = {"trend": 0.4, "rsi": 0.3, "news": 0.3}

RECENT_DAYS = 7       # "свежий" новостной фон: последние N дней
MIN_NEWS_DAYS = 10    # меньше дней с новостями: база для сравнения ненадёжна
NEWS_SCALE = 0.2      # отклонение тональности, которое считаем "максимальным" (даёт оценку ±1)


@dataclass
class Component:
    name: str
    score: float   # от -1 (медвежий) до +1 (бычий)
    weight: float
    detail: str    # пояснение для пользователя


@dataclass
class SignalResult:
    score: float
    label: str
    components: list[Component]


def _sign(x: float) -> float:
    return 1.0 if x > 0 else -1.0 if x < 0 else 0.0


def _weighted_mean(df: pd.DataFrame) -> float:
    """Средняя тональность с весом по числу новостей в день."""
    return (df["sentiment"] * df["count"]).sum() / df["count"].sum()


def _label(score: float) -> str:
    if score >= 0.5:
        return "Бычий"
    if score >= 0.15:
        return "Слабо бычий"
    if score > -0.15:
        return "Нейтральный"
    if score > -0.5:
        return "Слабо медвежий"
    return "Медвежий"


def build_signal(prices: pd.DataFrame, daily: pd.DataFrame | None) -> SignalResult | None:
    """
    Индикативная оценка направления цены от -1 до +1 из трёх компонентов:
    тренд (SMA), импульс (RSI), новостной фон. Использует только те компоненты,
    для которых хватает данных, веса пересчитываются. Нет данных ни для одного: None.
    """
    close = prices["Close"]
    components: list[Component] = []

    # 1. Тренд: цена выше SMA20 и SMA20 выше SMA50 считается восходящим трендом
    sma20, sma50 = sma(close, 20).iloc[-1], sma(close, 50).iloc[-1]
    if pd.notna(sma20):
        votes = [_sign(close.iloc[-1] - sma20)]
        detail = f"цена {'выше' if votes[0] > 0 else 'ниже'} SMA20"
        if pd.notna(sma50):
            votes.append(_sign(sma20 - sma50))
            detail += f", SMA20 {'выше' if votes[1] > 0 else 'ниже'} SMA50"
        components.append(Component("Тренд (SMA)", sum(votes) / len(votes), WEIGHTS["trend"], detail))

    # 2. Импульс: контртрендовое чтение RSI (перекупленность - к снижению, перепроданность - к росту)
    rsi_last = rsi(close).iloc[-1]
    if pd.notna(rsi_last):
        if rsi_last >= 70:
            score, zone = -1.0, "перекупленность"
        elif rsi_last <= 30:
            score, zone = 1.0, "перепроданность"
        else:
            score, zone = 0.0, "нейтральная зона"
        components.append(Component("Импульс (RSI)", score, WEIGHTS["rsi"], f"RSI = {rsi_last:.0f}, {zone}"))

    # 3. Новости: тональность последних дней относительно среднего уровня за период
    if daily is not None and len(daily) >= MIN_NEWS_DAYS:
        recent = daily[daily.index > daily.index.max() - pd.Timedelta(days=RECENT_DAYS)]
        delta = _weighted_mean(recent) - _weighted_mean(daily)
        score = max(-1.0, min(1.0, delta / NEWS_SCALE))
        components.append(Component(
            "Новостной фон", score, WEIGHTS["news"],
            f"тональность за {RECENT_DAYS} дн. {delta:+.2f} относительно среднего за период",
        ))

    if not components:
        return None

    total_weight = sum(c.weight for c in components)
    total = sum(c.score * c.weight for c in components) / total_weight
    return SignalResult(score=total, label=_label(total), components=components)