import pandas as pd
import yfinance as yf


class StockDataError(Exception):
    """Не удалось получить котировки (неверный тикер или проблемы с сетью)."""


def fetch_stock_history(ticker: str, period: str = "1mo") -> pd.DataFrame:
    """
    Получает историю котировок с Yahoo Finance.
    Бросает StockDataError, если данных нет.
    """
    try:
        history = yf.Ticker(ticker).history(period=period)
    except Exception as e:  # yfinance бросает разные типы исключений
        raise StockDataError(f"Ошибка при запросе к Yahoo Finance: {e}") from e

    # yfinance при неверном тикере НЕ бросает исключение, а возвращает пустую таблицу
    if history.empty:
        raise StockDataError(f"Нет данных по тикеру «{ticker}». Проверьте написание.")

    return history