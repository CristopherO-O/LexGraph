"""Inicialização da interface desktop."""

import os
import sys
from pathlib import Path

# Avoid loading the GTK/GNOME Qt platform theme, which can abort on systems
# with mismatched GSettings schemas (for example a missing XSettings key).
os.environ.setdefault("QT_QPA_PLATFORMTHEME", "generic")

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("LexGraph")
    app.setStyle("Fusion")
    window = MainWindow(ROOT)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
