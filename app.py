import math
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from plotly.subplots import make_subplots

from src.analysis.aggregate import add_sentiment, daily_sentiment
from src.analysis.backtest import backtest_signal
from src.analysis.correlation import describe_strength, sentiment_return_correlations
from src.analysis.indicators import sma
from src.analysis.signal_builder import build_signal
from src.collector.news_collector import NewsError, fetch_stock_news
from src.collector.stock_collector import StockDataError, fetch_stock_history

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


@st.cache_data(ttl=600)
def get_cached_backtest(full_prices, daily, start):
    return backtest_signal(full_prices, daily, start)


def build_chart(prices, sma20, graph_type: str, ticker: str, daily) -> go.Figure:
    """Цена и SMA20 на левой оси, отклонение тональности новостей (столбцы) на правой."""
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

    fig.add_trace(go.Scatter(
        x=sma20.index, y=sma20, mode="lines", name="SMA 20", line=dict(width=1.5),
    ), secondary_y=False)

    if daily is not None and not daily.empty:
        rel = daily["sentiment_rel"]
        colors = ["#26a69a" if s >= 0 else "#ef5350" for s in rel]
        fig.add_trace(go.Bar(
            x=daily.index, y=rel, marker_color=colors, opacity=0.5,
            name="Тональность (откл. от среднего)",
            customdata=daily[["count", "sentiment"]],
            hovertemplate="%{x|%d.%m.%Y}<br>Отклонение: %{y:+.2f}"
                          "<br>Тональность: %{customdata[1]:+.2f}"
                          "<br>Новостей: %{customdata[0]}<extra></extra>",
        ), secondary_y=True)
        limit = max(0.3, float(rel.abs().max()))
        step = 0.1 if limit <= 0.5 else 0.2
        limit = math.ceil(limit / step) * step  # округляем границу до кратной шагу
        fig.update_yaxes(title_text="Тональность (отклонение)", range=[-limit, limit],
                         tickmode="linear", tick0=0, dtick=step,
                         showgrid=False, secondary_y=True)

    fig.update_yaxes(title_text="Цена (USD)", secondary_y=False)
    fig.update_layout(title=f"{ticker}: цена и новостной фон",
                      xaxis_title="Дата", template="plotly_dark",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                      margin=dict(t=100))
    return fig


def render_analytics(prices, full_prices, daily) -> None:
    st.subheader("Индикативная оценка направления")
    signal = build_signal(full_prices, daily)  # индикаторы считаем по полной истории
    if signal is None:
        st.info("Недостаточно данных для оценки.")
    else:
        st.metric(signal.label, f"{signal.score:+.2f}")
        for c in signal.components:
            st.write(f"**{c.name}** ({c.score:+.2f}, вес {c.weight}): {c.detail}")
        st.caption("Это не прогноз и не инвестиционный совет, а упрощённая эвристика "
                   "с весами, подобранными вручную.")

    st.subheader("Проверка сигнала на истории")
    bt, bt_table = get_cached_backtest(full_prices, daily, prices.index[0])
    if bt is None or bt.hit_rate is None:
        st.info("Недостаточно данных для проверки.")
    else:
        c1, c2 = st.columns(2)
        c1.metric("Угадано направление", f"{bt.hit_rate:.0%}")
        c2.metric("Ставка «всегда на рост»", f"{bt.baseline_up_rate:.0%}")
        st.caption(f"Дней с явным сигналом: {bt.n_directional} из {bt.n_days}. Сигнал на каждый "
                   "день считается только по данным, известным на этот день. При небольшом числе "
                   "дней разница в несколько процентов не отличима от случайной.")
        with st.expander("Сигнал по дням"):
            st.dataframe(bt_table.rename(columns={"score": "Оценка", "next_return": "Доходность след. дня"}))

    st.subheader("Связь тональности и доходности")
    if daily is None or daily.empty:
        st.info("Нет данных о новостях.")
        return
    results = sentiment_return_correlations(prices, daily)  # только выбранное окно
    if not results:
        st.info("Для оценки нужно хотя бы 10 торговых дней с новостями. Выберите период побольше.")
        return
    labels = {0: "В тот же день", 1: "Доходность на следующий день"}
    for col, res in zip(st.columns(len(results)), results):
        col.metric(labels[res.lag], f"r = {res.r:+.2f}")
        col.caption(f"{describe_strength(res.r)}. p = {res.p_value:.3f}, пар: {res.n}")
    st.caption("Корреляция не доказывает причинность. Чем меньше пар, тем ненадёжнее вывод.")


def render_news(scored_news: list[dict], limit: int = 10) -> None:
    if not scored_news:
        st.info("Новостей за выбранный период не найдено.")
        return
    avg = sum(n["sentiment"] for n in scored_news) / len(scored_news)
    st.metric("Средняя тональность за период", f"{avg:+.2f}")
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
# Streamlit перезапускает этот скрипт целиком при каждом действии пользователя,
# поэтому кнопки и session_state не нужны: данные берутся из кэша.

st.title("Анализатор акций")

col1, col2, col3 = st.columns([2, 1, 1])
ticker = col1.text_input("Тикер (например, AAPL):", value="AAPL").strip().upper()
period = col2.selectbox("Период:", list(PERIOD_DAYS))
graph_type = col3.selectbox("График:", ["Линейный", "Японские свечи"])

if not ticker:
    st.info("Введите тикер.")
    st.stop()  # прекращает выполнение скрипта в этом месте

# Котировки: full_prices (с запасом) для индикаторов, prices (окно) для графика
try:
    with st.spinner("Загружаю котировки..."):
        history = get_cached_history(ticker, FETCH_PERIOD[period])
except StockDataError as e:
    st.error(str(e))
    st.stop()

# yfinance отдаёт индекс с часовым поясом биржи; убираем пояс (оставляя местную дату),
# чтобы цены и новости лежали на одной оси времени
full_prices = history.copy()
if full_prices.index.tz is not None:
    full_prices.index = full_prices.index.tz_localize(None)

cutoff = full_prices.index.max() - pd.Timedelta(days=PERIOD_DAYS[period])
prices = full_prices[full_prices.index > cutoff]
sma20 = sma(full_prices["Close"], 20).loc[prices.index]  # считаем на всём, показываем окно

# Новости и тональность. Если новости недоступны, цены и индикаторы всё равно показываем
scored_news, daily, news_error = None, None, None
try:
    with st.spinner("Загружаю новости..."):
        news = get_cached_news(ticker, get_finnhub_key(), PERIOD_DAYS[period])
    scored_news = add_sentiment(news)
    daily = daily_sentiment(scored_news)
    if not daily.empty and "sentiment_rel" not in daily:
        # центрирование: отклонение от среднего уровня этого тикера
        daily["sentiment_rel"] = daily["sentiment"] - daily["sentiment"].mean()
except NewsError as e:
    news_error = str(e)

tab_chart, tab_analysis, tab_news = st.tabs(["График", "Аналитика", "Новости"])

with tab_chart:
    if news_error:
        st.warning(f"Новости недоступны: {news_error}")
    st.plotly_chart(build_chart(prices, sma20, graph_type, ticker, daily), width="stretch")

with tab_analysis:
    render_analytics(prices, full_prices, daily)

with tab_news:
    if news_error:
        st.warning(f"Новости недоступны: {news_error}")
    else:
        render_news(scored_news)