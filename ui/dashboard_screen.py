"""
DashboardScreen — top bar, sidebar navigation, tab content stack, status bar.
"""

from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QStackedWidget,
    QVBoxLayout, QHBoxLayout,
)
from PyQt6.QtCore import Qt, QTimer

from ui.theme import C, _label, _hline, _vline
from ui.widgets import SidebarTab
from ui.store import DataStore
from db import db
from ui.tabs.agents        import AgentsPanel
from ui.tabs.prompts       import PromptsPanel
from ui.tabs.knowledgebase import ToolsPanel
from ui.tabs.personalities import PersonalitiesPanel


class DashboardScreen(QWidget):

    TABS = [
        ('◈', 'Agents',        AgentsPanel),
        ('◇', 'Prompts',       PromptsPanel),
        ('▦', 'Knowledgebase', ToolsPanel),
        ('◯', 'Personalities', PersonalitiesPanel),
    ]

    def __init__(self, username: str, user_id: str = '', parent=None):
        super().__init__(parent)
        self._username = username
        self._user_id  = user_id
        self._tab_btns: list[SidebarTab] = []
        self._timers:   list[QTimer]     = []
        self._store = DataStore()
        self._store.user_id = user_id
        self._load_user_data()
        self.setStyleSheet(f'background: {C["abyss"]};')

        self._build()
        self._switch_tab(0)
        self._start_clock()

    def _load_user_data(self):
        if not db.connected or not self._store.user_id:
            return
        self._store.prompts       = db.prompts.all(self._store.user_id)
        self._store.personalities = db.personalities.all(self._store.user_id)
        self._store.articles      = db.articles.all(self._store.user_id)
        self._store.agents        = db.agents.all(self._store.user_id)

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_topbar())
        root.addWidget(_hline())

        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)
        body_row.addWidget(self._build_sidebar())
        body_row.addWidget(_vline())
        body_row.addWidget(self._build_content(), stretch=1)

        body_widget = QWidget()
        body_widget.setLayout(body_row)
        body_widget.setStyleSheet(f'background: {C["abyss"]};')
        root.addWidget(body_widget, stretch=1)

        root.addWidget(_hline())
        root.addWidget(self._build_statusbar())

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setFixedHeight(56)
        bar.setStyleSheet(f'background: {C["deep"]}; border: none;')

        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        logo = _label('[ HDT ]', C['cyan'], size=15, bold=True)
        logo.setContentsMargins(22, 0, 22, 0)
        row.addWidget(logo)
        row.addWidget(_vline())

        path = _label('DASHBOARD', C['ghost'], size=10, spacing='2px')
        path.setContentsMargins(20, 0, 20, 0)
        row.addWidget(path)
        row.addStretch()

        badge = QWidget()
        badge.setStyleSheet(f'background: {C["deep"]};')
        brow = QHBoxLayout(badge)
        brow.setContentsMargins(18, 0, 18, 0)
        brow.setSpacing(8)
        brow.addWidget(_label('●', C['jade'], size=10))
        brow.addWidget(_label(self._username.upper(), C['sub'], size=11, bold=True))
        row.addWidget(badge)
        row.addWidget(_vline())

        self._clock_lbl = _label('', C['ghost'], size=10)
        self._clock_lbl.setContentsMargins(18, 0, 18, 0)
        row.addWidget(self._clock_lbl)

        return bar

    def _build_sidebar(self) -> QWidget:
        sb = QFrame()
        sb.setFixedWidth(230)
        sb.setStyleSheet(f'background: {C["deep"]}; border: none;')

        vbox = QVBoxLayout(sb)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        nav_lbl = _label('NAVIGATION', C['ghost'], size=9, spacing='2px')
        nav_lbl.setContentsMargins(20, 14, 0, 10)
        vbox.addWidget(nav_lbl)

        for i, (icon, label, _) in enumerate(self.TABS):
            btn = SidebarTab(icon, label)
            btn.clicked.connect(lambda idx=i: self._switch_tab(idx))
            vbox.addWidget(btn)
            self._tab_btns.append(btn)

        vbox.addStretch()
        vbox.addWidget(_hline())
        ver = _label('v0.1.0  ·  hdt', C['ghost'], size=9)
        ver.setContentsMargins(20, 10, 0, 10)
        vbox.addWidget(ver)
        return sb

    def _build_content(self) -> QWidget:
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f'background: {C["abyss"]};')
        for _icon, _lbl, PanelCls in self.TABS:
            self._stack.addWidget(PanelCls(store=self._store))
        return self._stack

    def _build_statusbar(self) -> QWidget:
        bar = QFrame()
        bar.setFixedHeight(32)
        bar.setStyleSheet(f'background: {C["deep"]}; border: none;')

        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 0, 18, 0)
        row.setSpacing(16)
        row.addWidget(_label('●  SYSTEM READY', C['jade'], size=9))
        row.addWidget(_label('0 agents running   ·   0 errors', C['ghost'], size=9))
        row.addStretch()

        self._uptime_lbl = _label('', C['ghost'], size=9)
        row.addWidget(self._uptime_lbl)
        return bar

    def _switch_tab(self, idx: int):
        for i, btn in enumerate(self._tab_btns):
            btn.set_active(i == idx)
        self._stack.setCurrentIndex(idx)

    def _start_clock(self):
        t = QTimer(self)
        self._timers.append(t)
        t.timeout.connect(self._tick_clock)
        t.start(1000)
        self._tick_clock()

    def _tick_clock(self):
        now = datetime.now()
        self._clock_lbl.setText(now.strftime('%Y-%m-%d   %H:%M:%S'))
        self._uptime_lbl.setText(now.strftime('session  %H:%M:%S'))

    def stop(self):
        for t in self._timers:
            t.stop()
