import ctypes
import os
import sys
import threading
import time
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
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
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

    try:
        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        pref = 1 if is_maximized else 2
        val = ctypes.c_int(pref)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_uint(DWMWA_WINDOW_CORNER_PREFERENCE),
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
    except Exception:
        pass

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
        rgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, diameter, diameter)
        user32.SetWindowRgn(ctypes.c_void_p(hwnd), rgn, True)
    except Exception:
        pass


def bring_window_to_front(window):
    if sys.platform != 'win32':
        return
    hwnd = get_window_hwnd(window)
    if not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        SW_RESTORE = 9
        user32.ShowWindow(ctypes.c_void_p(hwnd), SW_RESTORE)
        user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
    except Exception:
        pass


def start_hotkey_listener(window, api, stop_event):
    if sys.platform != 'win32':
        return
    user32 = ctypes.windll.user32
    VK_CONTROL = 0x11
    VK_F = 0x46
    VK_G = 0x47
    was_down = False
    last_trigger = 0.0

    while not stop_event.is_set():
        ctrl = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
        f_key = (user32.GetAsyncKeyState(VK_F) & 0x8000) != 0
        g_key = (user32.GetAsyncKeyState(VK_G) & 0x8000) != 0
        all_down = ctrl and f_key and g_key

        if all_down and not was_down and (time.monotonic() - last_trigger > 1.0):
            last_trigger = time.monotonic()
            bring_window_to_front(window)
            apply_rounded_corners(window, is_maximized=api._maximized)
            try:
                window.evaluate_js('if (window.triggerQuickLaunch) window.triggerQuickLaunch();')
            except Exception:
                pass

        was_down = all_down
        time.sleep(0.025)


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
    stop_event = threading.Event()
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

    def on_closing():
        stop_event.set()

    window.events.shown += schedule_round
    window.events.resized += lambda w, h: apply_rounded_corners(window, is_maximized=api._maximized)
    window.events.closing += on_closing

    hotkey_thread = threading.Thread(
        target=start_hotkey_listener, args=(window, api, stop_event), daemon=True
    )
    hotkey_thread.start()
    webview.start(debug=False)
    stop_event.set()
