"""Windows desktop integration. Startup is changed only by the settings switch."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, QSettings, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

ON_WINDOWS = sys.platform == "win32"
STARTUP_KEY = r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_NAME = "YierBubuDesktopPet"


def startup_command():
    if getattr(sys, "frozen", False):
        args = [sys.executable]
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        args = [str(pythonw), str(Path(__file__).resolve().parents[1] / "run.py")]
    return subprocess.list2cmdline(args)


def startup_enabled():
    return ON_WINDOWS and QSettings(STARTUP_KEY, QSettings.Format.NativeFormat).value(
        STARTUP_NAME) == startup_command()


def set_startup(enabled):
    if not ON_WINDOWS:
        return False
    settings = QSettings(STARTUP_KEY, QSettings.Format.NativeFormat)
    if enabled:
        settings.setValue(STARTUP_NAME, startup_command())
    else:
        settings.remove(STARTUP_NAME)
    settings.sync()
    return settings.status() == QSettings.Status.NoError and startup_enabled() == enabled


def busy():
    if not ON_WINDOWS:
        return False
    state = ctypes.c_int()
    hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    return hr == 0 and state.value in (1, 2, 3, 4, 6)


class Instance(QObject):
    restore = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._connect)

    def primary(self, name):
        # Windows permits multiple servers with the same pipe name. Take the
        # per-session mutex first, then use a local pipe to call the pet back.
        if ON_WINDOWS:
            create = ctypes.WinDLL("kernel32", use_last_error=True).CreateMutexW
            create.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
            create.restype = wintypes.HANDLE
            self.mutex = create(None, False, "Local\\" + name)
            if not self.mutex:
                raise ctypes.WinError(ctypes.get_last_error())
            first = ctypes.get_last_error() != 183
            if first:
                return self.server.listen(name)
        elif self.server.listen(name):
            return True
        client = QLocalSocket()
        client.connectToServer(name)
        if client.waitForConnected(800):
            client.disconnectFromServer()
        return False

    def _connect(self):
        while self.server.hasPendingConnections():
            self.server.nextPendingConnection().deleteLater()
        self.restore.emit()


class SessionFilter(QAbstractNativeEventFilter):
    """Observe lock and power events on a stable, dedicated top-level HWND."""
    def __init__(self, app, window, callback):
        super().__init__()
        self.callback = callback
        self.hwnd = int(window.winId())
        self.blocked = set()
        if ON_WINDOWS:
            ctypes.windll.wtsapi32.WTSRegisterSessionNotification(wintypes.HWND(self.hwnd), 0)
            app.installNativeEventFilter(self)
            app.aboutToQuit.connect(self.unregister)

    def unregister(self):
        if ON_WINDOWS:
            ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(wintypes.HWND(self.hwnd))

    def nativeEventFilter(self, kind, message):
        if kind == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.hWnd == self.hwnd and msg.message in (0x02B1, 0x0218):
                self.update(msg.message, msg.wParam)
        return False, 0

    def update(self, message, event):
        before = bool(self.blocked)
        if message == 0x02B1:
            if event in (2, 4, 7):
                self.blocked.add("lock" if event == 7 else "disconnect")
            elif event in (1, 3, 8):
                self.blocked.discard("lock" if event == 8 else "disconnect")
        elif event == 4:
            self.blocked.add("suspend")
        elif event in (7, 18):
            self.blocked.discard("suspend")
        if before != bool(self.blocked):
            self.callback(bool(self.blocked))
