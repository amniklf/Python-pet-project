import yfinance as yf

stock = yf.Ticker("GOOGL")
news_list = stock.news

print(f"Тип данных: {type(news_list)}")
print(f"Количество новостей: {len(news_list)}")

if news_list:
    first_news = news_list[0]
    print("Inner structure of first news")
    for key,value in first_news.items():
        print(f"{key}: {value}")