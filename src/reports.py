import json
import logging
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from src.utils import filter_transactions_by_range

logger = logging.getLogger(__name__)

DAY_NAMES = {
    0: "Понедельник",
    1: "Вторник",
    2: "Среда",
    3: "Четверг",
    4: "Пятница",
    5: "Суббота",
    6: "Воскресенье",
}


def report_to_file(filename: Optional[str] = None) -> Callable:
    """Декоратор: записывает результат функции-отчёта в файл."""

    def decorator(func: Callable) -> Callable:
        default_name = f"{func.__name__}_report"

        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            out_name = filename or default_name
            path = Path(out_name)
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                if isinstance(result, pd.DataFrame):
                    target = path if path.suffix == ".xlsx" else path.with_suffix(".xlsx")
                    result.to_excel(target, index=False)
                else:
                    target = path if path.suffix else path.with_suffix(".json")
                    with open(target, "w", encoding="utf-8") as f:
                        json.dump(result, f, ensure_ascii=False, indent=2)
                logger.info("Отчёт %s записан в файл %s", func.__name__, target)
            except (OSError, ValueError) as exc:
                logger.error("Не удалось записать отчёт в файл %s: %s", out_name, exc)
            return result

        return wrapper

    return decorator


def _resolve_date(date: Optional[str]) -> datetime:
    """Преобразует строку в дату. Без даты берётся текущая."""
    if date is None:
        return datetime.now()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(date, fmt)
        except ValueError:
            continue
    raise ValueError(f"Неизвестный формат даты: {date!r}")


def _last_three_months(df: pd.DataFrame, date: Optional[str]) -> pd.DataFrame:
    """Возвращает траты за последние три месяца от переданной даты."""
    end = pd.Timestamp(_resolve_date(date))
    start = end - pd.DateOffset(months=3)
    expenses = df[(df["Сумма платежа"] < 0)].copy()
    expenses = filter_transactions_by_range(expenses, start, end.replace(hour=23, minute=59, second=59))
    expenses["amount"] = expenses["Сумма платежа"].abs()
    return expenses


@report_to_file()
def spending_by_category(
    transactions: pd.DataFrame, category: str, date: Optional[str] = None
) -> pd.DataFrame:
    """Траты по заданной категории за последние три месяца от даты (по умолчанию — текущая)."""
    end = pd.Timestamp(_resolve_date(date))
    start = end - pd.DateOffset(months=3)
    mask = (
        (transactions["Категория"] == category)
        & (transactions["Сумма платежа"] < 0)
        & (transactions["Дата операции"] >= start)
        & (transactions["Дата операции"] <= end.replace(hour=23, minute=59, second=59))
    )
    result = transactions.loc[mask].copy()
    logger.info("Траты по категории '%s': %d транзакций", category, len(result))
    return result.reset_index(drop=True)


@report_to_file()
def spending_by_weekday(transactions: pd.DataFrame, date: Optional[str] = None) -> pd.DataFrame:
    """Средние траты в каждый день недели за последние три месяца."""
    window = _last_three_months(transactions, date)
    window["day_of_week"] = window["Дата операции"].dt.day_of_week.map(DAY_NAMES)
    result = window.groupby("day_of_week")["amount"].mean().round(2)
    result = result.reindex(list(DAY_NAMES.values()))
    logger.info("Средние траты по дням недели рассчитаны")
    return result.rename("Средние траты").to_frame()


@report_to_file()
def spending_by_workday(transactions: pd.DataFrame, date: Optional[str] = None) -> pd.DataFrame:
    """Средние траты в рабочий и в выходной день за последние три месяца."""
    window = _last_three_months(transactions, date)
    window["Тип дня"] = window["Дата операции"].dt.day_of_week.apply(
        lambda wd: "Выходной" if wd >= 5 else "Рабочий"
    )
    result = window.groupby("Тип дня")["amount"].mean().round(2)
    result = result.reindex(["Рабочий", "Выходной"]).dropna()
    logger.info("Средние траты в рабочий/выходной день рассчитаны")
    return result.rename("Средние траты").to_frame()
