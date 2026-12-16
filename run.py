"""Launch the Windows pet from source or the packaged distribution."""
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from yierbubu import NAME, VERSION
from yierbubu.controller import Controller
from yierbubu.style import STYLE
from yierbubu.windows import Instance


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("YierBubu")
    app.setApplicationDisplayName(NAME)
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)

    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "YierBubu"
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[RotatingFileHandler(root / "app.log", encoding="utf-8", maxBytes=250000, backupCount=1)])
    instance = Instance(app)
    if not instance.primary("YierBubu.DesktopPet.v1"):
        return 0

    def report(exc_type, value, tb):
        logging.error("未处理的异常", exc_info=(exc_type, value, tb))
        if sys.stderr:
            sys.__excepthook__(exc_type, value, tb)

    sys.excepthook = report
    try:
        controller = Controller(app, root / "profile.json")
    except Exception:
        logging.exception("启动失败")
        QMessageBox.critical(None, NAME, f"桌宠未能启动，详细信息已保存到 {root / 'app.log'}")
        return 1
    instance.restore.connect(controller.restore)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
