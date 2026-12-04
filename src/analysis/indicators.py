import pandas as pd


def sma(close: pd.Series, window: int) -> pd.Series:
    """Простая скользящая средняя: среднее последних `window` цен закрытия."""
    return close.rolling(window).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Индекс относительной силы (RSI), от 0 до 100.
    RSI = 100 - 100 / (1 + RS), где RS = средний рост / средняя величина падения за period дней.
    Усреднение по Уайлдеру (экспоненциальное с alpha = 1/period), как в большинстве терминалов.
    """
    delta = close.diff()
    gain = delta.clip(lower=0)       # только дни роста
    loss = -delta.clip(upper=0)      # только дни падения (как положительные числа)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss         # при avg_loss = 0 получится inf, и RSI станет 100
    return 100 - 100 / (1 + rs)