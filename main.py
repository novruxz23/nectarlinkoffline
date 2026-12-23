import ctypes
import os
import sys
import threading
from pathlib import Path
import webview


def resource_path(rel_path):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


def get_window_hwnd(window):
    try:
        return window.native.Handle.ToInt32()
    except Exception:
        try:
            return int(window.native.Handle)
        except Exception:
            return None


def get_dpi_scale(hwnd):
    try:
        dpi = ctypes.windll.user32.GetDpiForWindow(ctypes.c_void_p(hwnd))
        if dpi and dpi > 0:
            return dpi / 96.0
    except Exception:
        pass
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        if dpi and dpi > 0:
            return dpi / 96.0
    except Exception:
        pass
    return 1.0


def apply_rounded_corners(window, radius=24, is_maximized=False):
    if sys.platform != 'win32':
        return
    hwnd = get_window_hwnd(window)
    if not hwnd:
        return

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    # Remove Windows 10/11 frame shadow artifact outside rounded region on Win11
    try:
        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        pref = 1 if is_maximized else 2  # 1 = DONOTROUND, 2 = ROUND
        val = ctypes.c_int(pref)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_uint(DWMWA_WINDOW_CORNER_PREFERENCE),
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
    except Exception:
        pass

    # Physically clip the window HWND (removes all 4 square white corners completely!)
    try:
        if is_maximized:
            user32.SetWindowRgn(ctypes.c_void_p(hwnd), None, True)
            return

        rect = (ctypes.c_long * 4)()
        if not user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            return
        w = rect[2] - rect[0]
        h = rect[3] - rect[1]
        if w <= 0 or h <= 0:
            return

        scale = get_dpi_scale(hwnd)
        diameter = max(2, int(round(radius * 2 * scale)))
        # CreateRoundRectRgn physically cuts off the 4 outer square corners
        rgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, diameter, diameter)
        user32.SetWindowRgn(ctypes.c_void_p(hwnd), rgn, True)
    except Exception:
        pass


class WindowApi:
    def __init__(self):
        self._window = None
        self._maximized = False

    def set_window(self, window):
        self._window = window

    def minimize(self):
        if self._window:
            self._window.minimize()

    def toggle_maximize(self):
        if not self._window:
            return
        if self._maximized:
            self._window.restore()
            self._maximized = False
        else:
            self._window.maximize()
            self._maximized = True
        apply_rounded_corners(self._window, is_maximized=self._maximized)
        threading.Timer(0.08, lambda: apply_rounded_corners(self._window, is_maximized=self._maximized)).start()

    def close(self):
        if self._window:
            self._window.destroy()


if __name__ == '__main__':
    api = WindowApi()
    html_file = resource_path(os.path.join('www', 'index.html'))
    html_uri = Path(html_file).resolve().as_uri()

    window = webview.create_window(
        'GitKolay',
        url=html_uri,
        width=490,
        height=760,
        min_size=(380, 620),
        background_color='#f4f5f7',
        frameless=True,
        easy_drag=False,
        js_api=api,
    )
    api.set_window(window)

    def schedule_round():
        apply_rounded_corners(window, is_maximized=api._maximized)
        threading.Timer(0.25, lambda: apply_rounded_corners(window, is_maximized=api._maximized)).start()

    window.events.shown += schedule_round
    window.events.resized += lambda w, h: apply_rounded_corners(window, is_maximized=api._maximized)
    webview.start(debug=False)
