"""Anonymous keyboard pulses and pointer movement for the desktop companion."""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from time import monotonic

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QWidget

from .windows import ON_WINDOWS


class Device(ctypes.Structure):
    _fields_ = [("page", wintypes.USHORT), ("usage", wintypes.USHORT),
                ("flags", wintypes.DWORD), ("target", wintypes.HWND)]


LEFT, RIGHT, MIDDLE, UP, DOWN = 1, 2, 4, 8, 16


class MousePacket(ctypes.Structure):
    # RAWINPUTHEADER followed by RAWMOUSE, including its aligned button union.
    _fields_ = [("kind", wintypes.DWORD), ("length", wintypes.DWORD),
                ("device", wintypes.HANDLE), ("param", wintypes.WPARAM),
                ("flags", wintypes.USHORT), ("pad", wintypes.USHORT),
                ("buttons", wintypes.USHORT), ("wheel", wintypes.SHORT),
                ("unused", wintypes.DWORD * 4)]


class DevicePulse(QAbstractNativeEventFilter):
    """Separate message targets ensure mouse decoding never touches keyboard data."""
    usage = 6
    def __init__(self, app):
        super().__init__()
        self.window = QWidget()
        self.hwnd = int(self.window.winId())
        self.pending = 0
        self.registered = False
        self.app = app
        if ON_WINDOWS:
            app.installNativeEventFilter(self)

    def enable(self, enabled):
        if not ON_WINDOWS or self.registered == enabled:
            return
        self.pending = 0
        # RIDEV_INPUTSINK or RIDEV_REMOVE. The OS continues normal key delivery.
        device = Device(1, self.usage, 0x100 if enabled else 1, self.hwnd if enabled else None)
        if ctypes.windll.user32.RegisterRawInputDevices(ctypes.byref(device), 1, ctypes.sizeof(device)):
            self.registered = enabled
        else:
            logging.warning("Windows 未能切换设备活动通知：%s", self.usage)

    def nativeEventFilter(self, kind, message):
        if self.registered and kind == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.hWnd == self.hwnd and msg.message == 0x00FF:  # WM_INPUT
                self.receive(msg.lParam)
        return False, 0

    def receive(self, _):
        self.pending = 1

    def close(self):
        self.enable(False)
        self.app.removeNativeEventFilter(self)


class MousePulse(DevicePulse):
    usage = 2

    def receive(self, handle):
        packet = MousePacket()
        size = wintypes.UINT(ctypes.sizeof(packet))
        n = ctypes.windll.user32.GetRawInputData(
            wintypes.HANDLE(handle), 0x10000003, ctypes.byref(packet),
            ctypes.byref(size), MousePacket.flags.offset)
        if n != ctypes.sizeof(packet) or packet.kind != 0:
            return
        flags = packet.buttons
        # Capture even a click that begins and ends between display frames.
        self.pending |= (flags & 1) | ((flags & 4) >> 1) | ((flags & 16) >> 2)
        if flags & 0x400 and packet.wheel:
            self.pending = (self.pending & 7) | (UP if packet.wheel > 0 else DOWN)


def mouse_buttons():
    """Only query the three mouse buttons to sustain a held pose."""
    if not ON_WINDOWS:
        return 0
    mouse = ctypes.windll.user32.GetAsyncKeyState
    return sum(button for button in (LEFT, RIGHT, MIDDLE) if mouse(button) & 0x8000)


class Activity(QObject):
    # One notification per visual frame regardless of keyboard repeat rate.
    changed = Signal(bool, int, float, float)

    def __init__(self, app, parent):
        super().__init__(parent)
        self.keys = DevicePulse(app)
        self.mouse = MousePulse(app)
        self.timer = QTimer(self, interval=25)
        self.timer.timeout.connect(self.sample)
        self.enabled = (False, False, False)
        self.position = None
        self.buttons = 0
        self.x = self.y = 0.
        self.last_key = -1.

    def configure(self, keyboard, follow, clap):
        flags = (keyboard, follow, clap)
        if flags == self.enabled:
            return
        self.enabled = flags
        self.keys.enable(keyboard)
        self.mouse.enable(clap)
        self.keys.pending = self.mouse.pending = 0
        self.buttons = mouse_buttons() if clap else 0
        self.position = QCursor.pos() if follow else None
        self.x = self.y = 0.
        if any(flags):
            self.timer.start()
        else:
            self.timer.stop()

    def sample(self):
        keyboard, follow, clap = self.enabled
        now = monotonic()
        pulse = keyboard and self.keys.pending and now - self.last_key >= .075
        if pulse:
            self.keys.pending = False
            self.last_key = now
        pressed = mouse_buttons() if clap else 0
        click = (pressed & ~self.buttons) | self.mouse.pending
        self.mouse.pending = 0
        released = self.buttons & ~pressed
        self.buttons = pressed
        before = self.x, self.y
        if follow:
            pos = QCursor.pos()
            delta = pos - self.position
            self.position = pos
            self.x = self.ease(self.x, delta.x())
            self.y = self.ease(self.y, delta.y())
        if pulse or click or released or before != (self.x, self.y):
            self.changed.emit(pulse, click, self.x, self.y)

    @staticmethod
    def ease(value, delta):
        goal = max(-1., min(1., delta / 14))
        value += (goal - value) * (.42 if delta else .17)
        return 0. if abs(value) < .025 else value

    def close(self):
        self.timer.stop()
        self.keys.close()
        self.mouse.close()
