import webbrowser


def open_browser(url: str):
    try:
        webbrowser.open(url, new=2)
    except Exception:
        pass
