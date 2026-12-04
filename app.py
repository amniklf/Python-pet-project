import os
import pandas as pd

import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from plotly.subplots import make_subplots

from src.analysis.aggregate import add_sentiment, daily_sentiment
from src.collector.news_collector import NewsError, fetch_stock_news
from src.collector.stock_collector import StockDataError, fetch_stock_history
from src.analysis.correlation import sentiment_return_correlations, describe_strength
from src.analysis.signal_builder import build_signal
from src.analysis.indicators import sma

load_dotenv()


PERIOD_DAYS = {"1mo": 30, "3mo": 90, "6mo": 182, "1y": 365}
FETCH_PERIOD = {"1mo": "6mo", "3mo": "1y", "6mo": "1y", "1y": "2y"}


def get_finnhub_key() -> str:
    """Ключ берём из переменной окружения (.env) или из .streamlit/secrets.toml."""
    key = os.getenv("FINNHUB_API_KEY")
    if key:
        return key
    try:
        return st.secrets["FINNHUB_API_KEY"]
    except (KeyError, FileNotFoundError):
        return ""


# Исключения НЕ кэшируются: если функция упала, при следующем запуске
# она выполнится заново. Кэшируются только успешные результаты.
@st.cache_data(ttl=600)
def get_cached_history(ticker: str, period: str):
    return fetch_stock_history(ticker, period)


@st.cache_data(ttl=600)
def get_cached_news(ticker: str, api_key: str, days: int):
    return fetch_stock_news(ticker, api_key, days)


def build_chart(prices, graph_type: str, ticker: str, daily) -> go.Figure:
    """Цена на левой оси, тональность новостей (столбцы) на правой."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    if graph_type == "Японские свечи":
        fig.add_trace(go.Candlestick(
            x=prices.index, open=prices["Open"], high=prices["High"],
            low=prices["Low"], close=prices["Close"], name="Цена",
        ), secondary_y=False)
        fig.update_layout(xaxis_rangeslider_visible=False)
    else:
        fig.add_trace(go.Scatter(
            x=prices.index, y=prices["Close"], mode="lines", name="Цена закрытия",
        ), secondary_y=False)

    if daily is not None and not daily.empty:
        colors = ["#26a69a" if s >= 0 else "#ef5350" for s in daily["sentiment"]]
        fig.add_trace(go.Bar(
            x=daily.index, y=daily["sentiment"], marker_color=colors, opacity=0.5,
            name="Тональность новостей", customdata=daily["count"],
            hovertemplate="%{x|%d.%m.%Y}<br>Тональность: %{y:.2f}"
                          "<br>Новостей: %{customdata}<extra></extra>",
        ), secondary_y=True)
        fig.update_yaxes(title_text="Тональность", range=[-0.5, 0.5],
                         showgrid=False, secondary_y=True)

    fig.update_yaxes(title_text="Цена (USD)", secondary_y=False)
    fig.update_layout(title=f"{ticker}: цена и новостной фон",
                      xaxis_title="Дата", template="plotly_dark")
    return fig


def show_news(scored_news: list[dict], limit: int = 10) -> None:
    if not scored_news:
        st.info("Новостей за выбранный период не найдено.")
        return
    st.caption(f"Найдено новостей: {len(scored_news)}. "
               f"Показаны последние {min(limit, len(scored_news))}.")
    for item in scored_news[:limit]:
        date_str = item["date"].strftime("%d.%m.%Y %H:%M")
        st.markdown(f"### [{item['title']}]({item['url']})")
        st.caption(f"📰 {item['source']} | 🕐 {date_str} | "
                   f"тональность: {item['sentiment']:+.2f}")
        if item["summary"]:
            st.write(item["summary"])
        st.divider()


# ---------- Интерфейс ----------

st.title("Анализатор акций")

col1, col2, col3 = st.columns([2, 1, 1])
ticker = col1.text_input("Тикер (например, AAPL):", value="AAPL").strip().upper()
period = col2.selectbox("Период:", list(PERIOD_DAYS))
graph_type = col3.selectbox("График:", ["Линейный", "Японские свечи"])

if not ticker:
    st.info("Введите тикер.")
    st.stop()  # прекращает выполнение скрипта в этом месте

# Котировки
try:
    with st.spinner("Загружаю котировки..."):
        history = get_cached_history(ticker, FETCH_PERIOD[period])
except StockDataError as e:
    st.error(str(e))
    st.stop()

full_prices = history.copy()
if full_prices.index.tz is not None:
    full_prices.index = full_prices.index.tz_localize(None)

# Показываем только выбранное окно, а индикаторы считаем по полной истории
cutoff = full_prices.index.max() - pd.Timedelta(days=PERIOD_DAYS[period])
prices = full_prices[full_prices.index > cutoff]

# Новости и тональность. Если новости недоступны, график цены всё равно показываем
scored_news, daily = None, None
try:
    with st.spinner("Загружаю новости..."):
        news = get_cached_news(ticker, get_finnhub_key(), PERIOD_DAYS[period])
    scored_news = add_sentiment(news)
    daily = daily_sentiment(scored_news)
except NewsError as e:
    st.warning(f"Новости недоступны: {e}")

fig = build_chart(prices, graph_type, ticker, daily)
sma20 = sma(full_prices["Close"], 20).loc[prices.index]  # считаем на всём, берём только окно
fig.add_trace(go.Scatter(x=prices.index, y=sma20, name="SMA 20"), secondary_y=False)
st.plotly_chart(fig, width="stretch")

if daily is not None and not daily.empty:
    st.subheader("Связь тональности и доходности")
    results = sentiment_return_correlations(prices, daily)
    if not results:
        st.info("Для оценки нужно хотя бы 10 торговых дней с новостями. Выберите период побольше.")
    else:
        labels = {0: "В тот же день", 1: "Доходность на следующий день"}
        for col, res in zip(st.columns(len(results)), results):
            col.metric(labels[res.lag], f"r = {res.r:+.2f}")
            col.caption(f"{describe_strength(res.r)}. p = {res.p_value:.3f}, пар: {res.n}")
        st.caption("Индикативная оценка, не инвестиционный совет. Корреляция не доказывает причинность.")

signal = build_signal(full_prices, daily)
if signal is not None:
    st.subheader("Индикативная оценка направления")
    st.metric(signal.label, f"{signal.score:+.2f}")
    for c in signal.components:
        st.write(f"**{c.name}** ({c.score:+.2f}, вес {c.weight}): {c.detail}")
    st.caption("Это не прогноз и не инвестиционный совет, а упрощённая эвристика.")

if scored_news is not None:
    if scored_news:
        avg = sum(n["sentiment"] for n in scored_news) / len(scored_news)
        st.metric("Средняя тональность за период", f"{avg:+.2f}")
    st.subheader(f"Новости по {ticker}")
    show_news(scored_news)