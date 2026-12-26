"""Тесты модуля utils: чтение файла, фильтрация, настройки, API-запросы."""
import json
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src import utils


def test_read_transactions_excel_returns_data():
    df = utils.read_transactions_excel(utils.DEFAULT_DATA_FILE)
    assert not df.empty
    assert "Дата операции" in df.columns
    assert "Сумма платежа" in df.columns


def test_read_transactions_excel_skips_failed():
    df = utils.read_transactions_excel(utils.DEFAULT_DATA_FILE)
    assert (df["Статус"] == "OK").all()


def test_read_transactions_excel_missing_file(caplog):
    df = utils.read_transactions_excel("no_such_file.xls")
    assert df.empty


def test_filter_transactions_by_range():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-01", "2021-12-15", "2022-01-01"]),
            "Сумма платежа": [-100.0, 200.0, -50.0],
        }
    )
    filtered = utils.filter_transactions_by_range(
        df, pd.Timestamp("2021-12-01"), pd.Timestamp("2021-12-31 23:59:59")
    )
    assert len(filtered) == 2


def test_filter_transactions_by_range_empty():
    empty = pd.DataFrame({"Дата операции": [], "Сумма платежа": []})
    assert utils.filter_transactions_by_range(empty, "2021-01-01", "2021-12-31").empty


def test_load_user_settings(tmp_path):
    file = tmp_path / "settings.json"
    file.write_text(json.dumps({"user_currencies": ["USD"], "user_stocks": ["AAPL"]}), encoding="utf-8")
    settings = utils.load_user_settings(file)
    assert settings == {"user_currencies": ["USD"], "user_stocks": ["AAPL"]}


def test_load_user_settings_missing_file(tmp_path):
    settings = utils.load_user_settings(tmp_path / "no_such.json")
    assert "user_currencies" in settings and "user_stocks" in settings


def test_get_currency_rates_success():
    response = MagicMock()
    response.json.return_value = {"rates": {"RUB": 1.0, "USD": 80.0}}
    with patch.object(utils.requests, "get", return_value=response):
        rates = utils.get_currency_rates(["USD"])
    assert rates == [{"currency": "USD", "rate": 80.0}]


def test_get_currency_rates_api_error():
    with patch.object(utils.requests, "get", side_effect=utils.requests.RequestException("fail")):
        rates = utils.get_currency_rates(["USD"])
    assert rates[0]["currency"] == "USD"
    assert rates[0]["rate"] > 0


def test_get_stock_prices_success():
    response = MagicMock()
    response.text = "Symbol,Date,Time,Open,High,Low,Close,Volume\nAAPL.US,2021-12-20,22:00:00,1.0,1.0,1.0,150.12,100"
    with patch.object(utils.requests, "get", return_value=response):
        prices = utils.get_stock_prices(["AAPL"])
    assert prices == [{"stock": "AAPL", "price": 150.12}]


def test_get_stock_prices_api_error():
    with patch.object(utils.requests, "get", side_effect=utils.requests.RequestException("fail")):
        prices = utils.get_stock_prices(["AAPL"])
    assert prices[0]["stock"] == "AAPL"
    assert prices[0]["price"] > 0


def test_serialize_transactions():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-20"]),
            "Сумма платежа": [-100.5],
            "Категория": ["Супермаркеты"],
            "Описание": ["Лента"],
        }
    )
    data = utils.serialize_transactions(df)
    assert data == [
        {"date": "20.12.2021", "amount": -100.5, "category": "Супермаркеты", "description": "Лента"}
    ]
