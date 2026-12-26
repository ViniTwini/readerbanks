import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_DATA_FILE = DATA_DIR / "operations.xls"
SETTINGS_FILE = Path(__file__).resolve().parents[1] / "user_settings.json"

# Запасные курсы и цены, если API недоступен: страница всё равно должна показывать данные
FALLBACK_CURRENCY_RATES: dict[str, float] = {"USD": 90.0, "EUR": 100.0}
FALLBACK_STOCK_PRICES: dict[str, float] = {
    "AAPL": 150.0,
    "AMZN": 150.0,
    "GOOGL": 150.0,
    "MSFT": 300.0,
    "TSLA": 200.0,
}


def read_transactions_excel(path: str | Path = DEFAULT_DATA_FILE) -> pd.DataFrame:
    """Считывает транзакции из Excel-файла."""
    try:
        df = pd.read_excel(path)
    except FileNotFoundError:
        logger.error("Файл с транзакциями не найден: %s", path)
        return pd.DataFrame()
    except Exception as exc:  # noqa: BLE001 — файл может быть повреждён
        logger.error("Не удалось прочитать файл %s: %s", path, exc)
        return pd.DataFrame()

    if df.empty:
        logger.warning("Файл %s не содержит данных", path)
        return df

    df["Дата операции"] = pd.to_datetime(
        df["Дата операции"], format="%d.%m.%Y %H:%M:%S", errors="coerce"
    )
    df["Дата платежа"] = pd.to_datetime(df["Дата платежа"], format="%d.%m.%Y", errors="coerce")
    df = df[df["Статус"] == "OK"].copy()
    df = df.dropna(subset=["Сумма платежа"])
    df = df.sort_values("Дата операции").reset_index(drop=True)
    logger.info("Загружено %d транзакций из %s", len(df), path)
    return df


def filter_transactions_by_range(
    df: pd.DataFrame, date_from: pd.Timestamp | Any, date_to: pd.Timestamp | Any
) -> pd.DataFrame:
    """Возвращает транзакции, у которых дата операции попадает в диапазон включительно."""
    if df.empty:
        return df.copy()
    mask = (df["Дата операции"] >= pd.Timestamp(date_from)) & (
        df["Дата операции"] <= pd.Timestamp(date_to)
    )
    return df.loc[mask].copy()


def load_user_settings(path: str | Path = SETTINGS_FILE) -> dict[str, Any]:
    """Читает пользовательские настройки (валюты и акции), при ошибке — значения по умолчанию."""
    default = {"user_currencies": ["USD", "EUR"], "user_stocks": ["AAPL", "MSFT", "TSLA"]}
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        logger.warning("Настройки не прочитаны (%s), используются значения по умолчанию", exc)
        return default
    currencies = settings.get("user_currencies") or default["user_currencies"]
    stocks = settings.get("user_stocks") or default["user_stocks"]
    return {"user_currencies": list(currencies), "user_stocks": list(stocks)}


def get_currency_rates(currencies: list[str]) -> list[dict[str, Any]]:
    """Возвращает курс рубля к заданным валютам.

    Используется открытый API https://open.er-api.com. При ошибке сети или ответа API
    применяются запасные курсы, чтобы страница продолжала показывать данные.
    """
    rates: list[dict[str, Any]] = []
    fallback = dict(FALLBACK_CURRENCY_RATES)
    api_rates: dict[str, Any] | None = None
    try:
        response = requests.get("https://open.er-api.com/v6/latest/RUB", timeout=10)
        response.raise_for_status()
        api_rates = response.json()["rates"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.error("Не удалось получить курсы валют: %s", exc)

    for currency in currencies:
        code = currency.upper()
        rate = None
        if api_rates is not None and api_rates.get(code):
            rate = round(float(api_rates[code]), 2)
        if not rate or rate <= 0:
            rate = fallback.get(code, 0)
            logger.warning("Курс %s взят из запасных значений: %s", code, rate)
        rates.append({"currency": code, "rate": float(rate)})
    return rates


def get_stock_prices(stocks: list[str]) -> list[dict[str, Any]]:
    """Возвращает текущие цены акций (данные Stooq). При ошибке API — запасные цены."""
    prices: list[dict[str, Any]] = []
    fallback = dict(FALLBACK_STOCK_PRICES)
    for stock in stocks:
        ticker = stock.upper()
        price = None
        try:
            response = requests.get(
                "https://stooq.com/q/l/",
                params={"s": f"{ticker.lower()}.us", "f": "sd2t2ohlcv", "h": "", "e": "csv"},
                timeout=10,
            )
            response.raise_for_status()
            rows = response.text.strip().split("\n")
            if len(rows) > 1:
                fields = rows[1].split(",")
                if len(fields) >= 8:
                    price = float(fields[6])
        except (requests.RequestException, ValueError, IndexError) as exc:
            logger.error("Не удалось получить цену акции %s: %s", ticker, exc)
        if not price or price <= 0:
            price = fallback.get(ticker, 0)
            logger.warning("Цена акции %s взята из запасных значений: %s", ticker, price)
        prices.append({"stock": ticker, "price": float(price)})
    return prices


def serialize_transactions(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Приводит транзакции к формату JSON-ответа: date, amount, category, description."""
    result: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        result.append(
            {
                "date": row["Дата операции"].strftime("%d.%m.%Y"),
                "amount": round(float(row["Сумма платежа"]), 2),
                "category": row["Категория"],
                "description": row["Описание"] if pd.notna(row["Описание"]) else "",
            }
        )
    return result
