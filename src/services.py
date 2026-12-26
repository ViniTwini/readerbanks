import json
import logging
import re
from typing import Any, Dict, List

import pandas as pd

logger = logging.getLogger(__name__)

PHONE_PATTERN = re.compile(
    r"(?:\+7|8)[\s\-\(\)]*\d{2,3}[\s\-\(\)]*\d{2,3}[\s\-\(\)]*\d{2}[\s\-\(\)]*\d{2}"
)
PERSON_PATTERN = re.compile(r"[А-ЯЁ][а-яё]+\s[А-ЯЁ]\.")


def profitable_cashback_categories(
    data: pd.DataFrame, year: int, month: int
) -> str:
    """Возвращает JSON с кешбэком по каждой категории за указанный месяц года."""
    if data.empty:
        return json.dumps({}, ensure_ascii=False)
    expenses = data[
        (data["Сумма платежа"] < 0)
        & (data["Дата операции"].dt.year == year)
        & (data["Дата операции"].dt.month == month)
    ].copy()
    if expenses.empty:
        logger.info("За %d-%02d нет трат для анализа кешбэка", year, month)
        return json.dumps({}, ensure_ascii=False)

    spending = expenses.groupby("Категория")["Сумма платежа"].sum().abs()
    # элементы функционального программирования: map + sorted по значению кешбэка
    pairs = sorted(
        map(lambda item: (item[0], round(item[1] / 100, 2)), spending.items()),
        key=lambda item: item[1],
        reverse=True,
    )
    result: Dict[str, float] = dict(pairs)
    logger.info("Анализ кешбэка за %d-%02d: %d категорий", year, month, len(result))
    return json.dumps(result, ensure_ascii=False, indent=2)


def investment_bank(month: str, transactions: List[Dict[str, Any]], limit: int) -> float:
    """
    Инвесткопилка: сумма, которую удалось бы отложить за месяц округлением трат до limit.
    """
    if limit <= 0:
        raise ValueError("Порог округления должен быть положительным числом")
    # filter + reduce: классический функциональный набор
    month_transactions = list(
        filter(lambda tx: str(tx.get("Дата операции", ""))[:7] == month, transactions)
    )
    saved = sum(
        map(
            lambda tx: round(
                -(-abs(float(tx["Сумма операции"])) // limit) * limit
                - abs(float(tx["Сумма операции"])),
                2,
            ),
            month_transactions,
        )
    )
    logger.info("Инвесткопилка %s: отложено %.2f по %d операциям", month, saved, len(month_transactions))
    return round(saved, 2)


def simple_search(search_string: str, transactions: pd.DataFrame) -> str:
    """Поиск транзакций по подстроке в описании или категории без учёта регистра."""
    query = search_string.strip().lower()
    if not query:
        return json.dumps([], ensure_ascii=False)
    from src.utils import serialize_transactions

    mask = transactions["Описание"].fillna("").str.lower().str.contains(
        query, regex=False
    ) | transactions["Категория"].fillna("").str.lower().str.contains(query, regex=False)
    result = transactions.loc[mask]
    logger.info("Поиск '%s': найдено %d транзакций", search_string, len(result))
    return json.dumps(serialize_transactions(result), ensure_ascii=False, indent=2)


def search_by_phone(transactions: pd.DataFrame) -> str:
    """Возвращает транзакции, в описании которых есть мобильные номера."""
    from src.utils import serialize_transactions

    mask = transactions["Описание"].fillna("").str.contains(PHONE_PATTERN, regex=True)
    result = transactions.loc[mask]
    logger.info("Поиск по телефонам: найдено %d транзакций", len(result))
    return json.dumps(serialize_transactions(result), ensure_ascii=False, indent=2)


def search_transfers_to_individuals(transactions: pd.DataFrame) -> str:
    """Возвращает переводы физлицам: категория «Переводы», в описании имя и первая буква фамилии."""
    from src.utils import serialize_transactions

    mask = (transactions["Категория"] == "Переводы") & transactions["Описание"].fillna("").str.contains(
        PERSON_PATTERN, regex=True
    )
    result = transactions.loc[mask]
    logger.info("Переводы физлицам: найдено %d транзакций", len(result))
    return json.dumps(serialize_transactions(result), ensure_ascii=False, indent=2)
