import json
import logging
from datetime import datetime
from typing import Optional

import pandas as pd

from src.utils import (
    filter_transactions_by_range,
    get_currency_rates,
    get_stock_prices,
    load_user_settings,
    read_transactions_excel,
)

logger = logging.getLogger(__name__)


def get_greeting(dt: datetime) -> str:
    """Подбирает приветствие по времени: 06:00-11:59 утро, 12:00-17:59 день,
    18:00-22:59 вечер, 23:00-05:59 ночь."""
    hour = dt.hour
    if 6 <= hour < 12:
        return "Доброе утро"
    if 12 <= hour < 18:
        return "Добрый день"
    if 18 <= hour < 23:
        return "Добрый вечер"
    return "Доброй ночи"


def get_cards_data(df: pd.DataFrame) -> list[dict]:
    """Считает по каждой карте сумму расходов и кешбэк (1 рубль на каждые 100 рублей)."""
    spends = df[df["Сумма платежа"] < 0].groupby("Номер карты")["Сумма платежа"].sum()
    cards = []
    for card, total in spends.items():
        total_spent = round(abs(float(total)), 2)
        cards.append(
            {
                "last_digits": str(card).replace("*", ""),
                "total_spent": total_spent,
                "cashback": round(total_spent / 100, 2),
            }
        )
    return cards


def get_top_transactions(df: pd.DataFrame, n: int = 5) -> list[dict]:
    """Возвращает топ-n транзакций по сумме платежа, отсортированных по убыванию."""
    top = df.nlargest(n, "Сумма платежа")
    result = []
    for _, row in top.iterrows():
        result.append(
            {
                "date": row["Дата операции"].strftime("%d.%m.%Y"),
                "amount": round(float(row["Сумма платежа"]), 2),
                "category": row["Категория"],
                "description": row["Описание"] if pd.notna(row["Описание"]) else "",
            }
        )
    return result


def main_page(date_time: str, transactions: Optional[pd.DataFrame] = None) -> str:
    """Формирует JSON-ответ для страницы «Главная»."""
    if transactions is None:
        transactions = read_transactions_excel()
    dt = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")
    start = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    filtered = filter_transactions_by_range(transactions, start, dt)

    settings = load_user_settings()
    payload = {
        "greeting": get_greeting(dt),
        "cards": get_cards_data(filtered),
        "top_transactions": get_top_transactions(filtered),
        "currency_rates": get_currency_rates(settings["user_currencies"]),
        "stock_prices": get_stock_prices(settings["user_stocks"]),
    }
    logger.info("Ответ для главной страницы сформирован за %s", date_time)
    return json.dumps(payload, ensure_ascii=False, indent=2)


def get_period_start(dt: datetime, period: str, min_date: Optional[datetime] = None) -> datetime:
    """Начало периода: W — понедельник недели даты, M — начало месяца,
    Y — начало года, ALL — самая ранняя дата в данных."""
    if period == "W":
        return dt - pd.Timedelta(days=dt.weekday())
    if period == "Y":
        return dt.replace(month=1, day=1)
    if period == "ALL":
        if min_date is not None:
            return min_date
        raise ValueError("Для периода ALL нужна дата начала данных")
    return dt.replace(day=1)


def events_page(date_str: str, period: str = "M", transactions: Optional[pd.DataFrame] = None) -> str:
    """Формирует JSON-ответ для страницы «События» за период (W, M, Y, ALL)."""
    if transactions is None:
        transactions = read_transactions_excel()
    if transactions.empty:
        return json.dumps({"error": "Нет данных для анализа"}, ensure_ascii=False)

    end_dt = datetime.strptime(date_str, "%Y-%m-%d")
    min_date = transactions["Дата операции"].min().to_pydatetime()
    start_dt = get_period_start(end_dt, period, min_date)
    end = end_dt.replace(hour=23, minute=59, second=59)
    filtered = filter_transactions_by_range(transactions, start_dt, end)

    expenses = filtered[filtered["Сумма платежа"] < 0].copy()
    expenses["amount"] = expenses["Сумма платежа"].abs()
    by_category = expenses.groupby("Категория")["amount"].sum().sort_values(ascending=False)

    total_expenses = round(by_category.sum())
    main_expenses = [
        {"category": category, "amount": int(round(value))}
        for category, value in by_category.head(7).items()
    ]
    other = by_category.iloc[7:].sum()
    if other > 0:
        main_expenses.append({"category": "Остальное", "amount": int(round(other))})
    transfers_and_cash = [
        {"category": category, "amount": int(round(by_category[category]))}
        for category in ("Наличные", "Переводы")
        if category in by_category.index
    ]

    income = filtered[filtered["Сумма платежа"] > 0].copy()
    income["amount"] = income["Сумма платежа"]
    income_by_category = income.groupby("Категория")["amount"].sum().sort_values(ascending=False)

    settings = load_user_settings()
    payload = {
        "expenses": {
            "total_amount": total_expenses,
            "main": main_expenses,
            "transfers_and_cash": transfers_and_cash,
        },
        "income": {
            "total_amount": int(round(income["amount"].sum())),
            "main": [
                {"category": category, "amount": int(round(value))}
                for category, value in income_by_category.items()
            ],
        },
        "currency_rates": get_currency_rates(settings["user_currencies"]),
        "stock_prices": get_stock_prices(settings["user_stocks"]),
    }
    logger.info("Ответ для страницы «События» сформирован: %s, период %s", date_str, period)
    return json.dumps(payload, ensure_ascii=False, indent=2)
