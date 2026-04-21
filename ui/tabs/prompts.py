"""
Prompts tab — reusable prompt template library.
  PromptEditor  — name + text entry form
  PromptCard    — saved prompt list item
  PromptsPanel  — full panel with empty/list/editor stacking
"""

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal

from ui.theme import C, _label, _hline, _vline
from ui.widgets import EmptyState, TermInput
from ui.store import DataStore
from db import db


class PromptEditor(QWidget):
    saved     = pyqtSignal(dict)
    cancelled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f'background: {C["abyss"]};')
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_header())
        outer.addWidget(_hline())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{ background: {C['abyss']}; border: none; }}
            QScrollBar:vertical {{ background: {C['deep']}; width: 6px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

        content = QWidget()
        content.setStyleSheet(f'background: {C["abyss"]};')
        cl = QVBoxLayout(content)
        cl.setContentsMargins(32, 24, 32, 24)
        cl.setSpacing(0)

        cl.addWidget(_label('PROMPT NAME', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(6)
        self._name_input = TermInput(placeholder='e.g. Summarize Article, Code Review, Draft Email…')
        self._name_input.field.textChanged.connect(lambda: self._name_err.setText(''))
        cl.addWidget(self._name_input)
        self._name_err = _label('', C['rose'], size=10)
        cl.addWidget(self._name_err)
        cl.addSpacing(24)

        cl.addWidget(_label('PROMPT TEXT', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(4)
        cl.addWidget(_label(
            'Write your prompt template below. Use {placeholders} for dynamic values.',
            C['ghost'], size=10, family='Segoe UI',
        ))
        cl.addSpacing(10)

        self._prompt_input = QTextEdit()
        self._prompt_input.setPlaceholderText(
            'Enter your prompt here…\n\n'
            'Example:\n'
            'You are a helpful assistant. Summarize the following text in {num_sentences} sentences:\n\n'
            '{text}'
        )
        self._prompt_input.setMinimumHeight(260)
        self._prompt_input.setStyleSheet(f"""
            QTextEdit {{
                background: {C['surface']}; color: {C['text']};
                font-family: Consolas; font-size: 13px;
                border: 1px solid {C['edge']}; padding: 14px;
                selection-background-color: {C['cyan_lo']}; selection-color: {C['text']};
            }}
            QTextEdit:focus {{ border: 1px solid {C['cyan']}; }}
            QScrollBar:vertical {{ background: {C['surface']}; width: 6px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 3px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        self._prompt_input.textChanged.connect(lambda: self._prompt_err.setText(''))
        cl.addWidget(self._prompt_input)
        self._prompt_err = _label('', C['rose'], size=10)
        cl.addWidget(self._prompt_err)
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

        save_btn = QPushButton('SAVE PROMPT  ›')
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

        scroll.setWidget(content)
        outer.addWidget(scroll)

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
        self._hdr_title = _label('NEW PROMPT', C['cyan'], size=13, bold=True)
        self._hdr_title.setContentsMargins(16, 0, 0, 0)
        row.addWidget(self._hdr_title)
        row.addStretch()
        row.addWidget(_label('TEMPLATE LIBRARY', C['ghost'], size=10))
        return hdr

    def _save(self):
        name = self._name_input.text().strip()
        text = self._prompt_input.toPlainText().strip()
        if not name:
            self._name_err.setText('⚠  a name is required')
            self._name_input.field.setFocus()
            return
        if not text:
            self._prompt_err.setText('⚠  prompt text is required')
            self._prompt_input.setFocus()
            return
        self.saved.emit({'name': name, 'text': text})

    def load(self, data: dict):
        self._hdr_title.setText('EDIT PROMPT')
        self._name_input.field.setText(data['name'])
        self._name_err.setText('')
        self._prompt_input.setPlainText(data['text'])
        self._prompt_err.setText('')

    def reset(self):
        self._hdr_title.setText('NEW PROMPT')
        self._name_input.field.clear()
        self._name_err.setText('')
        self._prompt_input.clear()
        self._prompt_err.setText('')


class PromptCard(QFrame):
    edit_clicked   = pyqtSignal(dict)
    delete_clicked = pyqtSignal(dict)

    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self._data = data
        self.setStyleSheet(f"""
            QFrame {{ background: {C['surface']}; border: 1px solid {C['edge']}; }}
            QFrame:hover {{ border-color: {C['rim']}; }}
        """)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(8)

        top = QHBoxLayout()
        icon = QLabel('◇')
        icon.setStyleSheet(f'color: {C["cyan"]}; font-family: Consolas; font-size: 15px; background: transparent;')
        top.addWidget(icon)
        top.addSpacing(10)
        top.addWidget(_label(self._data['name'], C['text'], size=13, bold=True, family='Segoe UI'), stretch=1)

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

        preview = self._data['text'][:120].replace('\n', ' ')
        if len(self._data['text']) > 120:
            preview += '…'
        outer.addWidget(_label(preview, C['ghost'], size=10, family='Segoe UI'))


class PromptsPanel(QWidget):
    def __init__(self, parent=None, store: DataStore | None = None):
        super().__init__(parent)
        self._store = store
        self._prompts: list[dict] = list(store.prompts) if store else []
        self._editing_key: str | None = None
        self.setStyleSheet(f'background: {C["abyss"]};')

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(_hline())

        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f'background: {C["abyss"]};')

        self._empty = EmptyState(
            '◇', 'No prompts saved',
            'Build a library of reusable prompt templates\n'
            'for your agents and automated workflows.',
            '+ Create Prompt',
        )
        for child in self._empty.findChildren(QPushButton):
            child.clicked.connect(lambda _checked=False: self._show_editor())

        self._list_widget: QWidget | None = None
        self._editor = PromptEditor()
        self._editor.saved.connect(self._on_save)
        self._editor.cancelled.connect(self._show_main)

        self._stack.addWidget(self._empty)
        self._stack.addWidget(self._editor)
        root.addWidget(self._stack, stretch=1)

        if self._prompts:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)

    def _build_header(self) -> QWidget:
        hdr = QFrame()
        hdr.setFixedHeight(66)
        hdr.setStyleSheet(f'background: {C["abyss"]}; border: none;')
        row = QHBoxLayout(hdr)
        row.setContentsMargins(28, 0, 28, 0)
        row.addWidget(_label('PROMPTS', C['cyan'], size=15, bold=True))
        row.addWidget(_label('  /  template library', C['ghost'], size=11))
        row.addStretch()
        btn = QPushButton('+ NEW PROMPT')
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
        if self._list_widget and self._prompts:
            self._stack.setCurrentWidget(self._list_widget)
        else:
            self._stack.setCurrentWidget(self._empty)

    def _on_save(self, data: dict):
        if self._editing_key is not None:
            # replace existing entry (handle name change)
            self._prompts = [data if p['name'] == self._editing_key else p
                             for p in self._prompts]
            if self._store is not None and db.connected and self._store.user_id:
                if self._editing_key != data['name']:
                    db.prompts.delete(self._store.user_id, self._editing_key)
                db.prompts.save(self._store.user_id, data)
            self._editing_key = None
        else:
            self._prompts.append(data)
            if self._store is not None and db.connected and self._store.user_id:
                db.prompts.save(self._store.user_id, data)
        if self._store is not None:
            self._store.prompts = self._prompts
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
        for p in self._prompts:
            card = PromptCard(p)
            card.edit_clicked.connect(self._show_editor)
            card.delete_clicked.connect(self._on_delete)
            vbox.addWidget(card)
        vbox.addStretch()
        scroll.setWidget(inner)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)

        self._stack.insertWidget(self._stack.indexOf(self._editor), container)
        self._list_widget = container

    def _on_delete(self, data: dict):
        self._prompts = [p for p in self._prompts if p is not data]
        if self._store is not None:
            self._store.prompts = self._prompts
            if db.connected and self._store.user_id:
                db.prompts.delete(self._store.user_id, data['name'])
        if self._prompts:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)
        else:
            if self._list_widget:
                self._stack.removeWidget(self._list_widget)
                self._list_widget.deleteLater()
                self._list_widget = None
            self._stack.setCurrentWidget(self._empty)
