# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from src.collector.stock_collector import fetch_stock_data

# class StockResponse(BaseModel):
#     ticker: str
#     name: str
#     price: float
#     high: float

# app = FastAPI()

# @app.get("/stocks/{ticker}")
# def get_stock_info(ticker: str) -> StockResponse:
#     data = fetch_stock_data(ticker)

#     if data is None:
#         raise HTTPException(status_code=404, detail="Акция не найдена")

#     return data