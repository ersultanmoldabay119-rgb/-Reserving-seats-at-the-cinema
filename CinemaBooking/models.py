"""Модели данных, бизнес-логика, валидация и работа с CSV для системы бронирования кинотеатра."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

HALL_ROWS = 8
HALL_SEATS_PER_ROW = 10

# Недоступные (служебные) места в зале, чтобы на схеме присутствовал серый статус
UNAVAILABLE_SEATS: frozenset[tuple[int, int]] = frozenset({
    (1, 1),
    (1, 10),
    (8, 1),
    (8, 10),
})

SEAT_COLOR_FREE = "#4CAF50"
SEAT_COLOR_SELECTED = "#FDD835"
SEAT_COLOR_BOOKED = "#E53935"
SEAT_COLOR_UNAVAILABLE = "#9E9E9E"

STATUS_ACTIVE = "Активно"
STATUS_CANCELLED = "Отменено"

FORMAT_2D = "2D"
FORMAT_3D = "3D"
SURCHARGE_3D_PER_TICKET = 250.0

TICKET_CATEGORIES: dict[str, int] = {
    "Детский билет": 30,
    "Студенческий билет": 20,
    "Взрослый билет": 0,
    "Пенсионный билет": 25,
}

CSV_COLUMNS = [
    "booking_id",
    "visitor_name",
    "phone",
    "email",
    "visitors_count",
    "movie_title",
    "visit_date",
    "session_time",
    "screen_format",
    "language",
    "ticket_category",
    "seats",
    "ticket_price",
    "discount_percent",
    "discount_amount",
    "surcharge_amount",
    "total_price",
    "status",
]

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_ALLOWED_REGEX = re.compile(r"^[+\d\s()\-]+$")


@dataclass(frozen=True)
class Movie:
    """Описание фильма и его доступных сеансов."""

    title: str
    genre: str
    duration_minutes: int
    age_rating: str
    ticket_price: float
    sessions: tuple[str, ...]
    formats: tuple[str, ...]
    languages: tuple[str, ...]


@dataclass(frozen=True)
class PriceBreakdown:
    """Результат расчёта стоимости билетов."""

    ticket_price: float
    seat_count: int
    base_total: float
    discount_percent: int
    discount_amount: float
    surcharge_per_ticket: float
    surcharge_amount: float
    final_total: float


@dataclass
class Booking:
    """Запись о бронировании билетов в кинотеатре."""

    booking_id: str
    visitor_name: str
    phone: str
    email: str
    visitors_count: int
    movie_title: str
    visit_date: str
    session_time: str
    screen_format: str
    language: str
    ticket_category: str
    seats: list[tuple[int, int]]
    ticket_price: float
    discount_percent: int
    discount_amount: float
    surcharge_amount: float
    total_price: float
    status: str = STATUS_ACTIVE

    def seats_display(self) -> str:
        """Возвращает человекочитаемую строку выбранных мест."""
        return format_seats(self.seats)

    def seats_csv(self) -> str:
        """Сериализует места для сохранения в CSV."""
        return ";".join(f"{r}-{s}" for r, s in sorted(self.seats))

    def to_csv_row(self) -> dict[str, str]:
        """Преобразует бронирование в словарь для csv.DictWriter."""
        return {
            "booking_id": self.booking_id,
            "visitor_name": self.visitor_name,
            "phone": self.phone,
            "email": self.email,
            "visitors_count": str(self.visitors_count),
            "movie_title": self.movie_title,
            "visit_date": self.visit_date,
            "session_time": self.session_time,
            "screen_format": self.screen_format,
            "language": self.language,
            "ticket_category": self.ticket_category,
            "seats": self.seats_csv(),
            "ticket_price": f"{self.ticket_price:.2f}",
            "discount_percent": str(self.discount_percent),
            "discount_amount": f"{self.discount_amount:.2f}",
            "surcharge_amount": f"{self.surcharge_amount:.2f}",
            "total_price": f"{self.total_price:.2f}",
            "status": self.status,
        }

    @classmethod
    def from_csv_row(cls, row: dict[str, str]) -> Booking:
        """Создаёт объект Booking из строки CSV."""
        return cls(
            booking_id=row["booking_id"].strip(),
            visitor_name=row["visitor_name"].strip(),
            phone=row["phone"].strip(),
            email=row["email"].strip(),
            visitors_count=int(row["visitors_count"]),
            movie_title=row["movie_title"].strip(),
            visit_date=row["visit_date"].strip(),
            session_time=row["session_time"].strip(),
            screen_format=row["screen_format"].strip(),
            language=row["language"].strip(),
            ticket_category=row["ticket_category"].strip(),
            seats=parse_seats_csv(row["seats"]),
            ticket_price=float(row["ticket_price"]),
            discount_percent=int(row["discount_percent"]),
            discount_amount=float(row["discount_amount"]),
            surcharge_amount=float(row["surcharge_amount"]),
            total_price=float(row["total_price"]),
            status=row.get("status", STATUS_ACTIVE).strip() or STATUS_ACTIVE,
        )


def get_default_movies() -> list[Movie]:
    """Возвращает каталог доступных фильмов (минимум 5)."""
    return [
        Movie(
            title="Дюна: Часть третья",
            genre="Фантастика / Приключения",
            duration_minutes=165,
            age_rating="12+",
            ticket_price=1200.0,
            sessions=("10:30", "14:15", "18:00", "21:30"),
            formats=(FORMAT_2D, FORMAT_3D),
            languages=("Русский", "Английский (субтитры)"),
        ),
        Movie(
            title="Интерстеллар: Возвращение",
            genre="Научная фантастика / Драма",
            duration_minutes=169,
            age_rating="12+",
            ticket_price=1100.0,
            sessions=("11:00", "15:20", "19:45"),
            formats=(FORMAT_2D, FORMAT_3D),
            languages=("Русский", "Казахский", "Английский (субтитры)"),
        ),
        Movie(
            title="Головоломка 3",
            genre="Мультфильм / Семейный",
            duration_minutes=102,
            age_rating="6+",
            ticket_price=900.0,
            sessions=("09:45", "12:00", "14:30", "16:50"),
            formats=(FORMAT_2D, FORMAT_3D),
            languages=("Русский", "Казахский"),
        ),
        Movie(
            title="Тайна старого маяка",
            genre="Детектив / Триллер",
            duration_minutes=128,
            age_rating="16+",
            ticket_price=1000.0,
            sessions=("13:10", "17:20", "20:40", "22:50"),
            formats=(FORMAT_2D,),
            languages=("Русский", "Английский (субтитры)"),
        ),
        Movie(
            title="Последний самурай: Легенда",
            genre="Боевик / Исторический",
            duration_minutes=144,
            age_rating="18+",
            ticket_price=1300.0,
            sessions=("16:00", "19:10", "22:15"),
            formats=(FORMAT_2D, FORMAT_3D),
            languages=("Русский", "Казахский"),
        ),
        Movie(
            title="Мелодия осеннего города",
            genre="Романтическая комедия",
            duration_minutes=112,
            age_rating="12+",
            ticket_price=950.0,
            sessions=("11:30", "15:00", "18:30"),
            formats=(FORMAT_2D,),
            languages=("Русский", "Казахский"),
        ),
    ]


def get_available_dates(days_ahead: int = 7) -> list[str]:
    """Возвращает список дат посещения в формате ДД.ММ.ГГГГ."""
    today = date.today()
    return [(today + timedelta(days=i)).strftime("%d.%m.%Y") for i in range(days_ahead)]


def format_seats(seats: Iterable[tuple[int, int]]) -> str:
    """Форматирует список мест (ряд, место) в читаемый вид."""
    sorted_seats = sorted(seats)
    if not sorted_seats:
        return "не выбраны"
    return ", ".join(f"Р{r}-М{s}" for r, s in sorted_seats)


def parse_seats_csv(raw: str) -> list[tuple[int, int]]:
    """Разбирает строку вида '1-2;1-3' в список кортежей (ряд, место)."""
    result: list[tuple[int, int]] = []
    for token in raw.split(";"):
        token = token.strip()
        if not token:
            continue
        row_str, seat_str = token.split("-")
        result.append((int(row_str), int(seat_str)))
    return result


def calculate_ticket_pricing(
    ticket_price: float,
    seat_count: int,
    ticket_category: str,
    screen_format: str,
) -> PriceBreakdown:
    """Рассчитывает базовую стоимость, скидку категории, доплату за 3D и итоговую сумму."""
    discount_percent = TICKET_CATEGORIES.get(ticket_category, 0)
    surcharge_per_ticket = SURCHARGE_3D_PER_TICKET if screen_format == FORMAT_3D else 0.0

    base_total = round(ticket_price * seat_count, 2)
    discount_amount = round(base_total * (discount_percent / 100.0), 2)
    surcharge_amount = round(surcharge_per_ticket * seat_count, 2)
    final_total = round(base_total - discount_amount + surcharge_amount, 2)

    return PriceBreakdown(
        ticket_price=ticket_price,
        seat_count=seat_count,
        base_total=base_total,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        surcharge_per_ticket=surcharge_per_ticket,
        surcharge_amount=surcharge_amount,
        final_total=final_total,
    )


def validate_phone(phone: str) -> bool:
    """Проверяет допустимость формата телефонного номера."""
    cleaned = phone.strip()
    if not cleaned or not PHONE_ALLOWED_REGEX.match(cleaned):
        return False
    digits = [ch for ch in cleaned if ch.isdigit()]
    return 10 <= len(digits) <= 15


def validate_email(email: str) -> bool:
    """Проверяет формат адреса электронной почты."""
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_date_str(date_str: str) -> bool:
    """Проверяет дату формата ДД.ММ.ГГГГ."""
    parts = date_str.strip().split(".")
    if len(parts) != 3:
        return False
    try:
        day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
        date(year, month, day)
        return True
    except ValueError:
        return False


def validate_booking_form(
    *,
    visitor_name: str,
    phone: str,
    email: str,
    visitors_count: int,
    movie_title: str,
    visit_date: str,
    session_time: str,
    selected_seats: list[tuple[int, int]],
) -> str | None:
    """Проверяет корректность формы перед бронированием. Возвращает текст ошибки или None."""
    if len(visitor_name.strip()) < 2:
        return "Поле «Ф. И. О. посетителя» не должно быть пустым (минимум 2 символа)."

    if not validate_phone(phone):
        return "Укажите корректный номер телефона (например: +7 (701) 123-45-67, от 10 до 15 цифр)."

    if not validate_email(email):
        return "Укажите корректный адрес электронной почты (например: user@example.com)."

    if not movie_title.strip():
        return "Выберите фильм из списка."

    if not visit_date.strip() or not validate_date_str(visit_date):
        return "Выберите или введите корректную дату посещения (ДД.ММ.ГГГГ)."

    if not session_time.strip():
        return "Выберите время сеанса."

    if visitors_count < 1:
        return "Количество посетителей должно быть не менее 1."

    if not selected_seats:
        return "Выберите хотя бы одно свободное место на схеме зала."

    if len(selected_seats) != visitors_count:
        return (
            f"Количество выбранных мест ({len(selected_seats)}) должно совпадать "
            f"с количеством посетителей ({visitors_count})."
        )

    return None


def generate_booking_id(existing_bookings: Iterable[Booking], prefix_date: date | None = None) -> str:
    """Генерирует уникальный номер бронирования формата BK-YYYYMMDD-NNNN."""
    existing_ids = {b.booking_id for b in existing_bookings}
    day_str = (prefix_date or date.today()).strftime("%Y%m%d")
    counter = 1
    while True:
        candidate = f"BK-{day_str}-{counter:04d}"
        if candidate not in existing_ids:
            return candidate
        counter += 1


def get_booked_seats_for_session(
    bookings: Iterable[Booking],
    movie_title: str,
    visit_date: str,
    session_time: str,
    exclude_booking_id: str | None = None,
) -> set[tuple[int, int]]:
    """Возвращает множество занятых мест для конкретного фильма, даты и времени."""
    booked: set[tuple[int, int]] = set()
    for booking in bookings:
        if booking.status != STATUS_ACTIVE:
            continue
        if exclude_booking_id and booking.booking_id == exclude_booking_id:
            continue
        if (
            booking.movie_title == movie_title
            and booking.visit_date == visit_date
            and booking.session_time == session_time
        ):
            booked.update(booking.seats)
    return booked


def filter_bookings(
    bookings: Iterable[Booking],
    *,
    search_query: str = "",
    movie_filter: str = "Все",
    date_filter: str = "Все",
    status_filter: str = "Все",
) -> list[Booking]:
    """Фильтрует бронирования по поисковой строке (номер брони / Ф. И. О.) и фильтрам."""
    query = search_query.strip().lower()
    result: list[Booking] = []
    for booking in bookings:
        if query:
            if query not in booking.booking_id.lower() and query not in booking.visitor_name.lower():
                continue
        if movie_filter != "Все" and booking.movie_title != movie_filter:
            continue
        if date_filter != "Все" and booking.visit_date != date_filter:
            continue
        if status_filter != "Все" and booking.status != status_filter:
            continue
        result.append(booking)
    return result


def save_bookings_csv(file_path: Path, bookings: Iterable[Booking]) -> None:
    """Сохраняет список бронирований в CSV-файл."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for booking in bookings:
            writer.writerow(booking.to_csv_row())


def load_bookings_csv(file_path: Path) -> list[Booking]:
    """Загружает бронирования из CSV-файла. Если файла нет — возвращает пустой список."""
    if not file_path.exists():
        return []
    loaded: list[Booking] = []
    with file_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row or not row.get("booking_id"):
                continue
            loaded.append(Booking.from_csv_row(row))
    return loaded
