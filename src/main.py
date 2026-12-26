import json
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.reports import spending_by_category, spending_by_weekday, spending_by_workday
from src.services import (
    investment_bank,
    profitable_cashback_categories,
    search_by_phone,
    search_transfers_to_individuals,
    simple_search,
)
from src.utils import read_transactions_excel
from src.views import events_page, main_page

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    """Настраивает запись логов в файл logs/app.log и вывод в консоль."""
    log_dir = Path(__file__).resolve().parents[1] / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "app.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def main() -> None:
    setup_logging()
    transactions = read_transactions_excel()
    date_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_str = date_time[:10]

    logger.info("=== Страница «Главная» ===")
    print(main_page(date_time, transactions))

    logger.info("=== Страница «События» ===")
    print(events_page(date_str, "M", transactions))

    logger.info("=== Сервис «Выгодные категории повышенного кешбэка» ===")
    print(profitable_cashback_categories(transactions, int(date_time[:4]), int(date_time[5:7])))

    logger.info("=== Инвесткопилка ===")
    print(json.dumps({"month": date_time[:7], "saved": investment_bank(date_time[:7], [], 50)}, ensure_ascii=False))

    logger.info("=== Сервис «Простой поиск» ===")
    print(simple_search("колхоз", transactions))

    logger.info("=== Поиск по телефонным номерам ===")
    print(search_by_phone(transactions))

    logger.info("=== Поиск переводов физическим лицам ===")
    print(search_transfers_to_individuals(transactions))

    logger.info("=== Отчёт: траты по категории ===")
    print(spending_by_category(transactions, "Супермаркеты", date_str).head().to_string())


if __name__ == "__main__":
    main()
