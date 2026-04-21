"""
Agents tab — assembles prompt + personality + KB articles into an agent config.
  AgentEditor   — form for building a new agent
  AgentCard     — saved agent list item
  AgentsPanel   — full panel with empty/list/editor stacking
"""

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QRadioButton, QCheckBox, QButtonGroup,
)
from PyQt6.QtCore import Qt, pyqtSignal

from ui.theme import C, _label, _hline, _vline
from ui.widgets import EmptyState, TermInput
from ui.store import DataStore, _INDICATOR_SS
from db import db


class AgentEditor(QWidget):
    saved     = pyqtSignal(dict)
    cancelled = pyqtSignal()

    def __init__(self, store: DataStore, parent=None):
        super().__init__(parent)
        self._store = store
        self._prompt_btns:  list[tuple] = []
        self._persona_btns: list[tuple] = []
        self._article_chks: list[tuple] = []
        self._prompt_group  = QButtonGroup()
        self._persona_group = QButtonGroup()
        self.setStyleSheet(f'background: {C["abyss"]};')
        self._build_shell()

    def _build_shell(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_header())
        outer.addWidget(_hline())

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(f"""
            QScrollArea {{ background: {C['abyss']}; border: none; }}
            QScrollBar:vertical {{ background: {C['deep']}; width: 6px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        outer.addWidget(self._scroll)

    def _build_header(self) -> QWidget:
        hdr = QFrame()
        hdr.setFixedHeight(56)
        hdr.setStyleSheet(f'background: {C["deep"]}; border: none;')
        row = QHBoxLayout(hdr)
        row.setContentsMargins(20, 0, 20, 0)
        row.setSpacing(0)

        back_btn = QPushButton('← BACK')
        back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        back_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C['sub']};
                font-family: Consolas; font-size: 11px; border: none; padding: 0 12px 0 0; }}
            QPushButton:hover {{ color: {C['text']}; }}
        """)
        back_btn.clicked.connect(self.cancelled)
        row.addWidget(back_btn)
        row.addWidget(_vline())
        self._hdr_title = _label('ASSEMBLE AGENT', C['cyan'], size=13, bold=True)
        self._hdr_title.setContentsMargins(16, 0, 0, 0)
        row.addWidget(self._hdr_title)
        row.addStretch()
        row.addWidget(_label('configure components', C['ghost'], size=10))
        return hdr

    def load(self, data: dict):
        self.reset()                                  # rebuilds content, resets title
        self._hdr_title.setText('EDIT AGENT')         # override after reset
        self._name_input.field.setText(data['name'])

        prompt_name = (data.get('prompt') or {}).get('name')
        for radio, p in self._prompt_btns:
            if p['name'] == prompt_name:
                radio.setChecked(True)
                break

        persona_name = (data.get('personality') or {}).get('name')
        for radio, p in self._persona_btns:
            if p['name'] == persona_name:
                radio.setChecked(True)
                break

        article_titles = {a['title'] for a in (data.get('articles') or [])}
        for chk, a in self._article_chks:
            if a['title'] in article_titles:
                chk.setChecked(True)

        self._update_preview()

    def reset(self):
        self._hdr_title.setText('ASSEMBLE AGENT')
        for btn in self._prompt_group.buttons():
            self._prompt_group.removeButton(btn)
        for btn in self._persona_group.buttons():
            self._persona_group.removeButton(btn)
        self._prompt_btns.clear()
        self._persona_btns.clear()
        self._article_chks.clear()

        content = QWidget()
        content.setStyleSheet(f'background: {C["abyss"]};')
        cl = QVBoxLayout(content)
        cl.setContentsMargins(32, 24, 32, 24)
        cl.setSpacing(0)

        cl.addWidget(_label('AGENT NAME', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(6)
        self._name_input = TermInput(placeholder='e.g. Support Bot, Research Assistant…')
        self._name_input.field.textChanged.connect(self._update_preview)
        cl.addWidget(self._name_input)
        self._name_err = _label('', C['rose'], size=10)
        cl.addWidget(self._name_err)
        cl.addSpacing(24)

        cl.addWidget(self._sec_hdr('PROMPT'))
        cl.addSpacing(4)
        cl.addWidget(_label('Select one prompt template for this agent.',
                            C['ghost'], size=10, family='Segoe UI'))
        cl.addSpacing(10)
        if self._store.prompts:
            for p in self._store.prompts:
                sub = p['text'][:80].replace('\n', ' ') + ('…' if len(p['text']) > 80 else '')
                card, radio = self._radio_card(self._prompt_group, p['name'], sub)
                self._prompt_btns.append((radio, p))
                radio.toggled.connect(lambda _: self._update_preview())
                cl.addWidget(card)
                cl.addSpacing(6)
        else:
            cl.addWidget(self._empty_hint('No prompts saved — add some in the Prompts tab'))
        cl.addSpacing(22)

        cl.addWidget(self._sec_hdr('PERSONALITY'))
        cl.addSpacing(4)
        cl.addWidget(_label('Select one behavior profile for this agent.',
                            C['ghost'], size=10, family='Segoe UI'))
        cl.addSpacing(10)
        if self._store.personalities:
            for p in self._store.personalities:
                scores = p.get('scores', {})
                sub = '  '.join(f'{k}:{v}' for k, v in scores.items())
                card, radio = self._radio_card(self._persona_group, p['name'], sub)
                self._persona_btns.append((radio, p))
                radio.toggled.connect(lambda _: self._update_preview())
                cl.addWidget(card)
                cl.addSpacing(6)
        else:
            cl.addWidget(self._empty_hint('No personalities defined — create one in the Personalities tab'))
        cl.addSpacing(22)

        cl.addWidget(self._sec_hdr('KNOWLEDGEBASE ARTICLES'))
        cl.addSpacing(4)
        cl.addWidget(_label('Select any reference articles this agent can draw from.',
                            C['ghost'], size=10, family='Segoe UI'))
        cl.addSpacing(10)
        if self._store.articles:
            for a in self._store.articles:
                src_tag = '⬆ FILE' if a.get('source') == 'file' else '✎ TEXT'
                preview = a['content'][:70].replace('\n', ' ')
                card, chk = self._check_card(a['title'], f'{src_tag}  ·  {preview}')
                chk.stateChanged.connect(self._update_preview)
                self._article_chks.append((chk, a))
                cl.addWidget(card)
                cl.addSpacing(6)
        else:
            cl.addWidget(self._empty_hint('No articles added — add some in the Knowledgebase tab'))
        cl.addSpacing(24)

        cl.addWidget(self._sec_hdr('ASSEMBLED CONFIGURATION'))
        cl.addSpacing(4)
        cl.addWidget(_label('Live preview of the combined system context.',
                            C['ghost'], size=10, family='Segoe UI'))
        cl.addSpacing(10)

        self._preview_area = QTextEdit()
        self._preview_area.setReadOnly(True)
        self._preview_area.setMinimumHeight(180)
        self._preview_area.setMaximumHeight(230)
        self._preview_area.setStyleSheet(f"""
            QTextEdit {{
                background: {C['deep']}; color: {C['sub']};
                font-family: Consolas; font-size: 11px;
                border: 1px solid {C['edge']}; padding: 14px;
                selection-background-color: {C['cyan_lo']}; selection-color: {C['text']};
            }}
            QScrollBar:vertical {{ background: {C['deep']}; width: 4px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 2px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        cl.addWidget(self._preview_area)
        cl.addSpacing(28)

        row = QHBoxLayout()
        cancel_btn = QPushButton('CANCEL')
        cancel_btn.setFixedHeight(46)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{ background: {C['surface']}; color: {C['sub']};
                font-family: Consolas; font-size: 11px; font-weight: bold;
                border: 1px solid {C['rim']}; padding: 0 24px; }}
            QPushButton:hover {{ background: {C['rim']}; color: {C['text']}; }}
        """)
        cancel_btn.clicked.connect(self.cancelled)
        row.addWidget(cancel_btn)
        row.addStretch()

        save_btn = QPushButton('SAVE AGENT  ›')
        save_btn.setFixedHeight(46)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setStyleSheet(f"""
            QPushButton {{ background: {C['cyan']}; color: {C['void']};
                font-family: Consolas; font-size: 12px; font-weight: bold;
                border: none; padding: 0 28px; letter-spacing: 1px; }}
            QPushButton:hover {{ background: #ffffff; }}
        """)
        save_btn.clicked.connect(self._save)
        row.addWidget(save_btn)
        cl.addLayout(row)
        cl.addSpacing(20)

        self._scroll.setWidget(content)
        self._update_preview()

    def _sec_hdr(self, text: str) -> QWidget:
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(_label(text, C['ghost'], size=10, bold=True, spacing='2px'))
        row.addWidget(_hline())
        return w

    def _radio_card(self, group: QButtonGroup, primary: str,
                    secondary: str = '') -> tuple[QFrame, QRadioButton]:
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{ background: {C['surface']}; border: 1px solid {C['edge']}; }}
            QFrame:hover {{ border-color: {C['rim']}; }}
        """)
        row = QHBoxLayout(frame)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(14)
        radio = QRadioButton()
        radio.setStyleSheet(_INDICATOR_SS)
        group.addButton(radio)
        row.addWidget(radio)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(_label(primary, C['text'], size=12, bold=True, family='Segoe UI'))
        if secondary:
            col.addWidget(_label(secondary, C['ghost'], size=10, family='Segoe UI'))
        row.addLayout(col, stretch=1)
        frame.mousePressEvent = lambda _e: radio.setChecked(True)
        return frame, radio

    def _check_card(self, primary: str, secondary: str = '') -> tuple[QFrame, QCheckBox]:
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{ background: {C['surface']}; border: 1px solid {C['edge']}; }}
            QFrame:hover {{ border-color: {C['rim']}; }}
        """)
        row = QHBoxLayout(frame)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(14)
        chk = QCheckBox()
        chk.setStyleSheet(_INDICATOR_SS)
        row.addWidget(chk)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(_label(primary, C['text'], size=12, bold=True, family='Segoe UI'))
        if secondary:
            col.addWidget(_label(secondary, C['ghost'], size=10, family='Segoe UI'))
        row.addLayout(col, stretch=1)
        frame.mousePressEvent = lambda _e: chk.toggle()
        return frame, chk

    def _empty_hint(self, msg: str) -> QLabel:
        lbl = QLabel(msg)
        lbl.setStyleSheet(f"""
            color: {C['ghost']}; font-family: Segoe UI; font-size: 11px;
            background: {C['deep']}; border: 1px dashed {C['edge']}; padding: 14px 16px;
        """)
        return lbl

    def _update_preview(self):
        if not hasattr(self, '_preview_area'):
            return
        name = self._name_input.text().strip() if hasattr(self, '_name_input') else ''
        prompt_data  = next((d for r, d in self._prompt_btns  if r.isChecked()), None)
        persona_data = next((d for r, d in self._persona_btns if r.isChecked()), None)
        sel_articles = [d for c, d in self._article_chks if c.isChecked()]

        lines = [f'╔══ AGENT: {name.upper() if name else "[untitled]"} ══', '']
        lines.append('── PERSONALITY ──────────────────────')
        if persona_data:
            lines.append(persona_data.get('prompt', f'Profile: {persona_data["name"]}'))
        else:
            lines.append('  (none selected)')
        lines.append('')
        lines.append('── PROMPT ───────────────────────────')
        if prompt_data:
            lines.append(prompt_data.get('text', ''))
        else:
            lines.append('  (none selected)')
        lines.append('')
        lines.append('── KNOWLEDGEBASE ────────────────────')
        if sel_articles:
            for a in sel_articles:
                lines.append(f'  • {a["title"]}')
        else:
            lines.append('  (none selected)')

        self._preview_area.setPlainText('\n'.join(lines))

    def _save(self):
        name = self._name_input.text().strip()
        if not name:
            self._name_err.setText('⚠  an agent name is required')
            self._name_input.field.setFocus()
            return
        self._name_err.setText('')
        self.saved.emit({
            'name':        name,
            'prompt':      next((d for r, d in self._prompt_btns  if r.isChecked()), None),
            'personality': next((d for r, d in self._persona_btns if r.isChecked()), None),
            'articles':    [d for c, d in self._article_chks if c.isChecked()],
            'config':      self._preview_area.toPlainText(),
        })


class AgentCard(QFrame):
    edit_clicked     = pyqtSignal(dict)
    delete_clicked   = pyqtSignal(dict)
    activate_clicked = pyqtSignal(dict)

    def __init__(self, data: dict, is_active: bool = False, parent=None):
        super().__init__(parent)
        self._data      = data
        self._is_active = is_active
        border = C['cyan'] if is_active else C['edge']
        hover  = C['cyan'] if is_active else C['rim']
        self.setStyleSheet(f"""
            QFrame {{ background: {C['surface']}; border: 1px solid {border}; }}
            QFrame:hover {{ border-color: {hover}; }}
        """)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(8)

        # ── top row ───────────────────────────────────────────────────────────
        top = QHBoxLayout()
        av = QLabel(self._data['name'][0].upper())
        av.setFixedSize(38, 38)
        av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setStyleSheet(
            f'background: {C["cyan_lo"]}; color: {C["cyan"]}; '
            f'font-family: Consolas; font-size: 18px; font-weight: bold; '
            f'border: 1px solid {C["cyan"]};'
        )
        top.addWidget(av)
        top.addSpacing(12)

        name_col = QVBoxLayout()
        name_col.setSpacing(2)
        name_col.addWidget(_label(self._data['name'], C['text'], size=13, bold=True, family='Segoe UI'))
        parts = []
        if self._data.get('prompt'):
            parts.append(f'◇ {self._data["prompt"]["name"]}')
        if self._data.get('personality'):
            parts.append(f'◯ {self._data["personality"]["name"]}')
        arts = self._data.get('articles', [])
        if arts:
            parts.append(f'▦ {len(arts)} article{"s" if len(arts) != 1 else ""}')
        name_col.addWidget(_label(
            '  ·  '.join(parts) if parts else 'no components selected',
            C['ghost'], size=10,
        ))
        top.addLayout(name_col, stretch=1)

        edit_btn = QPushButton('✎')
        edit_btn.setFixedSize(28, 28)
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C['ghost']};
                font-family: Consolas; font-size: 14px; border: none; }}
            QPushButton:hover {{ color: {C['cyan']}; }}
        """)
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self._data))
        top.addWidget(edit_btn)

        del_btn = QPushButton('✕')
        del_btn.setFixedSize(28, 28)
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C['ghost']};
                font-family: Consolas; font-size: 12px; border: none; }}
            QPushButton:hover {{ color: {C['rose']}; }}
        """)
        del_btn.clicked.connect(lambda: self.delete_clicked.emit(self._data))
        top.addWidget(del_btn)
        outer.addLayout(top)

        # ── bottom row — active indicator or activate button ──────────────────
        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 4, 0, 0)
        if self._is_active:
            dot = _label('●', C['jade'], size=9)
            bottom.addWidget(dot)
            bottom.addSpacing(5)
            bottom.addWidget(_label('ACTIVE', C['jade'], size=9, bold=True, spacing='2px'))
        else:
            act_btn = QPushButton('SET ACTIVE')
            act_btn.setFixedHeight(26)
            act_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            act_btn.setStyleSheet(f"""
                QPushButton {{ background: transparent; color: {C['ghost']};
                    font-family: Consolas; font-size: 9px; font-weight: bold;
                    border: 1px solid {C['rim']}; padding: 0 10px; letter-spacing: 1px; }}
                QPushButton:hover {{ color: {C['cyan']}; border-color: {C['cyan']}; }}
            """)
            act_btn.clicked.connect(lambda: self.activate_clicked.emit(self._data))
            bottom.addWidget(act_btn)
        bottom.addStretch()
        outer.addLayout(bottom)


class AgentsPanel(QWidget):
    def __init__(self, store: DataStore = None, parent=None):
        super().__init__(parent)
        self._store = store or DataStore()
        self._agents: list[dict] = list(self._store.agents)
        self._editing_key: str | None = None
        self._active_name: str | None = next(
            (a['name'] for a in self._agents if a.get('active')), None
        )
        self.setStyleSheet(f'background: {C["abyss"]};')

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(_hline())

        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f'background: {C["abyss"]};')

        self._empty = EmptyState(
            '◈', 'No agents configured',
            'Assemble an agent by combining a prompt,\n'
            'a personality, and knowledgebase articles.',
            '+ Create Agent',
        )
        for child in self._empty.findChildren(QPushButton):
            child.clicked.connect(lambda _checked=False: self._show_editor())

        self._list_widget: QWidget | None = None
        self._editor = AgentEditor(self._store)
        self._editor.saved.connect(self._on_save)
        self._editor.cancelled.connect(self._show_main)

        self._stack.addWidget(self._empty)
        self._stack.addWidget(self._editor)
        root.addWidget(self._stack, stretch=1)

        if self._agents:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)

    def _build_header(self) -> QWidget:
        hdr = QFrame()
        hdr.setFixedHeight(66)
        hdr.setStyleSheet(f'background: {C["abyss"]}; border: none;')
        row = QHBoxLayout(hdr)
        row.setContentsMargins(28, 0, 28, 0)
        row.addWidget(_label('AGENTS', C['cyan'], size=15, bold=True))
        row.addWidget(_label('  /  assembled configurations', C['ghost'], size=11))
        row.addStretch()
        btn = QPushButton('+ NEW AGENT')
        btn.setFixedHeight(38)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{ background: {C['cyan']}; color: {C['void']};
                font-family: Consolas; font-size: 10px; font-weight: bold;
                border: none; padding: 0 16px; letter-spacing: 1px; }}
            QPushButton:hover {{ background: #ffffff; }}
        """)
        btn.clicked.connect(lambda _checked=False: self._show_editor())
        row.addWidget(btn)
        return hdr

    def _show_editor(self, data: dict | None = None):
        if isinstance(data, dict):
            self._editing_key = data['name']
            self._editor.load(data)
        else:
            self._editing_key = None
            self._editor.reset()
        self._stack.setCurrentWidget(self._editor)

    def _show_main(self):
        if self._list_widget and self._agents:
            self._stack.setCurrentWidget(self._list_widget)
        else:
            self._stack.setCurrentWidget(self._empty)

    def _on_save(self, data: dict):
        if self._editing_key is not None:
            # preserve active state through edit
            old = next((a for a in self._agents if a['name'] == self._editing_key), {})
            data['active'] = old.get('active', False)
            self._agents = [data if a['name'] == self._editing_key else a
                            for a in self._agents]
            if db.connected and self._store.user_id:
                if self._editing_key != data['name']:
                    db.agents.delete(self._store.user_id, self._editing_key)
                    if self._active_name == self._editing_key:
                        self._active_name = data['name']
                db.agents.save(self._store.user_id, data)
            self._editing_key = None
        else:
            data['active'] = False
            self._agents.append(data)
            if db.connected and self._store.user_id:
                db.agents.save(self._store.user_id, data)
        self._store.agents = list(self._agents)
        self._rebuild_list()
        self._stack.setCurrentWidget(self._list_widget)

    def _set_active(self, data: dict):
        name = data['name']
        for a in self._agents:
            a['active'] = (a['name'] == name)
        self._active_name = name
        self._store.agents = list(self._agents)
        if db.connected and self._store.user_id:
            db.agents.set_active(self._store.user_id, name)
        self._rebuild_list()
        self._stack.setCurrentWidget(self._list_widget)

    def _rebuild_list(self):
        if self._list_widget is not None:
            self._stack.removeWidget(self._list_widget)
            self._list_widget.deleteLater()

        container = QWidget()
        container.setStyleSheet(f'background: {C["abyss"]};')
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{ background: {C['abyss']}; border: none; }}
            QScrollBar:vertical {{ background: {C['deep']}; width: 6px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        inner = QWidget()
        inner.setStyleSheet(f'background: {C["abyss"]};')
        vbox = QVBoxLayout(inner)
        vbox.setContentsMargins(28, 20, 28, 20)
        vbox.setSpacing(10)
        for a in self._agents:
            card = AgentCard(a, is_active=(a['name'] == self._active_name))
            card.edit_clicked.connect(self._show_editor)
            card.delete_clicked.connect(self._on_delete)
            card.activate_clicked.connect(self._set_active)
            vbox.addWidget(card)
        vbox.addStretch()
        scroll.setWidget(inner)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)

        self._stack.insertWidget(self._stack.indexOf(self._editor), container)
        self._list_widget = container

    def _on_delete(self, data: dict):
        if data['name'] == self._active_name:
            self._active_name = None
        self._agents = [a for a in self._agents if a is not data]
        self._store.agents = list(self._agents)
        if db.connected and self._store.user_id:
            db.agents.delete(self._store.user_id, data['name'])
        if self._agents:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)
        else:
            if self._list_widget:
                self._stack.removeWidget(self._list_widget)
                self._list_widget.deleteLater()
                self._list_widget = None
            self._stack.setCurrentWidget(self._empty)
