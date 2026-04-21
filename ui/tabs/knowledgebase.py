"""
Knowledgebase tab — paste text or upload file as reference articles.
  KBEditor    — title + PASTE TEXT / UPLOAD FILE toggle
  KBCard      — saved article list item
  ToolsPanel  — full panel (class name kept for TABS list compatibility)
"""

import os

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QScrollArea, QFileDialog,
    QStackedWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal

from ui.theme import C, _label, _hline, _vline
from ui.widgets import EmptyState, TermInput
from ui.store import DataStore
from db import db


class KBEditor(QWidget):
    saved     = pyqtSignal(dict)
    cancelled = pyqtSignal()

    _FILE_FILTER = 'Text & Documents (*.txt *.md *.pdf *.docx *.csv *.json *.yaml *.yml);;All Files (*)'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f'background: {C["abyss"]};')
        self._attached_file: str | None = None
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

        cl.addWidget(_label('ARTICLE TITLE', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(6)
        self._title_input = TermInput(placeholder='e.g. Refund Policy, Product Setup Guide…')
        self._title_input.field.textChanged.connect(lambda: self._title_err.setText(''))
        cl.addWidget(self._title_input)
        self._title_err = _label('', C['rose'], size=10)
        cl.addWidget(self._title_err)
        cl.addSpacing(24)

        cl.addWidget(self._build_section_hdr('CONTENT'))
        cl.addSpacing(10)

        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(0)
        self._text_tab_btn = self._tab_toggle('PASTE TEXT',  active=True)
        self._file_tab_btn = self._tab_toggle('UPLOAD FILE', active=False)
        self._text_tab_btn.clicked.connect(lambda: self._switch_mode('text'))
        self._file_tab_btn.clicked.connect(lambda: self._switch_mode('file'))
        toggle_row.addWidget(self._text_tab_btn)
        toggle_row.addWidget(self._file_tab_btn)
        toggle_row.addStretch()
        cl.addLayout(toggle_row)
        cl.addSpacing(12)

        self._text_area = QTextEdit()
        self._text_area.setPlaceholderText(
            'Paste your article or knowledge content here…\n\n'
            'This text will be stored and made available to agents as reference material.'
        )
        self._text_area.setMinimumHeight(280)
        self._text_area.setStyleSheet(f"""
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
        self._text_area.textChanged.connect(lambda: self._content_err.setText(''))
        cl.addWidget(self._text_area)

        self._file_zone = self._build_file_zone()
        self._file_zone.setVisible(False)
        cl.addWidget(self._file_zone)

        self._content_err = _label('', C['rose'], size=10)
        cl.addWidget(self._content_err)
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

        save_btn = QPushButton('SAVE ARTICLE  ›')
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
        self._mode = 'text'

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
        self._hdr_title = _label('NEW ARTICLE', C['cyan'], size=13, bold=True)
        self._hdr_title.setContentsMargins(16, 0, 0, 0)
        row.addWidget(self._hdr_title)
        row.addStretch()
        row.addWidget(_label('KNOWLEDGEBASE', C['ghost'], size=10))
        return hdr

    def _build_section_hdr(self, text: str) -> QWidget:
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(_label(text, C['ghost'], size=10, bold=True, spacing='2px'))
        row.addWidget(_hline())
        return w

    def _tab_toggle(self, text: str, active: bool) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedHeight(36)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_toggle_style(btn, active)
        return btn

    def _apply_toggle_style(self, btn: QPushButton, active: bool):
        if active:
            btn.setStyleSheet(f"""
                QPushButton {{ background: {C['surface']}; color: {C['cyan']};
                    font-family: Consolas; font-size: 10px; font-weight: bold;
                    border: 1px solid {C['cyan']}; border-bottom: none; padding: 0 20px; letter-spacing: 1px; }}
            """)
        else:
            btn.setStyleSheet(f"""
                QPushButton {{ background: {C['deep']}; color: {C['sub']};
                    font-family: Consolas; font-size: 10px; font-weight: bold;
                    border: 1px solid {C['edge']}; border-bottom: none; padding: 0 20px; letter-spacing: 1px; }}
                QPushButton:hover {{ color: {C['text']}; background: {C['surface']}; }}
            """)

    def _switch_mode(self, mode: str):
        self._mode = mode
        self._apply_toggle_style(self._text_tab_btn, mode == 'text')
        self._apply_toggle_style(self._file_tab_btn, mode == 'file')
        self._text_area.setVisible(mode == 'text')
        self._file_zone.setVisible(mode == 'file')
        self._content_err.setText('')

    def _build_file_zone(self) -> QWidget:
        zone = QFrame()
        zone.setFixedHeight(180)
        zone.setStyleSheet(f'QFrame {{ background: {C["surface"]}; border: 2px dashed {C["rim"]}; }}')

        vbox = QVBoxLayout(zone)
        vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.setSpacing(10)

        self._file_icon = QLabel('⬆')
        self._file_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._file_icon.setStyleSheet(
            f'color: {C["ghost"]}; font-family: Consolas; font-size: 28px; background: transparent;'
        )
        vbox.addWidget(self._file_icon)

        self._file_name_lbl = QLabel('Drop a file or click to browse')
        self._file_name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._file_name_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Segoe UI; font-size: 13px; background: transparent;'
        )
        vbox.addWidget(self._file_name_lbl)

        types_lbl = QLabel('.txt  .md  .pdf  .docx  .csv  .json  .yaml')
        types_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        types_lbl.setStyleSheet(
            f'color: {C["ghost"]}; font-family: Consolas; font-size: 10px; '
            f'letter-spacing: 2px; background: transparent;'
        )
        vbox.addWidget(types_lbl)

        browse_btn = QPushButton('BROWSE FILES')
        browse_btn.setFixedHeight(36)
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.setStyleSheet(f"""
            QPushButton {{ background: {C['deep']}; color: {C['cyan']};
                font-family: Consolas; font-size: 10px; font-weight: bold;
                border: 1px solid {C['rim']}; padding: 0 20px; letter-spacing: 1px; }}
            QPushButton:hover {{ background: {C['rim']}; color: {C['text']}; }}
        """)
        browse_btn.clicked.connect(self._browse_file)
        vbox.addWidget(browse_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        return zone

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select File', '', self._FILE_FILTER)
        if path:
            self._attached_file = path
            fname    = os.path.basename(path)
            size     = os.path.getsize(path)
            size_str = f'{size / 1024:.1f} KB' if size < 1_048_576 else f'{size / 1_048_576:.1f} MB'
            self._file_name_lbl.setText(f'{fname}  ({size_str})')
            self._file_name_lbl.setStyleSheet(
                f'color: {C["cyan"]}; font-family: Segoe UI; font-size: 13px; '
                f'font-weight: bold; background: transparent;'
            )
            self._file_icon.setText('✓')
            self._file_icon.setStyleSheet(
                f'color: {C["jade"]}; font-family: Consolas; font-size: 28px; background: transparent;'
            )
            self._file_zone.setStyleSheet(
                f'QFrame {{ background: {C["surface"]}; border: 2px dashed {C["jade"]}; }}'
            )
            self._content_err.setText('')

    def _save(self):
        title = self._title_input.text().strip()
        if not title:
            self._title_err.setText('⚠  a title is required')
            self._title_input.field.setFocus()
            return
        if self._mode == 'text':
            text = self._text_area.toPlainText().strip()
            if not text:
                self._content_err.setText('⚠  content is required')
                self._text_area.setFocus()
                return
            self.saved.emit({'title': title, 'source': 'text', 'content': text})
        else:
            if not self._attached_file:
                self._content_err.setText('⚠  please select a file')
                return
            self.saved.emit({
                'title':   title,
                'source':  'file',
                'path':    self._attached_file,
                'content': os.path.basename(self._attached_file),
            })

    def load(self, data: dict):
        self._hdr_title.setText('EDIT ARTICLE')
        self._title_input.field.setText(data['title'])
        self._title_err.setText('')
        self._content_err.setText('')
        if data.get('source') == 'file':
            self._switch_mode('file')
            self._attached_file = data.get('path', '')
            fname = data.get('content', '')
            self._file_name_lbl.setText(fname)
            self._file_name_lbl.setStyleSheet(
                f'color: {C["cyan"]}; font-family: Segoe UI; font-size: 13px; '
                f'font-weight: bold; background: transparent;'
            )
            self._file_icon.setText('✓')
            self._file_icon.setStyleSheet(
                f'color: {C["jade"]}; font-family: Consolas; font-size: 28px; background: transparent;'
            )
            self._file_zone.setStyleSheet(
                f'QFrame {{ background: {C["surface"]}; border: 2px dashed {C["jade"]}; }}'
            )
        else:
            self._switch_mode('text')
            self._text_area.setPlainText(data.get('content', ''))

    def reset(self):
        self._hdr_title.setText('NEW ARTICLE')
        self._title_input.field.clear()
        self._title_err.setText('')
        self._text_area.clear()
        self._content_err.setText('')
        self._attached_file = None
        self._file_name_lbl.setText('Drop a file or click to browse')
        self._file_name_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Segoe UI; font-size: 13px; background: transparent;'
        )
        self._file_icon.setText('⬆')
        self._file_icon.setStyleSheet(
            f'color: {C["ghost"]}; font-family: Consolas; font-size: 28px; background: transparent;'
        )
        self._file_zone.setStyleSheet(
            f'QFrame {{ background: {C["surface"]}; border: 2px dashed {C["rim"]}; }}'
        )
        self._switch_mode('text')


class KBCard(QFrame):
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
        is_file     = self._data.get('source') == 'file'
        badge_text  = '⬆ FILE' if is_file else '✎ TEXT'
        badge_color = C['amber'] if is_file else C['cyan']
        badge = QLabel(badge_text)
        badge.setStyleSheet(
            f'color: {badge_color}; font-family: Consolas; font-size: 10px; '
            f'font-weight: bold; background: transparent; letter-spacing: 1px;'
        )
        top.addWidget(badge)
        top.addSpacing(12)
        top.addWidget(_label(self._data['title'], C['text'], size=13, bold=True, family='Segoe UI'), stretch=1)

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

        content = self._data.get('content', '')
        if is_file:
            preview = f'📄  {content}'
        else:
            preview = content[:120].replace('\n', ' ') + ('…' if len(content) > 120 else '')
        outer.addWidget(_label(preview, C['ghost'], size=10, family='Segoe UI'))


class ToolsPanel(QWidget):
    def __init__(self, parent=None, store: DataStore | None = None):
        super().__init__(parent)
        self._store = store
        self._articles: list[dict] = list(store.articles) if store else []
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
            '▦', 'No articles added',
            'Add reference material as pasted text or uploaded files.\n'
            'Agents can draw on this knowledge when responding.',
            '+ Add Article',
        )
        for child in self._empty.findChildren(QPushButton):
            child.clicked.connect(lambda _checked=False: self._show_editor())

        self._list_widget: QWidget | None = None
        self._editor = KBEditor()
        self._editor.saved.connect(self._on_save)
        self._editor.cancelled.connect(self._show_main)

        self._stack.addWidget(self._empty)
        self._stack.addWidget(self._editor)
        root.addWidget(self._stack, stretch=1)

        if self._articles:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)

    def _build_header(self) -> QWidget:
        hdr = QFrame()
        hdr.setFixedHeight(66)
        hdr.setStyleSheet(f'background: {C["abyss"]}; border: none;')
        row = QHBoxLayout(hdr)
        row.setContentsMargins(28, 0, 28, 0)
        row.addWidget(_label('KNOWLEDGEBASE', C['cyan'], size=15, bold=True))
        row.addWidget(_label('  /  reference articles', C['ghost'], size=11))
        row.addStretch()
        btn = QPushButton('+ ADD ARTICLE')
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
            self._editing_key = data['title']
            self._editor.load(data)
        else:
            self._editing_key = None
            self._editor.reset()
        self._stack.setCurrentWidget(self._editor)

    def _show_main(self):
        if self._list_widget and self._articles:
            self._stack.setCurrentWidget(self._list_widget)
        else:
            self._stack.setCurrentWidget(self._empty)

    def _on_save(self, data: dict):
        if self._editing_key is not None:
            self._articles = [data if a['title'] == self._editing_key else a
                              for a in self._articles]
            if self._store is not None and db.connected and self._store.user_id:
                if self._editing_key != data['title']:
                    db.articles.delete(self._store.user_id, self._editing_key)
                db.articles.save(self._store.user_id, data)
            self._editing_key = None
        else:
            self._articles.append(data)
            if self._store is not None and db.connected and self._store.user_id:
                db.articles.save(self._store.user_id, data)
        if self._store is not None:
            self._store.articles = self._articles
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
        for a in self._articles:
            card = KBCard(a)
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
        self._articles = [a for a in self._articles if a is not data]
        if self._store is not None:
            self._store.articles = self._articles
            if db.connected and self._store.user_id:
                db.articles.delete(self._store.user_id, data['title'])
        if self._articles:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_widget)
        else:
            if self._list_widget:
                self._stack.removeWidget(self._list_widget)
                self._list_widget.deleteLater()
                self._list_widget = None
            self._stack.setCurrentWidget(self._empty)
