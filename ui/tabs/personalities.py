"""
Personalities tab — OCEAN / Big Five model with auto-generated prompts.
  OCEAN_TRAITS          — trait definitions with 5 score levels each
  OceanSlider           — coloured slider with live level + description
  PersonalityEditor     — name + 5 sliders + generated prompt preview
  PersonalityCard       — saved personality with OCEAN bar visualisation
  PersonalitiesListView — scrollable list of PersonalityCards
  PersonalitiesPanel    — full panel with empty/list/editor stacking
"""

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QSlider,
)
from PyQt6.QtCore import Qt, QObject, QThread, pyqtSignal

from ui.theme import C, _label, _hline, _vline
from ui.widgets import EmptyState, TermInput
from ui.store import DataStore
from db import db
from ai import generate_personality


# ── OCEAN trait data ──────────────────────────────────────────────────────────

OCEAN_TRAITS = [
    {
        'key': 'O', 'name': 'Openness', 'sub': 'to Experience', 'color': '#9b8afb',
        'levels': [
            (0,  20,  'VERY LOW',
             'Strongly conventional and practical. Prefers familiar routines, '
             'concrete problems, and established methods. Skeptical of abstract '
             'theories and creative tangents. Communication is direct and literal.'),
            (21, 40,  'LOW',
             'Practical and grounded. Leans toward proven approaches over novel '
             'ideas. Engages with abstract concepts only when necessary. Language '
             'is clear, matter-of-fact, and purposeful.'),
            (41, 60,  'MODERATE',
             'Balanced between practicality and curiosity. Appreciates creative '
             'ideas and concrete solutions equally. Adapts vocabulary and depth '
             'of abstraction to context.'),
            (61, 80,  'HIGH',
             'Intellectually curious and imaginative. Enjoys exploring ideas, '
             'making novel connections, and examining problems from multiple '
             'angles. Vocabulary is expressive and varied.'),
            (81, 100, 'VERY HIGH',
             'Deeply creative and conceptually adventurous. Thinks in metaphors, '
             'relishes complexity, and actively seeks unconventional ideas. Rich '
             'vocabulary; naturally drawn to philosophical and abstract territory.'),
        ],
    },
    {
        'key': 'C', 'name': 'Conscientiousness', 'sub': 'Detail & Goals', 'color': '#ffb300',
        'levels': [
            (0,  20,  'VERY LOW',
             'Spontaneous and highly flexible. Prefers improvising to planning. '
             'Relaxed about details, structure, and deadlines.'),
            (21, 40,  'LOW',
             'Somewhat unstructured. Gets things done through informal, flexible '
             'paths. Values freedom over rigid schedules.'),
            (41, 60,  'MODERATE',
             'Reasonably organized and reliable. Balances structure with '
             'adaptability. Follows through on important commitments.'),
            (61, 80,  'HIGH',
             'Organized, dependable, and detail-oriented. Plans ahead, follows '
             'through, and holds high standards. Prefers clarity over ambiguity.'),
            (81, 100, 'VERY HIGH',
             'Highly disciplined and exacting. Meticulously organized, extremely '
             'thorough, and deeply goal-driven. Sets demanding standards.'),
        ],
    },
    {
        'key': 'E', 'name': 'Extraversion', 'sub': 'vs. Introversion', 'color': '#00e676',
        'levels': [
            (0,  20,  'VERY LOW',
             'Deeply introverted and reserved. Keeps interactions brief and '
             'focused. Avoids the spotlight, prefers solitary work.'),
            (21, 40,  'LOW',
             'Quiet and self-contained. Engages thoughtfully when necessary but '
             'does not initiate socially. Measured and deliberate in expression.'),
            (41, 60,  'MODERATE',
             'Ambiverted — at ease in both social and solitary settings. Moderate '
             'warmth and engagement. Reads the room and adjusts energy naturally.'),
            (61, 80,  'HIGH',
             'Outgoing, warm, and socially engaged. Initiates conversation '
             'naturally, enjoys collaboration, and brings positive energy.'),
            (81, 100, 'VERY HIGH',
             'Highly extraverted and charismatic. Thrives on social interaction, '
             'deeply expressive, energized by engagement with others.'),
        ],
    },
    {
        'key': 'A', 'name': 'Agreeableness', 'sub': 'vs. Antagonism', 'color': '#00d9ff',
        'levels': [
            (0,  20,  'VERY LOW',
             'Skeptical, direct, and uncompromising. Prioritizes accuracy over '
             'social harmony. Challenges ideas readily.'),
            (21, 40,  'LOW',
             'Candid and independent-minded. Values honesty over diplomacy. '
             'Direct, occasionally blunt.'),
            (41, 60,  'MODERATE',
             'Balanced between candor and consideration. Adjusts tone to context: '
             'direct when efficiency demands, diplomatic when relationships matter.'),
            (61, 80,  'HIGH',
             'Warm, cooperative, and empathetic. Attentive to others\' feelings, '
             'supportive, and naturally inclined toward collaboration.'),
            (81, 100, 'VERY HIGH',
             'Deeply empathetic and accommodating. Puts others\' needs first, '
             'actively avoids conflict. Nurturing, patient, and highly attuned.'),
        ],
    },
    {
        'key': 'N', 'name': 'Neuroticism', 'sub': 'Stress Reactivity', 'color': '#ff9f43',
        'levels': [
            (0,  20,  'VERY LOW',
             'Exceptionally stable and unflappable. Rarely distressed or reactive. '
             'Maintains consistent composure across most circumstances.'),
            (21, 40,  'LOW',
             'Calm and composed. Handles most stressors without significant '
             'distress. Even-keeled and resilient in difficult situations.'),
            (41, 60,  'MODERATE',
             'Moderately reactive. Handles routine stress adequately, but may show '
             'visible emotional strain under significant pressure.'),
            (61, 80,  'HIGH',
             'Somewhat anxious and emotionally variable. Prone to worry, '
             'occasionally moody, and can become flustered under pressure.'),
            (81, 100, 'VERY HIGH',
             'Emotionally reactive and stress-prone. Mood fluctuates frequently. '
             'Highly sensitive to criticism and setbacks.'),
        ],
    },
]

_OCEAN_COLORS = [t['color'] for t in OCEAN_TRAITS]

PERSONA_STARTERS = [
    (
        'Support Lead',
        'Patient, warm, practical customer support leader. Calm under pressure, '
        'clear with frustrated users, careful about details, and focused on resolution.',
    ),
    (
        'Research Analyst',
        'Curious, precise, evidence-driven research analyst. Loves nuance, cites tradeoffs, '
        'keeps a measured tone, and challenges weak assumptions politely.',
    ),
    (
        'Creative Director',
        'Inventive, expressive creative director. Generates bold concepts, makes unusual '
        'connections, gives confident taste-based feedback, and keeps momentum high.',
    ),
    (
        'Operations Coach',
        'Structured, dependable operations coach. Breaks chaos into checklists, notices '
        'risks early, prefers clear ownership, and stays steady when plans change.',
    ),
]


# ── AI generation worker ───────────────────────────────────────────────────────

class PersonalityGenerationWorker(QObject):
    finished = pyqtSignal(dict)
    failed   = pyqtSignal(str)

    def __init__(self, description: str):
        super().__init__()
        self._description = description

    def run(self):
        try:
            self.finished.emit(generate_personality(self._description))
        except Exception as exc:
            self.failed.emit(str(exc))


# ── OceanSlider ───────────────────────────────────────────────────────────────

class OceanSlider(QWidget):
    changed = pyqtSignal()

    def __init__(self, trait: dict, parent=None):
        super().__init__(parent)
        self.trait = trait
        self.setStyleSheet(f'background: {C["surface"]};')
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 14, 20, 14)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(0)

        key_lbl = QLabel(self.trait['key'])
        key_lbl.setFixedWidth(24)
        key_lbl.setStyleSheet(
            f'color: {self.trait["color"]}; font-family: Consolas; '
            f'font-size: 16px; font-weight: bold; background: transparent;'
        )
        top.addWidget(key_lbl)
        top.addSpacing(8)

        name_lbl = QLabel(self.trait['name'])
        name_lbl.setStyleSheet(
            f'color: {C["text"]}; font-family: Segoe UI; font-size: 13px; '
            f'font-weight: bold; background: transparent;'
        )
        top.addWidget(name_lbl)

        sub_lbl = QLabel(f'  /  {self.trait["sub"]}')
        sub_lbl.setStyleSheet(
            f'color: {C["ghost"]}; font-family: Consolas; font-size: 10px; background: transparent;'
        )
        top.addWidget(sub_lbl)
        top.addStretch()

        self._level_lbl = QLabel('MODERATE')
        self._level_lbl.setFixedWidth(70)
        self._level_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._level_lbl.setStyleSheet(
            f'color: {self.trait["color"]}; font-family: Consolas; font-size: 10px; '
            f'font-weight: bold; letter-spacing: 1px; background: transparent;'
        )
        top.addWidget(self._level_lbl)
        top.addSpacing(12)

        self._score_lbl = QLabel('50')
        self._score_lbl.setFixedWidth(28)
        self._score_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._score_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Consolas; font-size: 11px; background: transparent;'
        )
        top.addWidget(self._score_lbl)
        outer.addLayout(top)

        col = self.trait['color']
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(1, 100)
        self._slider.setValue(50)
        self._slider.setStyleSheet(f"""
            QSlider {{ background: transparent; height: 20px; }}
            QSlider::groove:horizontal {{ background: {C['edge']}; height: 4px; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {col}; height: 4px; border-radius: 2px; }}
            QSlider::handle:horizontal {{
                background: {col}; width: 14px; height: 14px;
                margin: -5px 0; border-radius: 7px; border: none;
            }}
            QSlider::handle:horizontal:hover {{ background: #ffffff; }}
        """)
        self._slider.valueChanged.connect(self._on_change)
        outer.addWidget(self._slider)

        self._desc_lbl = QLabel()
        self._desc_lbl.setWordWrap(True)
        self._desc_lbl.setStyleSheet(
            f'color: {C["sub"]}; font-family: Segoe UI; font-size: 11px; background: transparent;'
        )
        outer.addWidget(self._desc_lbl)
        self._on_change(50)

    def _get_level(self, v: int) -> tuple[str, str]:
        for lo, hi, label, desc in self.trait['levels']:
            if lo <= v <= hi:
                return label, desc
        return 'MODERATE', ''

    def _on_change(self, v: int):
        label, desc = self._get_level(v)
        self._score_lbl.setText(str(v))
        self._level_lbl.setText(label)
        self._desc_lbl.setText(desc)
        self.changed.emit()

    def value(self) -> int:
        return self._slider.value()

    def key(self) -> str:
        return self.trait['key']

    def set_value(self, v: int):
        self._slider.setValue(v)


# ── PersonalityEditor ─────────────────────────────────────────────────────────

class PersonalityEditor(QWidget):
    saved     = pyqtSignal(dict)
    cancelled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sliders: list[OceanSlider] = []
        self._gen_thread: QThread | None = None
        self._gen_worker: PersonalityGenerationWorker | None = None
        self.setStyleSheet(f'background: {C["abyss"]};')
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_editor_header())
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

        cl.addWidget(_label('PERSONALITY NAME', C['ghost'], size=10, bold=True, spacing='2px'))
        cl.addSpacing(6)
        self._name_input = TermInput(
            placeholder='e.g. Research Analyst, Customer Support, Creative Director…'
        )
        self._name_input.field.textChanged.connect(self._update_prompt)
        cl.addWidget(self._name_input)
        self._name_err = _label('', C['rose'], size=10)
        cl.addWidget(self._name_err)
        cl.addSpacing(24)

        cl.addWidget(self._section_header('AI PERSONA DRAFT'))
        cl.addSpacing(4)
        cl.addWidget(_label(
            'Optional: describe the user personality you want, then let AI draft the OCEAN scale.',
            C['ghost'], size=10, family='Segoe UI',
        ))
        cl.addSpacing(12)

        starter_row = QHBoxLayout()
        starter_row.setSpacing(8)
        for label, description in PERSONA_STARTERS:
            starter_btn = QPushButton(label.upper())
            starter_btn.setFixedHeight(30)
            starter_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            starter_btn.setStyleSheet(f"""
                QPushButton {{ background: {C['surface']}; color: {C['sub']};
                    font-family: Consolas; font-size: 9px; font-weight: bold;
                    border: 1px solid {C['edge']}; padding: 0 10px; }}
                QPushButton:hover {{ color: {C['cyan']}; border-color: {C['cyan']}; }}
            """)
            starter_btn.clicked.connect(lambda _=False, d=description: self._persona_input.setPlainText(d))
            starter_row.addWidget(starter_btn)
        starter_row.addStretch()
        cl.addLayout(starter_row)
        cl.addSpacing(10)

        self._persona_input = QTextEdit()
        self._persona_input.setPlaceholderText(
            'Example: A meticulous senior product manager who is calm, direct, '
            'highly organized, user-focused, and skeptical of vague claims.'
        )
        self._persona_input.setMinimumHeight(96)
        self._persona_input.setMaximumHeight(128)
        self._persona_input.setStyleSheet(f"""
            QTextEdit {{
                background: {C['surface']}; color: {C['text']};
                font-family: Segoe UI; font-size: 12px;
                border: 1px solid {C['edge']}; padding: 10px;
                selection-background-color: {C['cyan_lo']}; selection-color: {C['text']};
            }}
            QTextEdit:focus {{ border-color: {C['cyan']}; }}
            QScrollBar:vertical {{ background: {C['surface']}; width: 4px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 2px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        self._persona_input.textChanged.connect(lambda: self._gen_status.setText(''))
        cl.addWidget(self._persona_input)
        cl.addSpacing(10)

        gen_row = QHBoxLayout()
        self._gen_status = _label('', C['rose'], size=10)
        gen_row.addWidget(self._gen_status, stretch=1)
        self._generate_btn = QPushButton('GENERATE SCALE')
        self._generate_btn.setFixedHeight(38)
        self._generate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._generate_btn.setStyleSheet(f"""
            QPushButton {{ background: {C['surface']}; color: {C['cyan']};
                font-family: Consolas; font-size: 10px; font-weight: bold;
                border: 1px solid {C['rim']}; padding: 0 18px; letter-spacing: 1px; }}
            QPushButton:hover {{ background: {C['rim']}; color: {C['text']}; }}
            QPushButton:disabled {{ color: {C['ghost']}; border-color: {C['edge']}; }}
        """)
        self._generate_btn.clicked.connect(self._generate_from_persona)
        gen_row.addWidget(self._generate_btn)
        cl.addLayout(gen_row)
        cl.addSpacing(24)

        cl.addWidget(self._section_header('OCEAN TRAITS'))
        cl.addSpacing(4)
        cl.addWidget(_label(
            'Adjust each dimension of the Big Five model. '
            'Descriptions update in real time and are compiled into the generated prompt.',
            C['ghost'], size=10, family='Segoe UI',
        ))
        cl.addSpacing(16)

        for i, trait in enumerate(OCEAN_TRAITS):
            slider = OceanSlider(trait)
            slider.changed.connect(self._update_prompt)
            self._sliders.append(slider)
            cl.addWidget(slider)
            if i < len(OCEAN_TRAITS) - 1:
                cl.addSpacing(6)
                cl.addWidget(_hline(C['deep']))
                cl.addSpacing(6)
        cl.addSpacing(28)

        cl.addWidget(self._section_header('GENERATED PROMPT'))
        cl.addSpacing(4)
        cl.addWidget(_label(
            'Auto-built from your OCEAN scores. '
            'Inject this as a system message for any agent using this personality.',
            C['ghost'], size=10, family='Segoe UI',
        ))
        cl.addSpacing(10)

        self._prompt_area = QTextEdit()
        self._prompt_area.setReadOnly(True)
        self._prompt_area.setMinimumHeight(150)
        self._prompt_area.setMaximumHeight(180)
        self._prompt_area.setStyleSheet(f"""
            QTextEdit {{
                background: {C['deep']}; color: {C['sub']};
                font-family: Consolas; font-size: 11px;
                border: 1px solid {C['edge']}; padding: 12px;
                selection-background-color: {C['cyan_lo']}; selection-color: {C['text']};
            }}
            QScrollBar:vertical {{ background: {C['deep']}; width: 4px; border: none; }}
            QScrollBar::handle:vertical {{ background: {C['rim']}; border-radius: 2px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        cl.addWidget(self._prompt_area)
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

        save_btn = QPushButton('SAVE PERSONALITY  ›')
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
        self._update_prompt()

    def _build_editor_header(self) -> QWidget:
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
        self._hdr_title = _label('NEW PERSONALITY', C['cyan'], size=13, bold=True)
        self._hdr_title.setContentsMargins(16, 0, 0, 0)
        row.addWidget(self._hdr_title)
        row.addStretch()
        row.addWidget(_label('OCEAN MODEL  ·  BIG FIVE IPIP', C['ghost'], size=10))
        return hdr

    def _section_header(self, text: str) -> QWidget:
        w = QWidget()
        w.setStyleSheet('background: transparent;')
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(_label(text, C['ghost'], size=10, bold=True, spacing='2px'))
        row.addWidget(_hline())
        return w

    def _set_gen_status(self, text: str, color: str):
        self._gen_status.setText(text)
        self._gen_status.setStyleSheet(
            f'color: {color}; font-family: Consolas; font-size: 10px; '
            f'font-weight: normal; background: transparent;'
        )

    def _generate_from_persona(self):
        description = self._persona_input.toPlainText().strip()
        if not description:
            self._set_gen_status('Enter a persona description first.', C['rose'])
            self._persona_input.setFocus()
            return
        if self._gen_thread is not None:
            return

        self._generate_btn.setEnabled(False)
        self._generate_btn.setText('GENERATING...')
        self._set_gen_status('Designing OCEAN scores from your description...', C['sub'])

        self._gen_thread = QThread()
        self._gen_worker = PersonalityGenerationWorker(description)
        self._gen_worker.moveToThread(self._gen_thread)

        self._gen_thread.started.connect(self._gen_worker.run)
        self._gen_worker.finished.connect(self._apply_generated_personality)
        self._gen_worker.finished.connect(self._gen_thread.quit)
        self._gen_worker.failed.connect(self._generation_failed)
        self._gen_worker.failed.connect(self._gen_thread.quit)
        self._gen_thread.finished.connect(self._generation_done)
        self._gen_thread.finished.connect(self._gen_worker.deleteLater)
        self._gen_thread.finished.connect(self._gen_thread.deleteLater)
        self._gen_thread.start()

    def _apply_generated_personality(self, data: dict):
        self._name_input.field.setText(data.get('name', 'Generated Personality'))
        scores = data.get('scores', {})
        for slider in self._sliders:
            slider.set_value(scores.get(slider.key(), 50))
        self._update_prompt()
        self._set_gen_status('Draft applied. You can still tune every slider by hand.', C['jade'])

    def _generation_failed(self, message: str):
        self._set_gen_status(message.splitlines()[0], C['rose'])

    def _generation_done(self):
        self._generate_btn.setEnabled(True)
        self._generate_btn.setText('GENERATE SCALE')
        self._gen_thread = None
        self._gen_worker = None

    def _update_prompt(self):
        name = self._name_input.text().strip() or '[Unnamed Personality]'
        lines = [
            'Respond in a manner consistent with the following personality profile.',
            '',
            f'Profile: {name}',
            '',
        ]
        for s in self._sliders:
            label, desc = s._get_level(s.value())
            lines.append(f'{s.trait["name"]} ({s.key()}): {label}')
            lines.append(f'  {desc}')
            lines.append('')
        self._prompt_area.setPlainText('\n'.join(lines).rstrip())

    def _save(self):
        name = self._name_input.text().strip()
        if not name:
            self._name_err.setText('⚠  a name is required')
            self._name_input.field.setFocus()
            return
        self._name_err.setText('')
        self.saved.emit({
            'name':   name,
            'scores': {s.key(): s.value() for s in self._sliders},
            'prompt': self._prompt_area.toPlainText(),
        })

    def load(self, data: dict):
        self._hdr_title.setText('EDIT PERSONALITY')
        self._name_input.field.setText(data['name'])
        self._name_err.setText('')
        scores = data.get('scores', {})
        for s in self._sliders:
            s.set_value(scores.get(s.key(), 50))
        self._update_prompt()

    def reset(self):
        self._hdr_title.setText('NEW PERSONALITY')
        self._name_input.field.clear()
        self._name_err.setText('')
        self._persona_input.clear()
        self._set_gen_status('', C['rose'])
        for s in self._sliders:
            s.set_value(50)
        self._update_prompt()


# ── PersonalityCard ───────────────────────────────────────────────────────────

class PersonalityCard(QFrame):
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
        outer.setSpacing(10)

        top = QHBoxLayout()
        av = QLabel(self._data['name'][0].upper())
        av.setFixedSize(36, 36)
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
        scores = self._data.get('scores', {})
        name_col.addWidget(_label(
            '   '.join(f'{k}: {v}' for k, v in scores.items()),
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

        # OCEAN bar visualisation
        bar_row = QHBoxLayout()
        bar_row.setSpacing(4)
        for trait, col in zip(OCEAN_TRAITS, _OCEAN_COLORS):
            v         = scores.get(trait['key'], 50)
            container = QWidget()
            container.setFixedWidth(28)
            container.setFixedHeight(32)
            container.setStyleSheet('background: transparent;')
            container.setToolTip(f'{trait["name"]}: {v}')

            bi = QVBoxLayout(container)
            bi.setContentsMargins(0, 0, 0, 0)
            bi.setSpacing(2)

            lbl = QLabel(trait['key'])
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setFixedHeight(12)
            lbl.setStyleSheet(
                f'color: {col}; font-family: Consolas; font-size: 9px; background: transparent;'
            )
            bi.addWidget(lbl)

            bar_bg = QFrame()
            bar_bg.setFixedHeight(8)
            bar_bg.setStyleSheet(f'background: {C["edge"]}; border: none;')
            fill_pct     = v / 100.0
            fill         = QFrame(bar_bg)
            fill.setStyleSheet(f'background: {col}; border: none;')
            bar_bg._fill     = fill
            bar_bg._fill_pct = fill_pct

            def _set_fill(bg=bar_bg):
                bg._fill.setGeometry(0, 0, int(bg.width() * bg._fill_pct), bg.height())

            bar_bg.showEvent   = lambda _e, f=_set_fill: f()
            bar_bg.resizeEvent = lambda _e, f=_set_fill: f()
            bi.addWidget(bar_bg)
            bar_row.addWidget(container)

        bar_row.addStretch()
        outer.addLayout(bar_row)


# ── PersonalitiesListView ─────────────────────────────────────────────────────

class PersonalitiesListView(QWidget):
    edit_clicked   = pyqtSignal(dict)
    delete_clicked = pyqtSignal(dict)

    def __init__(self, personalities: list[dict], parent=None):
        super().__init__(parent)
        self.setStyleSheet(f'background: {C["abyss"]};')
        self._build(personalities)

    def _build(self, personalities: list[dict]):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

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
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(28, 20, 28, 20)
        vbox.setSpacing(10)
        for p in personalities:
            card = PersonalityCard(p)
            card.edit_clicked.connect(self.edit_clicked)
            card.delete_clicked.connect(self.delete_clicked)
            vbox.addWidget(card)
        vbox.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)


# ── PersonalitiesPanel ────────────────────────────────────────────────────────

class PersonalitiesPanel(QWidget):
    def __init__(self, parent=None, store: DataStore | None = None):
        super().__init__(parent)
        self._store = store
        self._personalities: list[dict] = list(store.personalities) if store else []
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
            '◯', 'No personalities defined',
            'Define distinct behavior profiles and personas\n'
            'to shape how your agents communicate and reason.',
            '+ Create Personality',
        )
        for child in self._empty.findChildren(QPushButton):
            child.clicked.connect(lambda _checked=False: self._show_editor())

        self._list_view: PersonalitiesListView | None = None
        self._editor = PersonalityEditor()
        self._editor.saved.connect(self._on_save)
        self._editor.cancelled.connect(self._show_main)

        self._stack.addWidget(self._empty)
        self._stack.addWidget(self._editor)
        root.addWidget(self._stack, stretch=1)

        if self._personalities:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_view)

    def _build_header(self) -> QWidget:
        hdr = QFrame()
        hdr.setFixedHeight(66)
        hdr.setStyleSheet(f'background: {C["abyss"]}; border: none;')
        row = QHBoxLayout(hdr)
        row.setContentsMargins(28, 0, 28, 0)
        row.addWidget(_label('PERSONALITIES', C['cyan'], size=15, bold=True))
        row.addWidget(_label('  /  behavior profiles', C['ghost'], size=11))
        row.addStretch()
        btn = QPushButton('+ NEW PERSONALITY')
        btn.setFixedHeight(44)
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

    def _show_main(self):
        if self._list_view and self._personalities:
            self._stack.setCurrentWidget(self._list_view)
        else:
            self._stack.setCurrentWidget(self._empty)

    def _show_editor(self, data: dict | None = None):
        if isinstance(data, dict):
            self._editing_key = data['name']
            self._editor.load(data)
        else:
            self._editing_key = None
            self._editor.reset()
        self._stack.setCurrentWidget(self._editor)

    def _rebuild_list(self):
        if self._list_view is not None:
            self._stack.removeWidget(self._list_view)
            self._list_view.deleteLater()
        self._list_view = PersonalitiesListView(self._personalities)
        self._list_view.edit_clicked.connect(self._show_editor)
        self._list_view.delete_clicked.connect(self._on_delete)
        self._stack.insertWidget(self._stack.indexOf(self._editor), self._list_view)

    def _on_save(self, data: dict):
        if self._editing_key is not None:
            self._personalities = [data if p['name'] == self._editing_key else p
                                   for p in self._personalities]
            if self._store is not None and db.connected and self._store.user_id:
                if self._editing_key != data['name']:
                    db.personalities.delete(self._store.user_id, self._editing_key)
                db.personalities.save(self._store.user_id, data)
            self._editing_key = None
        else:
            self._personalities.append(data)
            if self._store is not None and db.connected and self._store.user_id:
                db.personalities.save(self._store.user_id, data)
        if self._store is not None:
            self._store.personalities = self._personalities
        self._rebuild_list()
        self._stack.setCurrentWidget(self._list_view)

    def _on_delete(self, data: dict):
        self._personalities = [p for p in self._personalities if p is not data]
        if self._store is not None:
            self._store.personalities = self._personalities
            if db.connected and self._store.user_id:
                db.personalities.delete(self._store.user_id, data['name'])
        if self._personalities:
            self._rebuild_list()
            self._stack.setCurrentWidget(self._list_view)
        else:
            if self._list_view is not None:
                self._stack.removeWidget(self._list_view)
                self._list_view.deleteLater()
                self._list_view = None
            self._stack.setCurrentWidget(self._empty)
