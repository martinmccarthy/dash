"""
Shared low-level widgets:
  LoginBg      — painted scanline/grid background
  TermInput    — styled terminal input field
  SidebarTab   — clickable sidebar nav button
  EmptyState   — centred icon + title + body + optional CTA
  TabPanel     — base class for simple panels (header + empty state)
"""

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton,
    QLineEdit, QVBoxLayout, QHBoxLayout,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen

from ui.theme import C, _label, _hline


# ── Painted grid background ───────────────────────────────────────────────────

class LoginBg(QWidget):
    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(C['void']))

        w, h = self.width(), self.height()

        pen = QPen(QColor('#0c1220'))
        pen.setWidth(1)
        p.setPen(pen)
        for y in range(0, h, 4):
            p.drawLine(0, y, w, y)

        pen.setColor(QColor('#0a101c'))
        p.setPen(pen)
        for x in range(0, w, 60):
            p.drawLine(x, 0, x, h)

        pen = QPen(QColor(C['rim']))
        pen.setWidth(1)
        p.setPen(pen)
        arm, margin = 28, 18
        corners = [
            (margin,     margin,      1,  1),
            (w - margin, margin,     -1,  1),
            (margin,     h - margin,  1, -1),
            (w - margin, h - margin, -1, -1),
        ]
        for cx, cy, dx, dy in corners:
            p.drawLine(cx, cy, cx + dx * arm, cy)
            p.drawLine(cx, cy, cx, cy + dy * arm)

        p.end()


# ── Terminal-style input field ────────────────────────────────────────────────

class TermInput(QFrame):
    returnPressed = pyqtSignal()

    def __init__(self, placeholder: str = '', password: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedHeight(56)
        self._normal_ss = (
            f'QFrame {{ background: {C["surface"]}; border: 1px solid {C["edge"]}; }}'
        )
        self._focus_ss = (
            f'QFrame {{ background: {C["surface"]}; border: 1px solid {C["cyan"]}; }}'
        )
        self.setStyleSheet(self._normal_ss)

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 10, 0)
        row.setSpacing(6)

        self._prefix = QLabel('▸')
        self._prefix.setStyleSheet(
            f'color: {C["cyan"]}; font-family: Consolas; font-size: 15px; '
            f'background: transparent;'
        )
        row.addWidget(self._prefix)

        self.field = QLineEdit()
        self.field.setPlaceholderText(placeholder)
        if password:
            self.field.setEchoMode(QLineEdit.EchoMode.Password)
        self.field.setStyleSheet(
            f'QLineEdit {{ background: transparent; border: none; '
            f'color: {C["text"]}; font-family: Consolas; font-size: 14px; '
            f'selection-background-color: {C["cyan_lo"]}; '
            f'selection-color: {C["text"]}; }}'
        )
        self.field.focusInEvent  = self._field_focus_in
        self.field.focusOutEvent = self._field_focus_out
        self.field.returnPressed.connect(self.returnPressed)
        row.addWidget(self.field)

    def _field_focus_in(self, ev):
        QLineEdit.focusInEvent(self.field, ev)
        self.setStyleSheet(self._focus_ss)
        self._prefix.setStyleSheet(
            f'color: {C["white"]}; font-family: Consolas; font-size: 15px; '
            f'background: transparent;'
        )

    def _field_focus_out(self, ev):
        QLineEdit.focusOutEvent(self.field, ev)
        self.setStyleSheet(self._normal_ss)
        self._prefix.setStyleSheet(
            f'color: {C["cyan"]}; font-family: Consolas; font-size: 15px; '
            f'background: transparent;'
        )

    def text(self) -> str:
        return self.field.text()


# ── Sidebar tab button ────────────────────────────────────────────────────────

class SidebarTab(QWidget):
    clicked = pyqtSignal()

    def __init__(self, icon: str, label: str, parent=None):
        super().__init__(parent)
        self._active = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(56)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        self._bar = QFrame()
        self._bar.setFixedWidth(3)
        self._bar.setStyleSheet('background: transparent; border: none;')
        row.addWidget(self._bar)

        self._icon_lbl = QLabel(icon)
        self._icon_lbl.setFixedWidth(46)
        self._icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Consolas; font-size: 16px; '
            f'background: transparent;'
        )
        row.addWidget(self._icon_lbl)

        self._text_lbl = QLabel(label.upper())
        self._text_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Segoe UI; font-size: 11px; '
            f'font-weight: bold; letter-spacing: 2px; background: transparent;'
        )
        row.addWidget(self._text_lbl)
        row.addStretch()

    def set_active(self, active: bool):
        self._active = active
        if active:
            self.setStyleSheet(f'background: {C["card"]};')
            self._bar.setStyleSheet(f'background: {C["cyan"]}; border: none;')
            self._icon_lbl.setStyleSheet(
                f'color: {C["cyan"]}; font-family: Consolas; font-size: 16px; '
                f'background: {C["card"]};'
            )
            self._text_lbl.setStyleSheet(
                f'color: {C["text"]}; font-family: Segoe UI; font-size: 11px; '
                f'font-weight: bold; letter-spacing: 2px; background: {C["card"]};'
            )
        else:
            self.setStyleSheet(f'background: {C["deep"]};')
            self._bar.setStyleSheet('background: transparent; border: none;')
            self._icon_lbl.setStyleSheet(
                f'color: {C["sub"]}; font-family: Consolas; font-size: 16px; '
                f'background: {C["deep"]};'
            )
            self._text_lbl.setStyleSheet(
                f'color: {C["sub"]}; font-family: Segoe UI; font-size: 11px; '
                f'font-weight: bold; letter-spacing: 2px; background: {C["deep"]};'
            )

    def enterEvent(self, _ev):
        if not self._active:
            self.setStyleSheet(f'background: {C["surface"]};')

    def leaveEvent(self, _ev):
        if not self._active:
            self.setStyleSheet(f'background: {C["deep"]};')

    def mousePressEvent(self, _ev):
        self.clicked.emit()


# ── Empty state ───────────────────────────────────────────────────────────────

class EmptyState(QWidget):
    def __init__(self, icon: str, title: str, body: str,
                 btn_text: str = None, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f'background: {C["abyss"]};')

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        col = QWidget()
        col.setFixedWidth(340)
        col.setStyleSheet('background: transparent;')
        vbox = QVBoxLayout(col)
        vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.setSpacing(0)

        vbox.addWidget(
            _label(icon, C['ghost'], size=42),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        vbox.addSpacing(14)
        vbox.addWidget(
            _label(title, C['sub'], size=17, bold=True, family='Segoe UI'),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        vbox.addSpacing(10)

        body_lbl = QLabel(body)
        body_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body_lbl.setWordWrap(True)
        body_lbl.setStyleSheet(
            f'color: {C["ghost"]}; font-family: Segoe UI; font-size: 12px; '
            f'background: transparent;'
        )
        vbox.addWidget(body_lbl)

        if btn_text:
            vbox.addSpacing(26)
            btn = QPushButton(btn_text)
            btn.setFixedHeight(44)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {C['surface']}; color: {C['cyan']};
                    font-family: Consolas; font-size: 11px; font-weight: bold;
                    border: 1px solid {C['rim']}; padding: 0 24px; letter-spacing: 1px;
                }}
                QPushButton:hover {{
                    background: {C['rim']}; color: {C['text']};
                    border-color: {C['bright']};
                }}
            """)
            vbox.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)

        outer.addWidget(col)


# ── TabPanel base ─────────────────────────────────────────────────────────────

class TabPanel(QWidget):
    """Renders a header bar + divider + empty state. Subclass for real content."""
    TITLE    = ''
    SUBTITLE = ''
    BTN_TEXT = '+ NEW'
    ICON     = '◈'
    ES_TITLE = ''
    ES_BODY  = ''
    ES_BTN   = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f'background: {C["abyss"]};')
        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        vbox.addWidget(self._build_header())
        vbox.addWidget(_hline())
        vbox.addWidget(EmptyState(self.ICON, self.ES_TITLE, self.ES_BODY, self.ES_BTN))

    def _build_header(self) -> QWidget:
        hdr = QWidget()
        hdr.setFixedHeight(66)
        hdr.setStyleSheet(f'background: {C["abyss"]};')

        row = QHBoxLayout(hdr)
        row.setContentsMargins(28, 0, 28, 0)
        row.addWidget(_label(self.TITLE, C['cyan'], size=15, bold=True))
        if self.SUBTITLE:
            row.addWidget(_label(f'  /  {self.SUBTITLE}', C['ghost'], size=11))
        row.addStretch()

        btn = QPushButton(self.BTN_TEXT)
        btn.setFixedHeight(44)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['cyan']}; color: {C['void']};
                font-family: Consolas; font-size: 10px; font-weight: bold;
                border: none; padding: 0 16px; letter-spacing: 1px;
            }}
            QPushButton:hover {{ background: #ffffff; }}
        """)
        row.addWidget(btn)
        return hdr
