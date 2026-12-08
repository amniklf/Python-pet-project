from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import requests

FINNHUB_URL = "https://finnhub.io/api/v1/company-news"
WINDOW_DAYS = 7
MAX_WORKERS = 2


class NewsError(Exception):
    """Не удалось получить новости."""


def _fetch_window(ticker: str, api_key: str, start: date, end: date) -> list[dict]:
    """Один запрос к Finnhub за отрезок [start, end]. Возвращает сырой список."""
    params = {
        "symbol": ticker,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "token": api_key,
    }
    try:
        response = requests.get(FINNHUB_URL, params=params, timeout=10)
        response.raise_for_status()  # превращает HTTP 401/429/500 в исключение
        data = response.json()
    except (requests.RequestException, ValueError) as e:
        # requests кладёт в текст ошибки полный URL вместе с токеном. Текст попадает
        # на экран, поэтому ключ вырезаем
        raise NewsError(f"Ошибка при запросе к Finnhub: {str(e).replace(api_key, '***')}") from e

    if not isinstance(data, list):  # при сбое API может прийти словарь вместо списка
        raise NewsError("Finnhub вернул неожиданный ответ.")
    return data


def _split_into_windows(start: date, end: date) -> list[tuple[date, date]]:
    windows = []
    current = start
    while current <= end:
        window_end = min(current + timedelta(days=WINDOW_DAYS - 1), end)
        windows.append((current, window_end))
        current = window_end + timedelta(days=1)
    return windows


def fetch_stock_news(ticker: str, api_key: str, days: int = 30) -> list[dict]:
    """
    Получает новости по тикеру из Finnhub за последние `days` дней.
    Запрос разбивается на недельные окна, чтобы обойти ограничение на размер ответа.
    Возвращает список словарей: title, summary, source, date, url
    (от новых к старым). Бросает NewsError при проблемах.
    """
    if not api_key:
        raise NewsError("Не задан ключ Finnhub (FINNHUB_API_KEY).")

    today = datetime.now(timezone.utc).date()
    windows = _split_into_windows(today - timedelta(days=days), today)

    # Исключение из любого потока всплывёт здесь при чтении результатов
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(lambda w: _fetch_window(ticker, api_key, *w), windows))

    news, seen = [], set()
    for items in results:
        for item in items:
            ts = item.get("datetime")  # Unix-секунды
            title = item.get("headline")
            if not ts or not title:
                continue
            # Одна новость может попасть в соседние окна, убираем дубли
            key = item.get("id") or item.get("url") or title
            if key in seen:
                continue
            seen.add(key)
            news.append({
                "title": title,
                "summary": item.get("summary") or "",
                "source": item.get("source") or "Unknown",
                "date": datetime.fromtimestamp(ts, tz=timezone.utc),
                "url": item.get("url") or "#",
            })

    news.sort(key=lambda n: n["date"], reverse=True)
    return news