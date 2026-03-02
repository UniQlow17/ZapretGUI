from app.gui import ZapretApp, process_queue


def main() -> None:
    app = ZapretApp()
    app.after(200, lambda: process_queue(app))
    app.mainloop()


if __name__ == "__main__":
    main()
