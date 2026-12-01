"""Тесты для приложения «Бронирование мест в кинотеатре»."""

from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app import CinemaBookingApp
from models import (
    FORMAT_2D,
    FORMAT_3D,
    HALL_ROWS,
    HALL_SEATS_PER_ROW,
    SEAT_COLOR_BOOKED,
    SEAT_COLOR_FREE,
    SEAT_COLOR_SELECTED,
    SEAT_COLOR_UNAVAILABLE,
    STATUS_ACTIVE,
    STATUS_CANCELLED,
    SURCHARGE_3D_PER_TICKET,
    UNAVAILABLE_SEATS,
    Booking,
    calculate_ticket_pricing,
    filter_bookings,
    generate_booking_id,
    get_booked_seats_for_session,
    get_default_movies,
    load_bookings_csv,
    save_bookings_csv,
    validate_booking_form,
)


class ModelsTestCase(unittest.TestCase):
    def test_movies_catalog_has_at_least_five(self) -> None:
        movies = get_default_movies()
        self.assertGreaterEqual(len(movies), 5)
        for movie in movies:
            self.assertTrue(movie.title)
            self.assertTrue(movie.genre)
            self.assertGreater(movie.duration_minutes, 0)
            self.assertTrue(movie.age_rating)
            self.assertGreater(movie.ticket_price, 0)
            self.assertGreaterEqual(len(movie.sessions), 1)

    def test_price_calculation_categories_and_3d(self) -> None:
        adult_2d = calculate_ticket_pricing(1000.0, 2, "Взрослый билет", FORMAT_2D)
        self.assertEqual(adult_2d.final_total, 2000.0)

        child_2d = calculate_ticket_pricing(1000.0, 2, "Детский билет", FORMAT_2D)
        self.assertEqual(child_2d.discount_percent, 30)
        self.assertEqual(child_2d.discount_amount, 600.0)
        self.assertEqual(child_2d.final_total, 1400.0)

        student_3d = calculate_ticket_pricing(1000.0, 2, "Студенческий билет", FORMAT_3D)
        self.assertEqual(student_3d.discount_percent, 20)
        self.assertEqual(student_3d.surcharge_amount, 2 * SURCHARGE_3D_PER_TICKET)
        self.assertEqual(student_3d.final_total, 2000.0 - 400.0 + 2 * SURCHARGE_3D_PER_TICKET)

        senior_2d = calculate_ticket_pricing(1000.0, 1, "Пенсионный билет", FORMAT_2D)
        self.assertEqual(senior_2d.discount_percent, 25)
        self.assertEqual(senior_2d.final_total, 750.0)

    def test_validation_rules(self) -> None:
        base_kwargs = dict(
            visitor_name="Иванов Иван",
            phone="+7 (701) 123-45-67",
            email="ivan@example.com",
            visitors_count=2,
            movie_title="Дюна: Часть третья",
            visit_date="01.12.2026",
            session_time="18:00",
            selected_seats=[(3, 4), (3, 5)],
        )
        self.assertIsNone(validate_booking_form(**base_kwargs))

        self.assertIsNotNone(validate_booking_form(**{**base_kwargs, "visitor_name": " "}))
        self.assertIsNotNone(validate_booking_form(**{**base_kwargs, "phone": "123"}))
        self.assertIsNotNone(validate_booking_form(**{**base_kwargs, "email": "bad-email"}))
        self.assertIsNotNone(validate_booking_form(**{**base_kwargs, "selected_seats": []}))
        self.assertIsNotNone(validate_booking_form(**{**base_kwargs, "selected_seats": [(3, 4)]}))

    def test_csv_roundtrip_and_filtering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_file = Path(tmp_dir) / "bookings.csv"
            bookings = [
                Booking(
                    booking_id="BK-20261201-0001",
                    visitor_name="Алиев Тимур",
                    phone="+7 701 111 22 33",
                    email="timur@example.com",
                    visitors_count=2,
                    movie_title="Дюна: Часть третья",
                    visit_date="01.12.2026",
                    session_time="18:00",
                    screen_format=FORMAT_3D,
                    language="Русский",
                    ticket_category="Взрослый билет",
                    seats=[(4, 5), (4, 6)],
                    ticket_price=1200.0,
                    discount_percent=0,
                    discount_amount=0.0,
                    surcharge_amount=500.0,
                    total_price=2900.0,
                    status=STATUS_ACTIVE,
                ),
                Booking(
                    booking_id="BK-20261201-0002",
                    visitor_name="Смирнова Ольга",
                    phone="+7 702 444 55 66",
                    email="olga@example.com",
                    visitors_count=1,
                    movie_title="Головоломка 3",
                    visit_date="02.12.2026",
                    session_time="12:00",
                    screen_format=FORMAT_2D,
                    language="Русский",
                    ticket_category="Студенческий билет",
                    seats=[(2, 3)],
                    ticket_price=900.0,
                    discount_percent=20,
                    discount_amount=180.0,
                    surcharge_amount=0.0,
                    total_price=720.0,
                    status=STATUS_CANCELLED,
                ),
            ]
            save_bookings_csv(csv_file, bookings)
            loaded = load_bookings_csv(csv_file)
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0].seats, [(4, 5), (4, 6)])
            self.assertEqual(loaded[1].status, STATUS_CANCELLED)

            booked = get_booked_seats_for_session(loaded, "Дюна: Часть третья", "01.12.2026", "18:00")
            self.assertEqual(booked, {(4, 5), (4, 6)})
            # Отменённая бронь не блокирует место
            booked_cancelled = get_booked_seats_for_session(loaded, "Головоломка 3", "02.12.2026", "12:00")
            self.assertEqual(booked_cancelled, set())

            self.assertEqual(len(filter_bookings(loaded, search_query="тимур")), 1)
            self.assertEqual(len(filter_bookings(loaded, status_filter=STATUS_CANCELLED)), 1)
            self.assertEqual(generate_booking_id(loaded), generate_booking_id(loaded))
            self.assertNotIn(generate_booking_id(loaded), {b.booking_id for b in loaded})


class CinemaAppGUITestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.csv_path = Path(self.tmp_dir.name) / "bookings.csv"
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = CinemaBookingApp(self.root, csv_path=self.csv_path)
        self.root.update_idletasks()

    def tearDown(self) -> None:
        self.root.destroy()
        self.tmp_dir.cleanup()

    def test_window_and_hall_grid(self) -> None:
        self.assertEqual(self.root.title(), "Бронирование мест в кинотеатре")
        min_w, min_h = self.root.minsize()
        self.assertGreaterEqual(min_w, 900)
        self.assertGreaterEqual(min_h, 650)

        self.assertEqual(len(self.app.seat_buttons), HALL_ROWS * HALL_SEATS_PER_ROW)
        for seat in UNAVAILABLE_SEATS:
            self.assertEqual(self.app.seat_buttons[seat].cget("bg"), SEAT_COLOR_UNAVAILABLE)
        self.assertEqual(self.app.seat_buttons[(4, 5)].cget("bg"), SEAT_COLOR_FREE)

    @patch("app.messagebox.askyesno", return_value=True)
    @patch("app.messagebox.showinfo")
    @patch("app.messagebox.showwarning")
    @patch("app.messagebox.showerror")
    def test_booking_cancel_edit_and_reload_flow(
        self,
        mock_err: object,
        mock_warn: object,
        mock_info: object,
        mock_ask: object,
    ) -> None:
        # Заполняем форму
        self.app.visitor_name_var.set("Петров Пётр")
        self.app.phone_var.set("+7 (705) 999-88-77")
        self.app.email_var.set("petrov@mail.ru")
        self.app.visitors_count_var.set(2)
        self.app.category_var.set("Студенческий билет")
        self.app.format_var.set(FORMAT_3D)

        # Выбираем 2 места и проверяем, что 3-е не выбирается
        self.app._on_seat_clicked(4, 5)
        self.app._on_seat_clicked(4, 6)
        self.app._on_seat_clicked(4, 7)
        self.assertEqual(self.app.selected_seats, [(4, 5), (4, 6)])
        self.assertEqual(self.app.seat_buttons[(4, 5)].cget("bg"), SEAT_COLOR_SELECTED)

        # Повторное нажатие снимает выбор, потом выбираем снова
        self.app._on_seat_clicked(4, 6)
        self.assertEqual(self.app.selected_seats, [(4, 5)])
        self.assertEqual(self.app.seat_buttons[(4, 6)].cget("bg"), SEAT_COLOR_FREE)
        self.app._on_seat_clicked(4, 6)

        # Оформляем бронь
        self.app._on_submit_booking()
        self.assertEqual(len(self.app.bookings), 1)
        booking_id = self.app.bookings[0].booking_id
        self.assertEqual(self.app.seat_buttons[(4, 5)].cget("bg"), SEAT_COLOR_BOOKED)
        self.assertEqual(self.app.seat_buttons[(4, 6)].cget("bg"), SEAT_COLOR_BOOKED)
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.assertTrue(self.csv_path.exists())

        # Проверяем восстановление после перезапуска окна из того же CSV
        root2 = tk.Tk()
        root2.withdraw()
        app2 = CinemaBookingApp(root2, csv_path=self.csv_path)
        root2.update_idletasks()
        self.assertEqual(len(app2.bookings), 1)
        self.assertEqual(app2.seat_buttons[(4, 5)].cget("bg"), SEAT_COLOR_BOOKED)
        root2.destroy()

        # Редактирование брони (добавим комментарий имени)
        self.app.tree.selection_set(booking_id)
        self.app._on_edit_booking()
        self.assertEqual(self.app.editing_booking_id, booking_id)
        self.app.visitor_name_var.set("Петров Пётр Сергеевич")
        self.app._on_submit_booking()
        self.assertEqual(self.app.bookings[0].visitor_name, "Петров Пётр Сергеевич")

        # Отмена брони освобождает места
        self.app.tree.selection_set(booking_id)
        self.app._on_cancel_booking()
        self.assertEqual(self.app.bookings[0].status, STATUS_CANCELLED)
        self.assertEqual(self.app.seat_buttons[(4, 5)].cget("bg"), SEAT_COLOR_FREE)
        self.assertEqual(self.app.seat_buttons[(4, 6)].cget("bg"), SEAT_COLOR_FREE)

        # Фильтр и сброс фильтра
        self.app.filter_status_var.set(STATUS_ACTIVE)
        self.app._refresh_bookings_table()
        self.assertEqual(len(self.app.tree.get_children()), 0)
        self.app._reset_filters()
        self.assertEqual(len(self.app.tree.get_children()), 1)


if __name__ == "__main__":
    unittest.main()
