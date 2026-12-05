from dataclasses import dataclass
import pandas as pd
from src.analysis.signal_builder import build_signal

NEUTRAL_BAND = 0.15


@dataclass
class BacktestResult:
    n_days: int                        # дней, для которых известен результат следующего дня
    n_directional: int                 # из них с явным (не нейтральным) сигналом
    hit_rate: float | None             # доля дней, где направление сигнала совпало с движением цены
    baseline_up_rate: float            # доля растущих дней: точность ставки "всегда на рост"
    avg_return_bullish: float | None   # средняя доходность на следующий день после бычьего сигнала
    avg_return_bearish: float | None   # то же после медвежьего


def backtest_signal(
    full_prices: pd.DataFrame, daily: pd.DataFrame | None, start: pd.Timestamp
) -> tuple[BacktestResult | None, pd.DataFrame]:
    """
    Проверка сигнала на истории. Для каждого дня t >= start сигнал считается только
    по данным, известным на конец дня t (цены и новости до t включительно), и
    сравнивается с доходностью следующего дня. Использовать при расчёте данные после t
    нельзя: иначе результат окажется завышенным (look-ahead bias).
    Возвращает итоги и таблицу по дням (date, score, next_return).
    """
    next_return = full_prices["Close"].pct_change().shift(-1)  # в строке t: доходность дня t+1
    have_news = daily is not None and not daily.empty

    rows = []
    for t in full_prices.index[full_prices.index >= start]:
        if pd.isna(next_return.loc[t]):
            continue  # последний день: результата ещё нет
        signal = build_signal(
            full_prices.loc[:t],                     
            daily.loc[:t] if have_news else None,    # все только до t
        )
        if signal is not None:
            rows.append((t, signal.score, next_return.loc[t]))

    table = pd.DataFrame(rows, columns=["date", "score", "next_return"]).set_index("date")
    if table.empty:
        return None, table

    directional = table[table["score"].abs() >= NEUTRAL_BAND]
    hit_rate = None
    if not directional.empty:
        hit_rate = float(((directional["score"] > 0) == (directional["next_return"] > 0)).mean())

    bullish = directional[directional["score"] > 0]["next_return"]
    bearish = directional[directional["score"] < 0]["next_return"]
    result = BacktestResult(
        n_days=len(table),
        n_directional=len(directional),
        hit_rate=hit_rate,
        baseline_up_rate=float((directional["next_return"] > 0).mean()) if len(directional) else 0.0,
        avg_return_bullish=float(bullish.mean()) if len(bullish) else None,
        avg_return_bearish=float(bearish.mean()) if len(bearish) else None,
    )
    return result, table