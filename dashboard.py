#!/usr/bin/env python3
"""
HDT Dashboard — entry point.
Run:  python dashboard.py
"""

import sys

from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QStackedWidget
from PyQt6.QtCore import QTimer

from db import db
from ui.login import DBSetupScreen, LoginScreen
from ui.dashboard_screen import DashboardScreen
from ui.theme import C


class App(QWidget):
    """Root window — owns the screen stack and drives login → dashboard flow."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle('HDT Dashboard')
        self.setMinimumSize(920, 620)
        self.resize(1120, 720)
        self._center()
        self.setStyleSheet(f'background: {C["void"]};')

        self._stack = QStackedWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

        self._db_setup = DBSetupScreen()
        self._db_setup.connected.connect(self._after_connect)
        self._stack.addWidget(self._db_setup)   # index 0

        self._login = LoginScreen()
        self._login.login_ok.connect(self._on_login)
        self._stack.addWidget(self._login)       # index 1

        self._dashboard: DashboardScreen | None = None

        QTimer.singleShot(0, self._try_connect)

    def _center(self):
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - self.width())  // 2,
            (screen.height() - self.height()) // 2,
        )

    def _try_connect(self):
        ok, msg = db.try_connect()
        if ok:
            self._after_connect()
        else:
            self._db_setup.show_error(msg)
            self._stack.setCurrentIndex(0)

    def _after_connect(self):
        mode = 'login' if db.users.has_users() else 'register'
        self._login.set_mode(mode)
        self._stack.setCurrentWidget(self._login)

    def _on_login(self, username: str, user_id: str):
        self._login.stop()
        self._dashboard = DashboardScreen(username, user_id=user_id)
        self._stack.addWidget(self._dashboard)
        self._stack.setCurrentWidget(self._dashboard)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('HDT Dashboard')
    app.setStyle('Fusion')
    window = App()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
