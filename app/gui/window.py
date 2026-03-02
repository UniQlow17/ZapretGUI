import os
import queue
import sys
import threading
import time

import customtkinter as ctk
from tkinter import messagebox, filedialog

from app.checks import check_discord, check_youtube
from app.constants import CHECK_AFTER_START_SEC
from app.services import (
    get_bat_files,
    get_zapret_dir,
    get_zapret_path_from_config,
    load_working_strategies,
    run_bat,
    save_working_strategies,
    set_zapret_path,
    stop_zapret,
)
from app.utils import is_admin

# Очередь сообщений из фонового потока в GUI
msg_queue = queue.Queue()


def process_queue(app: "ZapretApp") -> None:
    """Обработка очереди сообщений в главном потоке."""
    try:
        while True:
            msg = msg_queue.get_nowait()
            kind = msg.get("kind")
            if kind == "log":
                app.log_message(msg["text"])
            elif kind == "working":
                app.add_working_card(msg["display"], msg["bat_name"])
            elif kind == "scan_done":
                app.on_scan_done()
            elif kind == "verify_failed":
                app._remove_working_and_save(msg["display"], msg["bat_name"])
    except queue.Empty:
        pass
    app.after(200, lambda: process_queue(app))


class ZapretApp(ctk.CTk):
    """Главное окно: путь к zapret, сканирование стратегий, карточки, лог."""

    def __init__(self):
        super().__init__()
        self.title("ZapretGUI — Discord / YouTube")
        self.geometry("720x560")
        self.minsize(520, 400)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.active_card_key = None
        self.working_cards = {}
        self._card_order = []
        self._cards_per_row = 3
        self.scan_running = False
        self.scan_cancel = False
        self.YESNO = {True: "Да", False: "Нет"}

        self._build_ui()
        self._check_admin()
        self._update_zapret_path_display()
        self._load_saved_config()
        self.after(150, self._update_cards_scroll_region)

    def _check_admin(self) -> None:
        if not is_admin():
            messagebox.showerror(
                "Требуются права администратора",
                "Запустите приложение от имени администратора.\n\n"
                "ПКМ по ZapretGUI.exe → Запуск от имени администратора",
            )
            sys.exit(1)

    def _build_ui(self) -> None:
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12, 6))

        path_frame = ctk.CTkFrame(top, fg_color="transparent")
        path_frame.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(path_frame, text="Путь к zapret:", anchor="w", width=100).pack(
            side="left", padx=(0, 4)
        )
        self.entry_zapret_path = ctk.CTkEntry(
            path_frame,
            placeholder_text="Не выбран (будет использована папка zapret в проекте)",
            state="readonly",
        )
        self.entry_zapret_path.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_browse = ctk.CTkButton(
            path_frame, text="Обзор", command=self._browse_zapret, width=80
        )
        self.btn_browse.pack(side="left")

        self.status_frame = ctk.CTkFrame(top, fg_color="transparent")
        self.status_frame.pack(fill="x", pady=(0, 6))
        self.lbl_status = ctk.CTkLabel(
            self.status_frame,
            text="Статус: система не запущена",
            font=ctk.CTkFont(weight="bold"),
            anchor="w",
        )
        self.lbl_status.pack(fill="x")
        self.status_frame.bind("<Configure>", self._on_status_frame_configure)
        self.lbl_status.configure(wraplength=400)

        btn_row = ctk.CTkFrame(top, fg_color="transparent")
        btn_row.pack(fill="x")
        self.btn_scan = ctk.CTkButton(
            btn_row,
            text="Найти работающие стратегии",
            command=self._start_scan,
            width=220,
        )
        self.btn_scan.pack(side="left")
        self.btn_stop_scan = ctk.CTkButton(
            btn_row,
            text="Остановить поиск",
            command=self._stop_scan,
            width=140,
            state="disabled",
        )
        self.btn_stop_scan.pack(side="left", padx=(8, 0))

        log_frame = ctk.CTkFrame(self, fg_color="transparent")
        log_frame.pack(fill="both", expand=False, padx=12, pady=6)
        log_header = ctk.CTkFrame(log_frame, fg_color="transparent")
        log_header.pack(fill="x")
        ctk.CTkLabel(log_header, text="Лог:", anchor="w").pack(side="left")
        self.btn_clear_log = ctk.CTkButton(
            log_header, text="Очистить", command=self._clear_log, width=80
        )
        self.btn_clear_log.pack(side="right")
        self.txt_log = ctk.CTkTextbox(log_frame, height=140, state="disabled")
        self.txt_log.pack(fill="x", pady=(2, 0))

        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        ctk.CTkLabel(
            cards_frame,
            text="Работающие стратегии (нажмите для запуска/остановки):",
            anchor="w",
        ).pack(anchor="w")
        self.cards_container = ctk.CTkScrollableFrame(
            cards_frame, fg_color="transparent", height=280
        )
        self.cards_container.pack(fill="both", expand=True, pady=(4, 0))
        self.cards_container.bind("<Configure>", self._on_cards_container_configure)

        self._update_status_label()

    def _update_zapret_path_display(self) -> None:
        path = get_zapret_path_from_config()
        self.entry_zapret_path.configure(state="normal")
        self.entry_zapret_path.delete(0, "end")
        self.entry_zapret_path.insert(0, path)
        self.entry_zapret_path.configure(state="readonly")

    def _browse_zapret(self) -> None:
        initial = get_zapret_path_from_config()
        folder = filedialog.askdirectory(
            title="Выберите папку zapret",
            initialdir=initial if initial and os.path.isdir(initial) else None,
        )
        if folder:
            set_zapret_path(folder)
            self._update_zapret_path_display()
            self.log_message(f"Путь к zapret: {folder}")

    def _ensure_zapret_dir(self) -> bool:
        if get_zapret_dir():
            return True
        messagebox.showerror(
            "Папка zapret не найдена",
            "Укажите папку zapret (кнопка «Обзор») или поместите папку zapret в каталог приложения.",
        )
        return False

    def _clear_log(self) -> None:
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

    def _on_status_frame_configure(self, event=None) -> None:
        w = self.status_frame.winfo_width()
        if w > 1:
            self.lbl_status.configure(wraplength=w)

    def _on_cards_container_configure(self, event=None) -> None:
        w = self.cards_container.winfo_width()
        if w <= 0:
            return
        new_cols = max(1, w // 300)
        if new_cols != self._cards_per_row:
            self._cards_per_row = new_cols
            self._relayout_cards()

    def _relayout_cards(self) -> None:
        for i, key in enumerate(self._card_order):
            if key not in self.working_cards:
                continue
            frame, _ = self.working_cards[key]
            row, col = divmod(i, self._cards_per_row)
            frame.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
        for c in range(self._cards_per_row):
            self.cards_container.columnconfigure(c, weight=1)
        self._update_cards_scroll_region()

    def _update_cards_scroll_region(self) -> None:
        try:
            self.cards_container.update_idletasks()
            canvas = self.cards_container._parent_canvas
            canvas.configure(scrollregion=canvas.bbox("all"))
        except Exception:
            pass

    def log_message(self, text: str) -> None:
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", text.rstrip() + "\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _update_status_label(self) -> None:
        if self.active_card_key:
            self.lbl_status.configure(text="Статус: система работает")
        else:
            self.lbl_status.configure(text="Статус: система не запущена")

    def _start_scan(self) -> None:
        if self.scan_running:
            self.log_message("Сканирование уже выполняется.")
            return
        if not self._ensure_zapret_dir():
            return
        self.scan_running = True
        self.scan_cancel = False
        self.btn_scan.configure(state="disabled")
        self.btn_stop_scan.configure(state="normal")
        for child in self.cards_container.winfo_children():
            child.destroy()
        self.working_cards.clear()
        self._card_order.clear()
        self._update_cards_scroll_region()
        self.log_message("Запуск поиска работающих .bat файлов...")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _stop_scan(self) -> None:
        if not self.scan_running:
            return
        self.scan_cancel = True
        self.log_message("Остановка поиска...")

    def _scan_worker(self) -> None:
        bats = get_bat_files()
        if not bats:
            zapret_dir = get_zapret_dir()
            msg_queue.put(
                {
                    "kind": "log",
                    "text": f"В папке {zapret_dir or 'zapret'} не найдено general*.bat.",
                }
            )
            msg_queue.put({"kind": "scan_done"})
            return
        msg_queue.put(
            {
                "kind": "log",
                "text": f"Найдено general*.bat файлов: {len(bats)}. Проверка по очереди (ожидание после старта ~{CHECK_AFTER_START_SEC} с)...",
            }
        )
        for display, bat_name in bats:
            if self.scan_cancel:
                msg_queue.put({"kind": "log", "text": "Поиск отменён."})
                break
            stop_zapret()
            time.sleep(2)
            if self.scan_cancel:
                msg_queue.put({"kind": "log", "text": "Поиск отменён."})
                break
            msg_queue.put({"kind": "log", "text": f"Запуск {display}"})
            run_bat(bat_name)
            time.sleep(CHECK_AFTER_START_SEC)
            if self.scan_cancel:
                stop_zapret()
                msg_queue.put({"kind": "log", "text": "Поиск отменён."})
                break
            d = check_discord()
            y = check_youtube()
            if d and y:
                msg_queue.put(
                    {
                        "kind": "log",
                        "text": f"  [OK] {display}: Discord и YouTube доступны.",
                    }
                )
                msg_queue.put({"kind": "working", "display": display, "bat_name": bat_name})
            else:
                msg_queue.put(
                    {
                        "kind": "log",
                        "text": f"  [—] {display}: Discord={self.YESNO[d]}, YouTube={self.YESNO[y]}.",
                    }
                )
        stop_zapret()
        msg_queue.put({"kind": "log", "text": "Поиск завершён."})
        msg_queue.put({"kind": "scan_done"})

    def _load_saved_config(self) -> None:
        for display, bat_name in load_working_strategies():
            self.add_working_card(display, bat_name)

    def on_scan_done(self) -> None:
        self.scan_running = False
        self.btn_scan.configure(state="normal")
        self.btn_stop_scan.configure(state="disabled")
        save_working_strategies(list(self.working_cards.keys()))

    def add_working_card(self, display: str, bat_name: str) -> None:
        key = (display, bat_name)
        if key in self.working_cards:
            return
        frame = ctk.CTkFrame(
            self.cards_container,
            fg_color=("gray85", "gray25"),
            corner_radius=8,
            cursor="hand2",
        )
        label = ctk.CTkLabel(frame, text=display, font=ctk.CTkFont(size=13))
        label.pack(padx=12, pady=10)
        frame.bind("<Button-1>", lambda e, k=key: self._on_card_click(k))
        label.bind("<Button-1>", lambda e, k=key: self._on_card_click(k))
        self.working_cards[key] = (frame, label)
        self._card_order.append(key)
        row, col = divmod(len(self._card_order) - 1, self._cards_per_row)
        frame.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
        self.cards_container.columnconfigure(col, weight=1)
        self._update_cards_scroll_region()

    def _remove_working_and_save(self, display: str, bat_name: str) -> None:
        key = (display, bat_name)
        if key in self.working_cards:
            frame, _ = self.working_cards[key]
            frame.destroy()
            del self.working_cards[key]
            if key in self._card_order:
                self._card_order.remove(key)
                self._relayout_cards()
            self.log_message("Сервисы Discord и YouTube недоступны. Стратегия отключена.")
            messagebox.showwarning(
                "Сервисы недоступны",
                "Сервисы Discord и YouTube недоступны.\nСтратегия отключена.",
            )
        if self.active_card_key == key:
            self.active_card_key = None
        save_working_strategies(list(self.working_cards.keys()))
        self._update_status_label()

    def _verify_services_after_start(self, display: str, bat_name: str) -> None:
        msg_queue.put({"kind": "log", "text": f"Проверка доступности сервисов для {display}..."})
        d = check_discord()
        y = check_youtube()
        if d and y:
            msg_queue.put(
                {"kind": "log", "text": f"  [OK] {display}: Discord и YouTube доступны."}
            )
            return
        msg_queue.put(
            {"kind": "verify_failed", "display": display, "bat_name": bat_name}
        )

    def _on_card_click(self, key: tuple[str, str]) -> None:
        if not self._ensure_zapret_dir():
            return
        display, bat_name = key
        if self.active_card_key == key:
            stop_zapret()
            self.active_card_key = None
            self._highlight_card(key, False)
            self.log_message(f"Остановлено: {display}")
        else:
            stop_zapret()
            if self.active_card_key:
                self._highlight_card(self.active_card_key, False)
            run_bat(bat_name)
            self.active_card_key = key
            self._highlight_card(key, True)
            self.log_message(f"Запущено: {display}")
            self.after(
                CHECK_AFTER_START_SEC * 1000,
                lambda d=display, b=bat_name: self._verify_services_after_start(d, b),
            )
        self._update_status_label()

    def _highlight_card(self, key: tuple[str, str], active: bool) -> None:
        if key not in self.working_cards:
            return
        frame, _ = self.working_cards[key]
        if active:
            frame.configure(fg_color=("green", "darkgreen"))
        else:
            frame.configure(fg_color=("gray85", "gray25"))
