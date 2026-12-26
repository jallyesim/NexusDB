from src.ui.app import NexusDBApp


def main():
    try:
        app = NexusDBApp()
        app.mainloop()
    except Exception as error:
        print(f"Gagal menjalankan NexusDB: {error}")
        raise


if __name__ == "__main__":
    main()
