import yfinance as yf
import pandas as pd

def fetch_stock_history(ticker: str, period: str = "1mo") -> pd.DataFrame:
    """
    Получает историю котировок с Yahoo Finance.
    Возвращает DataFrame или пустой DataFrame, если тикер неверный.
    """
    try:
        stock = yf.Ticker(ticker)
        history = stock.history(period=period)
        return history
    except Exception as e:
        print(f"Ошибка при получении данных для {ticker}: {e}")
        return pd.DataFrame()
