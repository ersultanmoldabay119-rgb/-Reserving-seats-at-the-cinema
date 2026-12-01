"""Графическое приложение Tkinter для бронирования мест в кинотеатре."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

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
    TICKET_CATEGORIES,
    UNAVAILABLE_SEATS,
    Booking,
    Movie,
    calculate_ticket_pricing,
    filter_bookings,
    format_seats,
    generate_booking_id,
    get_available_dates,
    get_booked_seats_for_session,
    get_default_movies,
    load_bookings_csv,
    save_bookings_csv,
    validate_booking_form,
)


class CinemaBookingApp:
    """Главное окно и контроллер приложения «Бронирование мест в кинотеатре»."""

    def __init__(self, root: tk.Tk, csv_path: Path | None = None) -> None:
        self.root = root
        self.root.title("Бронирование мест в кинотеатре")
        self.root.geometry("1260x800")
        self.root.minsize(960, 680)

        self.csv_path = csv_path or (Path(__file__).resolve().parent / "bookings.csv")
        self.movies: list[Movie] = get_default_movies()
        self.movies_by_title: dict[str, Movie] = {m.title: m for m in self.movies}
        self.available_dates: list[str] = get_available_dates(7)

        self.bookings: list[Booking] = []
        self.selected_seats: list[tuple[int, int]] = []
        self.seat_buttons: dict[tuple[int, int], tk.Button] = {}
        self.seat_coords_by_widget: dict[tk.Button, tuple[int, int]] = {}
        self.editing_booking_id: str | None = None

        # Переменные формы посетителя
        self.visitor_name_var = tk.StringVar()
        self.phone_var = tk.StringVar()
        self.email_var = tk.StringVar()
        self.visitors_count_var = tk.IntVar(value=1)

        # Переменные фильма и сеанса
        self.movie_var = tk.StringVar()
        self.date_var = tk.StringVar()
        self.session_var = tk.StringVar()
        self.format_var = tk.StringVar(value=FORMAT_2D)
        self.language_var = tk.StringVar()

        # Переменные описания фильма
        self.movie_info_var = tk.StringVar(value="Выберите фильм")

        # Категория билета и расчёт стоимости
        self.category_var = tk.StringVar(value="Взрослый билет")
        self.selected_seats_info_var = tk.StringVar(value="Выбрано мест: 0 из 1")
        self.selected_seats_list_var = tk.StringVar(value="Список мест: не выбраны")
        self.price_ticket_var = tk.StringVar(value="Цена 1 билета: 0.00 руб.")
        self.price_discount_var = tk.StringVar(value="Скидка (0%): 0.00 руб.")
        self.price_surcharge_var = tk.StringVar(value="Доплата за 3D: 0.00 руб.")
        self.price_total_var = tk.StringVar(value="Итого к оплате: 0.00 руб.")
        self.mode_banner_var = tk.StringVar(value="")

        # Переменные поиска и фильтрации
        self.search_var = tk.StringVar()
        self.filter_movie_var = tk.StringVar(value="Все")
        self.filter_date_var = tk.StringVar(value="Все")
        self.filter_status_var = tk.StringVar(value="Все")

        self._build_ui()
        self._load_initial_data()
        self._init_default_movie_selection()

    def _build_ui(self) -> None:
        """Создаёт основные блоки интерфейса."""
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        main_container = ttk.Frame(self.root, padding=10)
        main_container.pack(fill=tk.BOTH, expand=True)

        # Верхняя часть: слева формы, справа интерактивная схема зала
        top_frame = ttk.Frame(main_container)
        top_frame.pack(fill=tk.BOTH, expand=False)

        left_column = ttk.Frame(top_frame)
        left_column.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        right_column = ttk.Frame(top_frame)
        right_column.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_visitor_block(left_column)
        self._build_movie_block(left_column)
        self._build_pricing_block(left_column)
        self._build_hall_block(right_column)

        # Нижняя часть: таблица бронирований, фильтры и управление
        self._build_bookings_block(main_container)

    def _build_visitor_block(self, parent: ttk.Frame) -> None:
        """Блок ввода данных посетителя."""
        frame = ttk.LabelFrame(parent, text="Данные посетителя", padding=8)
        frame.pack(fill=tk.X, pady=(0, 8))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Ф. И. О.:").grid(row=0, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.entry_visitor_name = ttk.Entry(frame, textvariable=self.visitor_name_var, width=30)
        self.entry_visitor_name.grid(row=0, column=1, sticky=tk.EW, pady=2)

        ttk.Label(frame, text="Телефон:").grid(row=1, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.entry_phone = ttk.Entry(frame, textvariable=self.phone_var, width=30)
        self.entry_phone.grid(row=1, column=1, sticky=tk.EW, pady=2)

        ttk.Label(frame, text="Эл. почта:").grid(row=2, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.entry_email = ttk.Entry(frame, textvariable=self.email_var, width=30)
        self.entry_email.grid(row=2, column=1, sticky=tk.EW, pady=2)

        ttk.Label(frame, text="Посетителей:").grid(row=3, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.spin_visitors = tk.Spinbox(
            frame,
            from_=1,
            to=10,
            textvariable=self.visitors_count_var,
            width=8,
            command=self._on_visitors_count_changed,
        )
        self.spin_visitors.grid(row=3, column=1, sticky=tk.W, pady=2)
        self.spin_visitors.bind("<FocusOut>", lambda _e: self._on_visitors_count_changed())
        self.spin_visitors.bind("<Return>", lambda _e: self._on_visitors_count_changed())

    def _build_movie_block(self, parent: ttk.Frame) -> None:
        """Блок выбора фильма, даты, времени, формата и языка."""
        frame = ttk.LabelFrame(parent, text="Фильм и параметры сеанса", padding=8)
        frame.pack(fill=tk.X, pady=(0, 8))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Фильм:").grid(row=0, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.combo_movie = ttk.Combobox(
            frame,
            textvariable=self.movie_var,
            values=[m.title for m in self.movies],
            state="readonly",
            width=28,
        )
        self.combo_movie.grid(row=0, column=1, sticky=tk.EW, pady=2)
        self.combo_movie.bind("<<ComboboxSelected>>", self._on_movie_changed)

        self.lbl_movie_info = ttk.Label(
            frame,
            textvariable=self.movie_info_var,
            foreground="#1f4e78",
            wraplength=330,
            justify=tk.LEFT,
        )
        self.lbl_movie_info.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(4, 6))

        ttk.Label(frame, text="Дата:").grid(row=2, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.combo_date = ttk.Combobox(
            frame,
            textvariable=self.date_var,
            values=self.available_dates,
            width=28,
        )
        self.combo_date.grid(row=2, column=1, sticky=tk.EW, pady=2)
        self.combo_date.bind("<<ComboboxSelected>>", self._on_session_params_changed)
        self.combo_date.bind("<FocusOut>", self._on_session_params_changed)

        ttk.Label(frame, text="Сеанс:").grid(row=3, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.combo_session = ttk.Combobox(
            frame,
            textvariable=self.session_var,
            state="readonly",
            width=28,
        )
        self.combo_session.grid(row=3, column=1, sticky=tk.EW, pady=2)
        self.combo_session.bind("<<ComboboxSelected>>", self._on_session_params_changed)

        ttk.Label(frame, text="Формат:").grid(row=4, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        format_row = ttk.Frame(frame)
        format_row.grid(row=4, column=1, sticky=tk.W, pady=2)
        self.combo_format = ttk.Combobox(
            format_row,
            textvariable=self.format_var,
            state="readonly",
            width=8,
            values=(FORMAT_2D, FORMAT_3D),
        )
        self.combo_format.pack(side=tk.LEFT)
        self.combo_format.bind("<<ComboboxSelected>>", lambda _e: self._update_price_summary())
        ttk.Label(
            format_row,
            text=f"(3D +{int(SURCHARGE_3D_PER_TICKET)} руб./бил.)",
            foreground="#555555",
        ).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(frame, text="Язык:").grid(row=5, column=0, sticky=tk.W, pady=2, padx=(0, 8))
        self.combo_language = ttk.Combobox(
            frame,
            textvariable=self.language_var,
            state="readonly",
            width=28,
        )
        self.combo_language.grid(row=5, column=1, sticky=tk.EW, pady=2)

    def _build_pricing_block(self, parent: ttk.Frame) -> None:
        """Блок категории билета, расчёта стоимости и кнопок оформления."""
        frame = ttk.LabelFrame(parent, text="Категория билета и стоимость", padding=8)
        frame.pack(fill=tk.X)

        cat_frame = ttk.Frame(frame)
        cat_frame.pack(fill=tk.X, pady=(0, 6))
        for idx, (cat_name, discount_pct) in enumerate(TICKET_CATEGORIES.items()):
            label = f"{cat_name} (-{discount_pct}%)" if discount_pct > 0 else f"{cat_name} (0%)"
            rb = ttk.Radiobutton(
                cat_frame,
                text=label,
                value=cat_name,
                variable=self.category_var,
                command=self._update_price_summary,
            )
            rb.grid(row=idx // 2, column=idx % 2, sticky=tk.W, padx=(0, 10), pady=1)

        ttk.Separator(frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=4)

        ttk.Label(frame, textvariable=self.price_ticket_var).pack(anchor=tk.W)
        ttk.Label(frame, textvariable=self.price_discount_var).pack(anchor=tk.W)
        ttk.Label(frame, textvariable=self.price_surcharge_var).pack(anchor=tk.W)
        ttk.Label(
            frame,
            textvariable=self.price_total_var,
            font=("Segoe UI", 10, "bold"),
            foreground="#1b5e20",
        ).pack(anchor=tk.W, pady=(4, 4))

        self.lbl_mode_banner = ttk.Label(
            frame,
            textvariable=self.mode_banner_var,
            foreground="#b71c1c",
            font=("Segoe UI", 9, "bold"),
        )
        self.lbl_mode_banner.pack(anchor=tk.W)

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X, pady=(4, 0))
        self.btn_submit = ttk.Button(
            btn_row,
            text="Забронировать",
            command=self._on_submit_booking,
        )
        self.btn_submit.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        self.btn_clear = ttk.Button(
            btn_row,
            text="Очистить форму",
            command=self._clear_form,
        )
        self.btn_clear.pack(side=tk.LEFT)

    def _build_hall_block(self, parent: ttk.Frame) -> None:
        """Блок интерактивной схемы кинозала (8 рядов по 10 мест)."""
        frame = ttk.LabelFrame(parent, text="Схема кинозала (8 рядов × 10 мест)", padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        screen_label = tk.Label(
            frame,
            text="Э К Р А Н",
            bg="#263238",
            fg="#ffffff",
            font=("Segoe UI", 10, "bold"),
            pady=6,
            relief=tk.RIDGE,
        )
        screen_label.pack(fill=tk.X, padx=24, pady=(0, 10))

        grid_frame = ttk.Frame(frame)
        grid_frame.pack(expand=True)

        for row in range(1, HALL_ROWS + 1):
            ttk.Label(
                grid_frame,
                text=f"Ряд {row}",
                width=7,
                anchor=tk.E,
                font=("Segoe UI", 9, "bold"),
            ).grid(row=row - 1, column=0, padx=(0, 8), pady=3)

            for seat in range(1, HALL_SEATS_PER_ROW + 1):
                btn = tk.Button(
                    grid_frame,
                    text=str(seat),
                    width=4,
                    height=1,
                    font=("Segoe UI", 9, "bold"),
                    relief=tk.RAISED,
                    cursor="hand2",
                    command=lambda r=row, s=seat: self._on_seat_clicked(r, s),
                )
                btn.grid(row=row - 1, column=seat, padx=3, pady=3)
                self.seat_buttons[(row, seat)] = btn
                self.seat_coords_by_widget[btn] = (row, seat)

        # Легенда цветов
        legend_frame = ttk.Frame(frame)
        legend_frame.pack(fill=tk.X, pady=(10, 6))
        legend_items = [
            ("Свободно", SEAT_COLOR_FREE, "#ffffff"),
            ("Выбрано", SEAT_COLOR_SELECTED, "#000000"),
            ("Забронировано", SEAT_COLOR_BOOKED, "#ffffff"),
            ("Недоступно", SEAT_COLOR_UNAVAILABLE, "#ffffff"),
        ]
        legend_inner = ttk.Frame(legend_frame)
        legend_inner.pack()
        for label_text, bg_color, fg_color in legend_items:
            swatch = tk.Label(
                legend_inner,
                text="  ",
                bg=bg_color,
                fg=fg_color,
                relief=tk.SOLID,
                borderwidth=1,
                width=2,
            )
            swatch.pack(side=tk.LEFT, padx=(8, 4))
            ttk.Label(legend_inner, text=label_text).pack(side=tk.LEFT, padx=(0, 8))

        # Сводка выбранных мест
        selected_box = ttk.Frame(frame)
        selected_box.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(
            selected_box,
            textvariable=self.selected_seats_info_var,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W)
        ttk.Label(
            selected_box,
            textvariable=self.selected_seats_list_var,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)

    def _build_bookings_block(self, parent: ttk.Frame) -> None:
        """Блок поиска, фильтрации, таблицы бронирований и кнопок управления."""
        frame = ttk.LabelFrame(parent, text="Список и управление бронированиями", padding=8)
        frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # Панель поиска и фильтрации
        filter_bar = ttk.Frame(frame)
        filter_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(filter_bar, text="Поиск (№ / Ф. И. О.):").pack(side=tk.LEFT, padx=(0, 4))
        self.entry_search = ttk.Entry(filter_bar, textvariable=self.search_var, width=22)
        self.entry_search.pack(side=tk.LEFT, padx=(0, 8))
        self.entry_search.bind("<KeyRelease>", lambda _e: self._refresh_bookings_table())

        ttk.Label(filter_bar, text="Фильм:").pack(side=tk.LEFT, padx=(0, 4))
        self.combo_filter_movie = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_movie_var,
            values=["Все"] + [m.title for m in self.movies],
            state="readonly",
            width=22,
        )
        self.combo_filter_movie.pack(side=tk.LEFT, padx=(0, 8))
        self.combo_filter_movie.bind("<<ComboboxSelected>>", lambda _e: self._refresh_bookings_table())

        ttk.Label(filter_bar, text="Дата:").pack(side=tk.LEFT, padx=(0, 4))
        self.combo_filter_date = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_date_var,
            values=["Все"] + self.available_dates,
            state="readonly",
            width=12,
        )
        self.combo_filter_date.pack(side=tk.LEFT, padx=(0, 8))
        self.combo_filter_date.bind("<<ComboboxSelected>>", lambda _e: self._refresh_bookings_table())

        ttk.Label(filter_bar, text="Статус:").pack(side=tk.LEFT, padx=(0, 4))
        self.combo_filter_status = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_status_var,
            values=["Все", STATUS_ACTIVE, STATUS_CANCELLED],
            state="readonly",
            width=12,
        )
        self.combo_filter_status.pack(side=tk.LEFT, padx=(0, 8))
        self.combo_filter_status.bind("<<ComboboxSelected>>", lambda _e: self._refresh_bookings_table())

        ttk.Button(filter_bar, text="Показать все", command=self._reset_filters).pack(side=tk.LEFT)

        # Таблица Treeview + вертикальная и горизонтальная прокрутка
        table_container = ttk.Frame(frame)
        table_container.pack(fill=tk.BOTH, expand=True)
        table_container.rowconfigure(0, weight=1)
        table_container.columnconfigure(0, weight=1)

        columns = (
            "booking_id",
            "visitor_name",
            "movie_title",
            "visit_date",
            "session_time",
            "seats",
            "total_price",
            "status",
        )
        self.tree = ttk.Treeview(
            table_container,
            columns=columns,
            show="headings",
            selectmode="browse",
            height=7,
        )

        headers = {
            "booking_id": ("Номер брони", 135, tk.CENTER),
            "visitor_name": ("Посетитель", 185, tk.W),
            "movie_title": ("Фильм", 205, tk.W),
            "visit_date": ("Дата", 95, tk.CENTER),
            "session_time": ("Время", 75, tk.CENTER),
            "seats": ("Места", 180, tk.W),
            "total_price": ("Сумма", 105, tk.E),
            "status": ("Статус", 100, tk.CENTER),
        }
        for col_id, (title, width, anchor) in headers.items():
            self.tree.heading(col_id, text=title)
            self.tree.column(col_id, width=width, minwidth=70, anchor=anchor)

        y_scroll = ttk.Scrollbar(table_container, orient=tk.VERTICAL, command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_container, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        y_scroll.grid(row=0, column=1, sticky=tk.NS)
        x_scroll.grid(row=1, column=0, sticky=tk.EW)

        self.tree.bind("<Double-1>", lambda _e: self._on_show_details())

        # Кнопки управления записями
        actions_bar = ttk.Frame(frame)
        actions_bar.pack(fill=tk.X, pady=(6, 0))

        ttk.Button(
            actions_bar,
            text="Подробности / Билет",
            command=self._on_show_details,
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(
            actions_bar,
            text="Изменить",
            command=self._on_edit_booking,
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(
            actions_bar,
            text="Отменить бронирование",
            command=self._on_cancel_booking,
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(
            actions_bar,
            text="Удалить",
            command=self._on_delete_booking,
        ).pack(side=tk.LEFT)

    def _load_initial_data(self) -> None:
        """Загружает бронирования из CSV при старте приложения."""
        try:
            self.bookings = load_bookings_csv(self.csv_path)
        except Exception as exc:
            self.bookings = []
            messagebox.showerror(
                "Ошибка чтения файла",
                f"Не удалось загрузить бронирования из {self.csv_path}:\n{exc}",
            )
        self._refresh_filter_dates()
        self._refresh_bookings_table()

    def _save_data(self) -> bool:
        """Сохраняет текущие бронирования в CSV-файл."""
        try:
            save_bookings_csv(self.csv_path, self.bookings)
            return True
        except Exception as exc:
            messagebox.showerror(
                "Ошибка сохранения",
                f"Не удалось сохранить данные в {self.csv_path}:\n{exc}",
            )
            return False

    def _init_default_movie_selection(self) -> None:
        """Устанавливает первый фильм и дату по умолчанию при открытии окна."""
        if self.movies:
            self.movie_var.set(self.movies[0].title)
        if self.available_dates:
            self.date_var.set(self.available_dates[0])
        self._apply_movie_details(reset_seats=True)

    def _get_selected_movie(self) -> Movie | None:
        return self.movies_by_title.get(self.movie_var.get())

    def _on_movie_changed(self, _event: object | None = None) -> None:
        self._apply_movie_details(reset_seats=True)

    def _apply_movie_details(self, reset_seats: bool = True) -> None:
        """Обновляет сведения о фильме, доступные сеансы, форматы и языки."""
        movie = self._get_selected_movie()
        if not movie:
            self.movie_info_var.set("Фильм не выбран")
            self.combo_session["values"] = []
            self.session_var.set("")
            self.combo_language["values"] = []
            self.language_var.set("")
        else:
            self.movie_info_var.set(
                f"Жанр: {movie.genre} | Длительность: {movie.duration_minutes} мин | "
                f"Возраст: {movie.age_rating} | Билет: {movie.ticket_price:.0f} руб."
            )
            self.combo_session["values"] = list(movie.sessions)
            if self.session_var.get() not in movie.sessions:
                self.session_var.set(movie.sessions[0] if movie.sessions else "")

            self.combo_format["values"] = list(movie.formats)
            if self.format_var.get() not in movie.formats:
                self.format_var.set(movie.formats[0] if movie.formats else FORMAT_2D)

            self.combo_language["values"] = list(movie.languages)
            if self.language_var.get() not in movie.languages:
                self.language_var.set(movie.languages[0] if movie.languages else "Русский")

        if reset_seats:
            self.selected_seats.clear()
        self._refresh_hall_scheme()
        self._update_price_summary()

    def _on_session_params_changed(self, _event: object | None = None) -> None:
        """При смене даты или времени сбрасывает выбор мест и обновляет схему зала."""
        self.selected_seats.clear()
        self._refresh_hall_scheme()
        self._update_price_summary()

    def _get_visitors_count_safe(self) -> int:
        try:
            value = int(self.visitors_count_var.get())
            return max(1, min(10, value))
        except (tk.TclError, ValueError):
            return 1

    def _on_visitors_count_changed(self) -> None:
        """Проверяет лимит выбранных мест при изменении числа посетителей."""
        limit = self._get_visitors_count_safe()
        self.visitors_count_var.set(limit)
        if len(self.selected_seats) > limit:
            self.selected_seats = self.selected_seats[:limit]
            self._refresh_hall_scheme()
        self._update_selected_seats_labels()
        self._update_price_summary()

    def _refresh_hall_scheme(self) -> None:
        """Перерисовывает цвета и состояние всех кнопок зала."""
        movie_title = self.movie_var.get().strip()
        visit_date = self.date_var.get().strip()
        session_time = self.session_var.get().strip()
        session_ready = bool(movie_title and visit_date and session_time)

        booked_seats = (
            get_booked_seats_for_session(
                self.bookings,
                movie_title=movie_title,
                visit_date=visit_date,
                session_time=session_time,
                exclude_booking_id=self.editing_booking_id,
            )
            if session_ready
            else set()
        )

        # На всякий случай удаляем из selected_seats те, что оказались заняты
        self.selected_seats = [
            seat
            for seat in self.selected_seats
            if seat not in booked_seats and seat not in UNAVAILABLE_SEATS
        ]

        for coords, btn in self.seat_buttons.items():
            if not session_ready or coords in UNAVAILABLE_SEATS:
                btn.configure(
                    bg=SEAT_COLOR_UNAVAILABLE,
                    fg="#ffffff",
                    activebackground=SEAT_COLOR_UNAVAILABLE,
                    state=tk.DISABLED,
                )
            elif coords in booked_seats:
                btn.configure(
                    bg=SEAT_COLOR_BOOKED,
                    fg="#ffffff",
                    activebackground=SEAT_COLOR_BOOKED,
                    state=tk.NORMAL,
                )
            elif coords in self.selected_seats:
                btn.configure(
                    bg=SEAT_COLOR_SELECTED,
                    fg="#000000",
                    activebackground="#FBC02D",
                    state=tk.NORMAL,
                )
            else:
                btn.configure(
                    bg=SEAT_COLOR_FREE,
                    fg="#ffffff",
                    activebackground="#43A047",
                    state=tk.NORMAL,
                )

        self._update_selected_seats_labels()

    def _update_selected_seats_labels(self) -> None:
        limit = self._get_visitors_count_safe()
        self.selected_seats_info_var.set(f"Выбрано мест: {len(self.selected_seats)} из {limit}")
        self.selected_seats_list_var.set(f"Список мест: {format_seats(self.selected_seats)}")

    def _on_seat_clicked(self, row: int, seat: int) -> None:
        """Обрабатывает клик по креслу на схеме зала."""
        coords = (row, seat)
        if coords in UNAVAILABLE_SEATS:
            return

        movie_title = self.movie_var.get().strip()
        visit_date = self.date_var.get().strip()
        session_time = self.session_var.get().strip()
        if not (movie_title and visit_date and session_time):
            messagebox.showwarning("Сеанс не выбран", "Сначала выберите фильм, дату и время сеанса.")
            return

        booked_seats = get_booked_seats_for_session(
            self.bookings,
            movie_title=movie_title,
            visit_date=visit_date,
            session_time=session_time,
            exclude_booking_id=self.editing_booking_id,
        )
        if coords in booked_seats:
            messagebox.showwarning(
                "Место занято",
                f"Место (Ряд {row}, место {seat}) уже забронировано на этот сеанс.",
            )
            return

        if coords in self.selected_seats:
            self.selected_seats.remove(coords)
        else:
            limit = self._get_visitors_count_safe()
            if len(self.selected_seats) >= limit:
                messagebox.showwarning(
                    "Превышен лимит мест",
                    f"Вы указали количество посетителей: {limit}. Нельзя выбрать больше мест.",
                )
                return
            self.selected_seats.append(coords)

        self._refresh_hall_scheme()
        self._update_price_summary()

    def _update_price_summary(self) -> None:
        """Автоматически рассчитывает и отображает стоимость билетов."""
        movie = self._get_selected_movie()
        ticket_price = movie.ticket_price if movie else 0.0
        breakdown = calculate_ticket_pricing(
            ticket_price=ticket_price,
            seat_count=len(self.selected_seats),
            ticket_category=self.category_var.get(),
            screen_format=self.format_var.get(),
        )
        self.price_ticket_var.set(
            f"Цена 1 билета: {breakdown.ticket_price:.2f} руб. × {breakdown.seat_count} мест = {breakdown.base_total:.2f} руб."
        )
        self.price_discount_var.set(
            f"Скидка ({breakdown.discount_percent}%): -{breakdown.discount_amount:.2f} руб."
        )
        self.price_surcharge_var.set(
            f"Доплата за 3D ({breakdown.surcharge_per_ticket:.0f} руб./бил.): +{breakdown.surcharge_amount:.2f} руб."
        )
        self.price_total_var.set(f"Итого к оплате: {breakdown.final_total:.2f} руб.")

    def _on_submit_booking(self) -> None:
        """Оформляет новое бронирование или сохраняет изменения существующего."""
        visitors_count = self._get_visitors_count_safe()
        visitor_name = self.visitor_name_var.get().strip()
        phone = self.phone_var.get().strip()
        email = self.email_var.get().strip()
        movie_title = self.movie_var.get().strip()
        visit_date = self.date_var.get().strip()
        session_time = self.session_var.get().strip()
        screen_format = self.format_var.get().strip() or FORMAT_2D
        language = self.language_var.get().strip() or "Русский"
        ticket_category = self.category_var.get()

        error = validate_booking_form(
            visitor_name=visitor_name,
            phone=phone,
            email=email,
            visitors_count=visitors_count,
            movie_title=movie_title,
            visit_date=visit_date,
            session_time=session_time,
            selected_seats=self.selected_seats,
        )
        if error:
            messagebox.showerror("Ошибка заполнения формы", error)
            return

        # Дополнительная защита от пересечения мест
        booked = get_booked_seats_for_session(
            self.bookings,
            movie_title=movie_title,
            visit_date=visit_date,
            session_time=session_time,
            exclude_booking_id=self.editing_booking_id,
        )
        conflict = [s for s in self.selected_seats if s in booked]
        if conflict:
            messagebox.showerror(
                "Конфликт мест",
                f"Места уже заняты: {format_seats(conflict)}. Обновите выбор.",
            )
            self._refresh_hall_scheme()
            return

        movie = self._get_selected_movie()
        ticket_price = movie.ticket_price if movie else 0.0
        breakdown = calculate_ticket_pricing(
            ticket_price=ticket_price,
            seat_count=len(self.selected_seats),
            ticket_category=ticket_category,
            screen_format=screen_format,
        )

        if self.editing_booking_id:
            target = self._find_booking_by_id(self.editing_booking_id)
            if target is None:
                messagebox.showerror("Ошибка", "Редактируемое бронирование не найдено.")
                self._clear_form()
                return
            target.visitor_name = visitor_name
            target.phone = phone
            target.email = email
            target.visitors_count = visitors_count
            target.movie_title = movie_title
            target.visit_date = visit_date
            target.session_time = session_time
            target.screen_format = screen_format
            target.language = language
            target.ticket_category = ticket_category
            target.seats = sorted(self.selected_seats)
            target.ticket_price = breakdown.ticket_price
            target.discount_percent = breakdown.discount_percent
            target.discount_amount = breakdown.discount_amount
            target.surcharge_amount = breakdown.surcharge_amount
            target.total_price = breakdown.final_total
            booking_id = target.booking_id
            success_msg = f"Бронирование {booking_id} успешно обновлено."
        else:
            booking_id = generate_booking_id(self.bookings)
            new_booking = Booking(
                booking_id=booking_id,
                visitor_name=visitor_name,
                phone=phone,
                email=email,
                visitors_count=visitors_count,
                movie_title=movie_title,
                visit_date=visit_date,
                session_time=session_time,
                screen_format=screen_format,
                language=language,
                ticket_category=ticket_category,
                seats=sorted(self.selected_seats),
                ticket_price=breakdown.ticket_price,
                discount_percent=breakdown.discount_percent,
                discount_amount=breakdown.discount_amount,
                surcharge_amount=breakdown.surcharge_amount,
                total_price=breakdown.final_total,
                status=STATUS_ACTIVE,
            )
            self.bookings.append(new_booking)
            success_msg = (
                f"Бронирование успешно оформлено!\n"
                f"Номер брони: {booking_id}\n"
                f"Места: {new_booking.seats_display()}\n"
                f"Итоговая сумма: {new_booking.total_price:.2f} руб."
            )

        self._save_data()
        self.editing_booking_id = None
        self.mode_banner_var.set("")
        self.btn_submit.configure(text="Забронировать")
        self.selected_seats.clear()

        self._refresh_filter_dates()
        self._refresh_hall_scheme()
        self._update_price_summary()
        self._refresh_bookings_table()
        messagebox.showinfo("Успех", success_msg)

    def _find_booking_by_id(self, booking_id: str) -> Booking | None:
        for booking in self.bookings:
            if booking.booking_id == booking_id:
                return booking
        return None

    def _get_selected_tree_booking(self) -> Booking | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Запись не выбрана", "Выберите бронирование в таблице.")
            return None
        booking_id = str(selection[0])
        booking = self._find_booking_by_id(booking_id)
        if booking is None:
            messagebox.showerror("Ошибка", "Выбранное бронирование не найдено.")
        return booking

    def _on_cancel_booking(self) -> None:
        """Отменяет выбранное бронирование и освобождает места."""
        booking = self._get_selected_tree_booking()
        if not booking:
            return
        if booking.status == STATUS_CANCELLED:
            messagebox.showinfo("Информация", f"Бронирование {booking.booking_id} уже отменено.")
            return

        confirm = messagebox.askyesno(
            "Подтверждение отмены",
            f"Вы действительно хотите отменить бронирование {booking.booking_id} "
            f"для посетителя «{booking.visitor_name}»?",
        )
        if not confirm:
            return

        booking.status = STATUS_CANCELLED
        if self.editing_booking_id == booking.booking_id:
            self._clear_form()
        self._save_data()
        self._refresh_hall_scheme()
        self._refresh_bookings_table()
        messagebox.showinfo(
            "Бронирование отменено",
            f"Бронирование {booking.booking_id} отменено, места освобождены.",
        )

    def _on_delete_booking(self) -> None:
        """Удаляет запись о бронировании."""
        booking = self._get_selected_tree_booking()
        if not booking:
            return

        confirm = messagebox.askyesno(
            "Удаление записи",
            f"Удалить запись {booking.booking_id} ({booking.visitor_name}) безвозвратно?",
        )
        if not confirm:
            return

        if self.editing_booking_id == booking.booking_id:
            self._clear_form()
        self.bookings = [b for b in self.bookings if b.booking_id != booking.booking_id]
        self._save_data()
        self._refresh_filter_dates()
        self._refresh_hall_scheme()
        self._refresh_bookings_table()
        messagebox.showinfo("Удалено", f"Запись {booking.booking_id} удалена.")

    def _on_edit_booking(self) -> None:
        """Загружает выбранное бронирование в форму для редактирования."""
        booking = self._get_selected_tree_booking()
        if not booking:
            return
        if booking.status == STATUS_CANCELLED:
            messagebox.showwarning(
                "Редактирование недоступно",
                "Отменённое бронирование нельзя редактировать. Оформите новое бронирование.",
            )
            return

        self.editing_booking_id = booking.booking_id
        self.mode_banner_var.set(f"Режим редактирования: {booking.booking_id}")
        self.btn_submit.configure(text="Сохранить изменения")

        self.visitor_name_var.set(booking.visitor_name)
        self.phone_var.set(booking.phone)
        self.email_var.set(booking.email)
        self.visitors_count_var.set(booking.visitors_count)

        if booking.movie_title in self.movies_by_title:
            self.movie_var.set(booking.movie_title)
        self.date_var.set(booking.visit_date)
        self._apply_movie_details(reset_seats=False)

        self.session_var.set(booking.session_time)
        self.format_var.set(booking.screen_format)
        self.language_var.set(booking.language)
        self.category_var.set(booking.ticket_category)
        self.selected_seats = list(booking.seats)

        self._refresh_hall_scheme()
        self._update_price_summary()

    def _on_show_details(self) -> None:
        """Открывает окно Toplevel с подробностями бронирования и электронным билетом."""
        booking = self._get_selected_tree_booking()
        if not booking:
            return

        win = tk.Toplevel(self.root)
        win.title(f"Электронный билет — {booking.booking_id}")
        win.geometry("500x520")
        win.resizable(False, False)
        win.transient(self.root)

        container = ttk.Frame(win, padding=14)
        container.pack(fill=tk.BOTH, expand=True)

        header = tk.Label(
            container,
            text=f"ЭЛЕКТРОННЫЙ БИЛЕТ\n{booking.booking_id}",
            bg="#1f4e78",
            fg="#ffffff",
            font=("Segoe UI", 12, "bold"),
            pady=10,
        )
        header.pack(fill=tk.X, pady=(0, 10))

        ticket_text = (
            f"Статус брони:       {booking.status}\n"
            f"Посетитель:         {booking.visitor_name}\n"
            f"Телефон:            {booking.phone}\n"
            f"Эл. почта:          {booking.email}\n"
            f"Кол-во гостей:      {booking.visitors_count}\n"
            f"{'-' * 44}\n"
            f"Фильм:              {booking.movie_title}\n"
            f"Дата и время:       {booking.visit_date} в {booking.session_time}\n"
            f"Формат / Язык:      {booking.screen_format} / {booking.language}\n"
            f"Выбранные места:    {booking.seats_display()}\n"
            f"{'-' * 44}\n"
            f"Категория билета:   {booking.ticket_category}\n"
            f"Цена 1 билета:      {booking.ticket_price:.2f} руб.\n"
            f"Скидка ({booking.discount_percent}%):       -{booking.discount_amount:.2f} руб.\n"
            f"Доплата за 3D:      +{booking.surcharge_amount:.2f} руб.\n"
            f"ИТОГО К ОПЛАТЕ:     {booking.total_price:.2f} руб.\n"
        )

        text_widget = tk.Text(
            container,
            font=("Consolas", 10),
            height=17,
            relief=tk.GROOVE,
            borderwidth=2,
            padx=10,
            pady=10,
        )
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert("1.0", ticket_text)
        text_widget.configure(state=tk.DISABLED)

        btn_bar = ttk.Frame(container)
        btn_bar.pack(fill=tk.X, pady=(10, 0))

        def save_ticket_txt() -> None:
            path_str = filedialog.asksaveasfilename(
                parent=win,
                title="Сохранить электронный билет",
                defaultextension=".txt",
                initialfile=f"ticket_{booking.booking_id}.txt",
                filetypes=[("Текстовый файл", "*.txt")],
            )
            if not path_str:
                return
            try:
                Path(path_str).write_text(
                    f"ЭЛЕКТРОННЫЙ БИЛЕТ {booking.booking_id}\n\n{ticket_text}",
                    encoding="utf-8",
                )
                messagebox.showinfo("Сохранено", f"Билет сохранён в файл:\n{path_str}", parent=win)
            except Exception as exc:
                messagebox.showerror("Ошибка", f"Не удалось сохранить билет:\n{exc}", parent=win)

        ttk.Button(btn_bar, text="Сохранить билет (.txt)", command=save_ticket_txt).pack(side=tk.LEFT)
        ttk.Button(btn_bar, text="Закрыть", command=win.destroy).pack(side=tk.RIGHT)

    def _clear_form(self) -> None:
        """Сбрасывает поля посетителя, выбранные места и режим редактирования."""
        self.editing_booking_id = None
        self.mode_banner_var.set("")
        self.btn_submit.configure(text="Забронировать")

        self.visitor_name_var.set("")
        self.phone_var.set("")
        self.email_var.set("")
        self.visitors_count_var.set(1)
        self.category_var.set("Взрослый билет")
        self.selected_seats.clear()

        self._refresh_hall_scheme()
        self._update_price_summary()

    def _reset_filters(self) -> None:
        """Сбрасывает строку поиска и фильтры таблицы."""
        self.search_var.set("")
        self.filter_movie_var.set("Все")
        self.filter_date_var.set("Все")
        self.filter_status_var.set("Все")
        self._refresh_bookings_table()

    def _refresh_filter_dates(self) -> None:
        """Обновляет список дат в фильтре с учётом загруженных бронирований."""
        dates = sorted(set(self.available_dates) | {b.visit_date for b in self.bookings if b.visit_date})
        self.combo_filter_date["values"] = ["Все"] + dates

    def _refresh_bookings_table(self) -> None:
        """Обновляет содержимое таблицы бронирований согласно активным фильтрам."""
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

        filtered = filter_bookings(
            self.bookings,
            search_query=self.search_var.get(),
            movie_filter=self.filter_movie_var.get(),
            date_filter=self.filter_date_var.get(),
            status_filter=self.filter_status_var.get(),
        )

        for booking in filtered:
            self.tree.insert(
                "",
                tk.END,
                iid=booking.booking_id,
                values=(
                    booking.booking_id,
                    booking.visitor_name,
                    booking.movie_title,
                    booking.visit_date,
                    booking.session_time,
                    booking.seats_display(),
                    f"{booking.total_price:.2f} руб.",
                    booking.status,
                ),
            )
