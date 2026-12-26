import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from src import reports
from src.reports import report_to_file, spending_by_category, spending_by_weekday, spending_by_workday


def make_df():
    dates = pd.to_datetime(
        [
            "2021-12-20",
            "2021-12-21",
            "2021-12-25",
            "2021-12-26",
            "2021-08-01",
        ]
    )
    return pd.DataFrame(
        {
            "Дата операции": dates,
            "Сумма платежа": [-100.0, -200.0, -50.0, -150.0, -999.0],
            "Категория": ["Супермаркеты", "Фастфуд", "Супермаркеты", "Фастфуд", "Супермаркеты"],
            "Описание": ["Лента", "Мак", "Пятёрочка", "Бургер", "Старая"],
        }
    )


def test_spending_by_category():
    result = spending_by_category(make_df(), "Супермаркеты", "2021-12-25")
    assert len(result) == 2
    assert (result["Категория"] == "Супермаркеты").all()


def test_spending_by_category_default_date():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime([datetime.now().strftime("%Y-%m-%d")]),
            "Сумма платежа": [-100.0],
            "Категория": ["Супермаркеты"],
            "Описание": ["Лента"],
        }
    )
    result = spending_by_category(df, "Супермаркеты")
    assert len(result) == 1


def test_spending_by_weekday():
    result = spending_by_weekday(make_df(), "2021-12-21")
    assert list(result.columns) == ["Средние траты"]
    assert result.loc["Понедельник", "Средние траты"] == 100.0


def test_spending_by_workday():
    result = spending_by_workday(make_df(), "2021-12-26")
    assert result.loc["Рабочий", "Средние траты"] == 150.0
    assert result.loc["Выходной", "Средние траты"] == 100.0


def test_decorator_without_parameter(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    @report_to_file()
    def sample_report():
        return {"total": 100}

    assert sample_report() == {"total": 100}
    assert (tmp_path / "sample_report_report.json").exists()


def test_decorator_with_parameter(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    @report_to_file("my_custom_report.json")
    def sample_report():
        return {"total": 200}

    sample_report()
    content = json.loads((tmp_path / "my_custom_report.json").read_text(encoding="utf-8"))
    assert content == {"total": 200}


def test_decorator_writes_dataframe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    df = make_df()
    result = spending_by_weekday(df, "2021-12-26")
    assert result is not None
    assert (tmp_path / "spending_by_weekday_report.xlsx").exists()
