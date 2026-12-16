"""Small line icons and the warm desktop palette used throughout the application."""
from functools import lru_cache

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

INK = "#4A342C"
ACCENT = "#BD4C30"

GLYPHS = {
    "keyboard": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h.2M10 9h.2M14 9h.2M18 9h.2M6 12h.2M10 12h.2M14 12h.2M18 12h.2M9 15.5h6"/>',
    "paw": '<g fill="currentColor" stroke="none"><ellipse cx="4" cy="10" rx="2.5" ry="3.5" transform="rotate(-22 4 10)"/><ellipse cx="9" cy="5.7" rx="2.45" ry="3.5"/><ellipse cx="15" cy="5.7" rx="2.45" ry="3.5"/><ellipse cx="20" cy="10" rx="2.5" ry="3.5" transform="rotate(22 20 10)"/><path d="M5 18 C5 15 9 10 12 10 S19 15 19 18 Q19 23 14 21 Q12 20 10 21 Q5 23 5 18"/></g>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 6.7V12l3.4 2.2"/>',
    "focus": '<circle cx="12" cy="14" r="8"/><path d="M10 2h4m-2 0v4m6 2 2-2m-8 8 3-4"/>',
    "heart": '<path d="M12 20S2.5 14.5 2.5 8.5A5 5 0 0 1 12 6a5 5 0 0 1 9.5 2.5C21.5 14.5 12 20 12 20Z"/>',
    "settings": '<path d="M4 7h8m5 0h3M4 17h3m5 0h8"/><circle cx="14.5" cy="7" r="2.5"/><circle cx="9.5" cy="17" r="2.5"/>',
    "close": '<path d="m6 6 12 12M6 18 18 6"/>',
    "hide": '<path d="M5 12h14"/>',
    "start": '<path d="M7 5q0-2 2-1l11 7q1.5 1 0 2L9 20q-2 1-2-1Z" fill="currentColor" stroke="none"/>',
    "pause": '<path d="M8 5v14M16 5v14" stroke-width="3.8"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "moon": '<path d="M20.8 14A9 9 0 0 1 10 3.2 9 9 0 1 0 20.8 14Z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
    "tea": '<path d="M4 9h13v4a6 6 0 0 1-6 6h-1a6 6 0 0 1-6-6Zm13 0h2a3 3 0 0 1 0 6h-2M8 3v2m5-2v2M3 21h16"/>',
    "pin": '<path d="m8 3-1 8-3 3v1h16v-1l-3-3-1-8M6 3h12m-6 12v6"/>',
    "eye": '<path d="M2 12q10-15 20 0-10 15-20 0Z"/><circle cx="12" cy="12" r="3"/>',
    "home": '<path d="m3 11 9-8 9 8m-16-1v10h5v-6h4v6h5V10"/>',
    "power": '<path d="M12 2v9m5-6a9 9 0 1 1-10 0"/>',
    "note": '<path d="M9 17V6l11-2v11M9 10l11-2"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/><ellipse cx="17" cy="16" rx="3" ry="2.5"/>',
    "star": '<path d="m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z"/>',
    "size": '<path d="M4 10V4h6m10 10v6h-6M4 4l6 6m10 10-6-6"/>',
    "cursor": '<path d="m4 3 16 8-7 2-2 7Z"/>',
}


@lru_cache(maxsize=90)
def icon(name, color=INK, side=18):
    glyph = GLYPHS[name].replace("currentColor", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
           f'stroke-linejoin="round">{glyph}</svg>')
    canvas = QPixmap(side * 3, side * 3)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    canvas.setDevicePixelRatio(3)
    result = QIcon(canvas)
    result.addPixmap(canvas, QIcon.Mode.Active)
    return result


STYLE = """
QWidget { color: #49322B; font-family: 'Microsoft YaHei UI'; font-size: 13px; }
QPushButton, QComboBox, QSpinBox {
    border: 1px solid #ECDFD4; border-radius: 11px; background: #FFFEFC;
    padding: 4px 7px; font-weight: 500; }
QPushButton:hover, QComboBox:hover { background: #FFF1E6; border-color: #E5B396; }
QPushButton:pressed { background: #F9DBCA; }
QPushButton:checked { background: #FFE6D5; color: #A34026; font-weight: 600; border: 1px solid #EC9B73; }
QPushButton:disabled { color: #B4A49D; background: #F6F1EC; border-color: transparent; }
QPushButton#primary { background: #C95334; color: white; font-weight: 600; font-size: 15px;
    border-radius: 14px; border: none; }
QPushButton#primary:hover { background: #B84528; }
QPushButton#primary:pressed { background: #A64126; }
QPushButton#close, QPushButton#tab, QPushButton#link {
    border: none; background: transparent; color: #775D52; }
QPushButton#tab { padding: 0; font-size: 14px; }
QPushButton#close { padding: 0; border-radius: 14px; }
QPushButton#link { color: #A3432B; padding: 2px; }
QPushButton#tab:hover, QPushButton#close:hover, QPushButton#link:hover { background: #F7E8DA; }
QPushButton#tab:checked { color: #A84126; background: #FFFEFC; font-weight: 600; }
QFrame#tabs { background: #F3EAE0; border-radius: 15px; }
QFrame#card { background: #FFFEFC; border-radius: 15px; border: 1px solid #EEE2D7; }
QFrame#line { background: #EFE2D7; }
QLabel#muted { color: #826B5E; font-size: 12px; }
QLabel#section { font-size: 14px; font-weight: 600; }
QLabel#title { font-size: 17px; font-weight: 700; }
QComboBox { padding-left: 10px; }
QComboBox::drop-down { width: 21px; border: none; background: transparent; }
QComboBox QAbstractItemView { background: #FFFCF7; selection-background-color: #FFE6D5;
    selection-color: #6C3623; outline: 0; }
QSpinBox { padding: 3px; font-size: 14px; }
QMenu { padding: 6px; background: #FFFCF7; border: 1px solid #E9DACC; }
QMenu::item { padding: 7px 30px 7px 19px; border-radius: 6px; }
QMenu::item:selected { background: #FFE9DB; color: #74301F; }
QMenu::item:disabled { color: #B3A49D; }
QMenu::separator { height: 1px; background: #EBDED2; margin: 5px 8px; }
QMenu::icon { padding-left: 7px; }
QMenu::indicator { left: 9px; }
QToolTip { background: #513D32; color: white; border: none; padding: 5px; }
"""
