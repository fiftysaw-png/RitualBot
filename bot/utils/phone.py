import re

PHONE_PROMPT = (
    "Введите номер телефона — 10 цифр без кода страны\n"
    "(например 9123456789 или +7 912 345-67-89):"
)
PHONE_INVALID = (
    "Некорректный номер. Нужны ровно 10 цифр российского абонента "
    "(можно с +7, 8 или пробелами/дефисами)."
)


def parse_ru_phone(text: str) -> str | None:
    """Возвращает 10 цифр номера или None."""
    digits = re.sub(r"\D", "", text.strip())
    if len(digits) == 11 and digits[0] in "78":
        digits = digits[1:]
    if len(digits) != 10 or not digits.isdigit():
        return None
    return digits


def format_ru_phone(digits: str) -> str:
    """Отображение: +7 (XXX) XXX-XX-XX."""
    if len(digits) != 10:
        return digits
    return f"+7 ({digits[0:3]}) {digits[3:6]}-{digits[6:8]}-{digits[8:10]}"
