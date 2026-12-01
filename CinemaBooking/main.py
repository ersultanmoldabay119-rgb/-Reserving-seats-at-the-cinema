"""Точка входа приложения «Бронирование мест в кинотеатре»."""

import tkinter as tk

from app import CinemaBookingApp


def main() -> None:
    root = tk.Tk()
    CinemaBookingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
