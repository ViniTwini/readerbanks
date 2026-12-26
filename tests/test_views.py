"""Тесты веб-страниц «Главная» и «События»."""
import json
import re
from datetime import datetime
from unittest.mock import patch

import pandas as pd
import pytest

from src import views


def make_df():
    return pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "2021-12-21 10:00:00",
                    "2021-12-20 11:00:00",
                    "2021-12-19 12:00:00",
                    "2021-12-16 13:00:00",
                    "2021-12-15 14:00:00",
                    "2021-12-10 15:00:00",
                ]
            ),
            "Номер карты": ["*5814", "*5814", "*5814", "*7512", "*7512", "*5814"],
            "Сумма платежа": [1198.23, 829.00, 421.00, -14216.42, 453.00, -100.00],
            "Категория": ["Переводы", "Супермаркеты", "Различные товары", "ЖКХ", "Бонусы", "Фастфуд"],
            "Описание": ["Перевод КК", "Лента", "Ozon.ru", "ЖКУ Квартира", "Кешбэк за покупки", "Мак"],
        }
    )


@pytest.mark.parametrize(
    "time, expected",
    [
        ("2021-12-21 06:00:00", "Доброе утро"),
        ("2021-12-21 11:59:59", "Доброе утро"),
        ("2021-12-21 12:00:00", "Добрый день"),
        ("2021-12-21 17:59:59", "Добрый день"),
        ("2021-12-21 18:00:00", "Добрый вечер"),
        ("2021-12-21 22:59:59", "Добрый вечер"),
        ("2021-12-21 23:00:00", "Доброй ночи"),
        ("2021-12-21 05:59:59", "Доброй ночи"),
    ],
)
def test_get_greeting(time, expected):
    assert views.get_greeting(datetime.strptime(time, "%Y-%m-%d %H:%M:%S")) == expected


@patch("src.views.get_stock_prices", return_value=[{"stock": "AAPL", "price": 150.12}])
@patch("src.views.get_currency_rates", return_value=[{"currency": "USD", "rate": 73.21}])
def test_main_page_structure(mock_rates, mock_stocks):
    answer = views.main_page("2021-12-21 15:00:00", make_df())
    data = json.loads(answer)
    assert data["greeting"] == "Добрый день"
    assert data["currency_rates"] == [{"currency": "USD", "rate": 73.21}]
    assert data["stock_prices"] == [{"stock": "AAPL", "price": 150.12}]


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_main_page_top_transactions(mock_rates, mock_stocks):
    data = json.loads(views.main_page("2021-12-21 15:00:00", make_df()))
    top = data["top_transactions"]
    assert len(top) == 5
    amounts = [tx["amount"] for tx in top]
    assert amounts == sorted(amounts, reverse=True)
    assert all(re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", tx["date"]) for tx in top)
    assert all({"date", "amount", "category", "description"} <= set(tx) for tx in top)


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_main_page_cards(mock_rates, mock_stocks):
    data = json.loads(views.main_page("2021-12-21 15:00:00", make_df()))
    cards = {card["last_digits"]: card for card in data["cards"]}
    assert cards["5814"]["total_spent"] == 100.0
    assert cards["5814"]["cashback"] == 1.0


@patch("src.views.get_stock_prices", return_value=[{"stock": "AAPL", "price": 1.0}])
@patch("src.views.get_currency_rates", return_value=[{"currency": "USD", "rate": 1.0}])
def test_events_page_structure(mock_rates, mock_stocks):
    answer = views.events_page("2021-12-21", "M", make_df())
    data = json.loads(answer)
    assert set(data) == {"expenses", "income", "currency_rates", "stock_prices"}
    assert set(data["expenses"]) == {"total_amount", "main", "transfers_and_cash"}
    assert set(data["income"]) == {"total_amount", "main"}


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_events_page_expenses(mock_rates, mock_stocks):
    df = make_df()
    data = json.loads(views.events_page("2021-12-21", "M", df))
    assert data["expenses"]["total_amount"] == 14316
    cats = [item["category"] for item in data["expenses"]["main"]]
    assert "ЖКХ" in cats
    assert all(isinstance(item["amount"], int) for item in data["expenses"]["main"])


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_events_page_income(mock_rates, mock_stocks):
    data = json.loads(views.events_page("2021-12-21", "M", make_df()))
    assert data["income"]["total_amount"] == 2901


@patch("src.views.get_stock_prices", return_value=[])
@patch("src.views.get_currency_rates", return_value=[])
def test_events_page_periods(mock_rates, mock_stocks):
    df = make_df()
    for period in ("W", "M", "Y", "ALL"):
        data = json.loads(views.events_page("2021-12-21", period, df))
        assert "expenses" in data and "income" in data
