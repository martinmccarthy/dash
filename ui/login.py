"""
Login screens:
  DBSetupScreen  — shown when MongoDB is unreachable; lets user set URI
  LoginScreen    — login + first-run registration (mode toggle)
"""

from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal

from db import db, get_uri
from ui.theme import C, _label, _hline, _vline
from ui.widgets import LoginBg, TermInput


# ── Database setup screen ─────────────────────────────────────────────────────

class DBSetupScreen(QWidget):
    connected = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        self._bg = LoginBg(self)
        self._bg.lower()

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setContentsMargins(0, 0, 0, 0)

        col = QWidget()
        col.setFixedWidth(480)
        col.setStyleSheet('background: transparent;')
        outer.addWidget(col)

        vbox = QVBoxLayout(col)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        title = _label('[  HDT  ]', C['cyan'], size=22, bold=True)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(title)
        vbox.addSpacing(8)
        sub = _label('database configuration required', C['sub'], size=11)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(sub)
        vbox.addSpacing(32)

        card = QFrame()
        card.setObjectName('dbCard')
        card.setStyleSheet(
            f'#dbCard {{ background: {C["surface"]}; border: 1px solid {C["rim"]}; }}'
        )
        vbox.addWidget(card)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 30, 40, 30)
        cl.setSpacing(0)

        hdr = QHBoxLayout()
        hdr.addWidget(_label('CONNECT DATABASE', C['amber'], size=13, bold=True))
        hdr.addStretch()
        hdr.addWidget(_label('// MongoDB', C['ghost'], size=10))
        cl.addLayout(hdr)
        cl.addSpacing(8)
        cl.addWidget(_hline(C['rim']))
        cl.addSpacing(20)

        info = _label(
            'Enter a MongoDB connection URI.\n'
            'Local:   mongodb://localhost:27017\n'
            'Atlas:   mongodb+srv://user:pass@cluster.mongodb.net/',
            C['sub'], size=10,
        )
        info.setWordWrap(True)
        cl.addWidget(info)
        cl.addSpacing(18)

        cl.addWidget(_label('CONNECTION URI', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(6)
        self._uri_in = TermInput(placeholder='mongodb://localhost:27017')
        self._uri_in.field.setText(get_uri())
        self._uri_in.returnPressed.connect(self._attempt_connect)
        cl.addWidget(self._uri_in)
        cl.addSpacing(8)

        self._status_lbl = QLabel('')
        self._status_lbl.setWordWrap(True)
        self._status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_lbl.setStyleSheet(
            f'color: {C["rose"]}; font-family: Consolas; font-size: 10px; '
            f'background: transparent;'
        )
        cl.addWidget(self._status_lbl)
        cl.addSpacing(14)

        self._btn = QPushButton('TEST CONNECTION  ›')
        self._btn.setFixedHeight(50)
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['amber']}; color: {C['void']};
                font-family: Consolas; font-size: 14px; font-weight: bold;
                border: none; letter-spacing: 1px;
            }}
            QPushButton:hover    {{ background: #ffffff; }}
            QPushButton:disabled {{ background: {C['edge']}; color: {C['sub']}; }}
        """)
        self._btn.clicked.connect(self._attempt_connect)
        cl.addWidget(self._btn)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._bg.setGeometry(0, 0, self.width(), self.height())

    def show_error(self, msg: str):
        self._status_lbl.setText(f'⚠  {msg}')
        self._status_lbl.setStyleSheet(
            f'color: {C["rose"]}; font-family: Consolas; font-size: 10px; '
            f'background: transparent;'
        )
        self._btn.setEnabled(True)
        self._btn.setText('TEST CONNECTION  ›')

    def _attempt_connect(self):
        uri = self._uri_in.text().strip()
        if not uri:
            self.show_error('URI cannot be empty.')
            return
        self._status_lbl.setText('')
        self._btn.setEnabled(False)
        self._btn.setText('CONNECTING…')
        QApplication.processEvents()
        ok, msg = db.try_connect(uri)
        if ok:
            self._status_lbl.setStyleSheet(
                f'color: {C["jade"]}; font-family: Consolas; font-size: 10px; '
                f'background: transparent;'
            )
            self._status_lbl.setText('● Connected successfully')
            QTimer.singleShot(500, self.connected.emit)
        else:
            self.show_error(msg)


# ── Login / register screen ───────────────────────────────────────────────────

class LoginScreen(QWidget):
    login_ok = pyqtSignal(str, str)   # display_name, user_id

    _TITLE    = 'HDT DASH'
    _SUBTITLE = 'Human Digital Twin Terminal  ·  operational'

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tw_title_pos = 0
        self._tw_sub_pos   = 0
        self._timers: list[QTimer] = []
        self._mode = 'login'

        self._build()
        self._start_clock()
        self._start_typewriter()

    def _build(self):
        self._bg = LoginBg(self)
        self._bg.lower()

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setContentsMargins(0, 0, 0, 0)

        col = QWidget()
        col.setFixedWidth(440)
        col.setStyleSheet('background: transparent;')
        outer.addWidget(col)

        vbox = QVBoxLayout(col)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        logo_row = QHBoxLayout()
        logo_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_row.setSpacing(0)
        logo_row.addWidget(_label('[  ', C['rim'], size=30, bold=True))
        self._title_lbl  = _label('',  C['text'], size=30, bold=True)
        self._cursor_lbl = _label('_', C['cyan'], size=30, bold=True)
        logo_row.addWidget(self._title_lbl)
        logo_row.addWidget(self._cursor_lbl)
        logo_row.addWidget(_label('  ]', C['rim'], size=30, bold=True))
        vbox.addLayout(logo_row)
        vbox.addSpacing(8)

        self._sub_lbl = _label('', C['sub'], size=11, spacing='1px')
        self._sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(self._sub_lbl)
        vbox.addSpacing(36)

        card = QFrame()
        card.setObjectName('loginCard')
        card.setStyleSheet(
            f'#loginCard {{ background: {C["surface"]}; border: 1px solid {C["rim"]}; }}'
        )
        vbox.addWidget(card)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 30, 40, 30)
        cl.setSpacing(0)

        hdr = QHBoxLayout()
        self._mode_title_lbl = _label('AUTHENTICATE', C['cyan'], size=13, bold=True)
        self._mode_hint_lbl  = _label('// enter credentials', C['ghost'], size=10)
        hdr.addWidget(self._mode_title_lbl)
        hdr.addStretch()
        hdr.addWidget(self._mode_hint_lbl)
        cl.addLayout(hdr)
        cl.addSpacing(8)
        cl.addWidget(_hline(C['rim']))
        cl.addSpacing(22)

        cl.addWidget(self._field_label('USERNAME'))
        cl.addSpacing(4)
        self._user_in = TermInput(placeholder='enter username…')
        self._user_in.returnPressed.connect(self._attempt_login)
        cl.addWidget(self._user_in)
        cl.addSpacing(14)

        cl.addWidget(self._field_label('PASSWORD'))
        cl.addSpacing(4)
        self._pass_in = TermInput(placeholder='enter password…', password=True)
        self._pass_in.returnPressed.connect(self._attempt_login)
        cl.addWidget(self._pass_in)
        cl.addSpacing(14)

        self._confirm_wrap = QWidget()
        self._confirm_wrap.setStyleSheet('background: transparent;')
        cw = QVBoxLayout(self._confirm_wrap)
        cw.setContentsMargins(0, 0, 0, 0)
        cw.setSpacing(4)
        cw.addWidget(self._field_label('CONFIRM PASSWORD'))
        self._confirm_in = TermInput(placeholder='confirm password…', password=True)
        self._confirm_in.returnPressed.connect(self._attempt_login)
        cw.addWidget(self._confirm_in)
        self._confirm_wrap.setVisible(False)
        cl.addWidget(self._confirm_wrap)
        cl.addSpacing(4)

        self._err_lbl = QLabel('')
        self._err_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._err_lbl.setStyleSheet(
            f'color: {C["rose"]}; font-family: Consolas; font-size: 11px; '
            f'background: transparent;'
        )
        cl.addWidget(self._err_lbl)
        cl.addSpacing(8)

        self._login_btn = QPushButton('INITIALIZE SESSION  ›')
        self._login_btn.setFixedHeight(50)
        self._login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._login_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['cyan']}; color: {C['void']};
                font-family: Consolas; font-size: 14px; font-weight: bold;
                border: none; letter-spacing: 1px;
            }}
            QPushButton:hover    {{ background: #ffffff; }}
            QPushButton:disabled {{ background: {C['cyan_lo']}; color: {C['sub']}; }}
        """)
        self._login_btn.clicked.connect(self._attempt_login)
        cl.addWidget(self._login_btn)
        cl.addSpacing(14)

        self._toggle_btn = QPushButton('CREATE ACCOUNT  ›')
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C['ghost']};
                font-family: Consolas; font-size: 10px;
                border: none; text-align: center; padding: 0;
            }}
            QPushButton:hover {{ color: {C['cyan']}; }}
        """)
        self._toggle_btn.clicked.connect(self._toggle_mode)
        cl.addWidget(self._toggle_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        vbox.addSpacing(16)
        vbox.addWidget(
            _label('HDT — Human Digital Twin Terminal  ·  v0.1.0', C['ghost'], size=10),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )

        self._clock_lbl = _label('', C['ghost'], size=10)
        self._clock_lbl.setParent(self)

    def _field_label(self, text: str) -> QLabel:
        return _label(text, C['ghost'], size=10, bold=True, spacing='2px')

    # ── Mode ─────────────────────────────────────────────────────────────────

    def set_mode(self, mode: str):
        self._mode = mode
        self._err_lbl.setText('')
        if mode == 'register':
            self._mode_title_lbl.setText('CREATE ACCOUNT')
            self._mode_hint_lbl.setText('// new registration')
            self._confirm_wrap.setVisible(True)
            self._login_btn.setText('CREATE ACCOUNT  ›')
            self._toggle_btn.setText('← BACK TO LOGIN')
        else:
            self._mode_title_lbl.setText('AUTHENTICATE')
            self._mode_hint_lbl.setText('// enter credentials')
            self._confirm_wrap.setVisible(False)
            self._login_btn.setText('INITIALIZE SESSION  ›')
            self._toggle_btn.setText('CREATE ACCOUNT  ›')

    def _toggle_mode(self):
        self.set_mode('register' if self._mode == 'login' else 'login')

    # ── Geometry ──────────────────────────────────────────────────────────────

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._bg.setGeometry(0, 0, self.width(), self.height())
        self._clock_lbl.adjustSize()
        self._clock_lbl.move(
            self.width()  - self._clock_lbl.width()  - 18,
            self.height() - self._clock_lbl.height() - 12,
        )

    # ── Auth ──────────────────────────────────────────────────────────────────

    def _attempt_login(self):
        if self._mode == 'register':
            self._do_register()
        else:
            self._do_login()

    def _do_login(self):
        u = self._user_in.text().strip()
        p = self._pass_in.text()
        if not u or not p:
            self._err_lbl.setText('⚠  credentials required')
            return
        self._err_lbl.setText('')
        self._login_btn.setEnabled(False)
        self._login_btn.setText('AUTHENTICATING…')
        QApplication.processEvents()

        ok, msg, user = db.users.authenticate(u, p)
        if ok:
            QTimer.singleShot(400, lambda: self.login_ok.emit(
                user['display_name'], str(user['_id'])
            ))
        else:
            self._err_lbl.setText(f'⚠  {msg}')
            self._login_btn.setEnabled(True)
            self._login_btn.setText('INITIALIZE SESSION  ›')

    def _do_register(self):
        u = self._user_in.text().strip()
        p = self._pass_in.text()
        c = self._confirm_in.text()
        if not u or not p or not c:
            self._err_lbl.setText('⚠  all fields required')
            return
        if p != c:
            self._err_lbl.setText('⚠  passwords do not match')
            return
        self._err_lbl.setText('')
        self._login_btn.setEnabled(False)
        self._login_btn.setText('CREATING ACCOUNT…')
        QApplication.processEvents()

        ok, msg = db.users.create(u, p)
        if ok:
            _, _, user = db.users.authenticate(u, p)
            QTimer.singleShot(400, lambda: self.login_ok.emit(
                user['display_name'], str(user['_id'])
            ))
        else:
            self._err_lbl.setText(f'⚠  {msg}')
            self._login_btn.setEnabled(True)
            self._login_btn.setText('CREATE ACCOUNT  ›')

    # ── Animations ────────────────────────────────────────────────────────────

    def _start_typewriter(self):
        def step():
            if self._tw_title_pos <= len(self._TITLE):
                self._title_lbl.setText(self._TITLE[:self._tw_title_pos])
                self._tw_title_pos += 1
                QTimer.singleShot(85, step)
            else:
                self._start_cursor_blink()
                QTimer.singleShot(450, self._start_subtitle)
        QTimer.singleShot(200, step)

    def _start_subtitle(self):
        def step():
            if self._tw_sub_pos <= len(self._SUBTITLE):
                self._sub_lbl.setText(self._SUBTITLE[:self._tw_sub_pos])
                self._tw_sub_pos += 1
                QTimer.singleShot(36, step)
        step()

    def _start_cursor_blink(self):
        t = QTimer(self)
        self._timers.append(t)
        state = [True]
        def blink():
            self._cursor_lbl.setText('_' if state[0] else ' ')
            state[0] = not state[0]
        t.timeout.connect(blink)
        t.start(520)

    def _start_clock(self):
        t = QTimer(self)
        self._timers.append(t)
        t.timeout.connect(self._tick_clock)
        t.start(1000)
        self._tick_clock()

    def _tick_clock(self):
        self._clock_lbl.setText(datetime.now().strftime('%Y-%m-%d   %H:%M:%S'))
        self._clock_lbl.adjustSize()

    def stop(self):
        for t in self._timers:
            t.stop()
