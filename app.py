import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from src.collector.stock_collector import fetch_stock_history

@st.cache_data(ttl=600)
def get_stock_data(ticker: str, period: str):
    return fetch_stock_history(ticker, period)

st.title("Анализатор акций")

ticker = st.text_input("Введите тикер (например, AAPL):", "AAPL").upper()
period = st.selectbox("Период:", ["1mo", "3mo", "6mo", "1y"])
graph_type = st.selectbox("Тип графика:", ["Линейный", "Японские свечи"])

if st.button("Построить график"):
    with st.spinner('Загружаю данные с Yahoo Finance...'):
        history = get_stock_data(ticker, period)
       
    if not history.empty:
        if graph_type == "Японские свечи":
            fig = go.Figure(data=[go.Candlestick(
                x=history.index,
                open=history['Open'],
                high=history['High'],
                low=history['Low'],
                close=history['Close']
            )])

        else:
            fig = px.line(history, x=history.index, y='Close', title=f"График акций {ticker}")

        fig.update_layout(
            title=f"График акций {ticker}",
            xaxis_title="Дата",
            yaxis_title="Цена (USD)",
            template="plotly_dark"
        )
        st.plotly_chart(fig, width="stretch")
    else:
        st.error(f"Данные для тикера {ticker} не найдены. Проверьте правильность написания.")