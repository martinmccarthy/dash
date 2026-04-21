"""
DataStore — in-memory cross-tab state passed to all panels.
_INDICATOR_SS — shared QSS for QRadioButton / QCheckBox indicators.
"""

from ui.theme import C


class DataStore:
    def __init__(self):
        self.user_id:       str        = ''
        self.prompts:       list[dict] = []
        self.personalities: list[dict] = []
        self.articles:      list[dict] = []
        self.agents:        list[dict] = []


_INDICATOR_SS = f"""
    QRadioButton {{
        spacing: 0px; background: transparent;
        color: {C['text']}; font-family: Segoe UI; font-size: 12px;
    }}
    QRadioButton::indicator {{
        width: 16px; height: 16px; border-radius: 8px;
        border: 2px solid {C['rim']}; background: {C['deep']};
    }}
    QRadioButton::indicator:checked {{
        background: {C['cyan']}; border: 2px solid {C['cyan']};
    }}
    QCheckBox {{
        spacing: 0px; background: transparent;
        color: {C['text']}; font-family: Segoe UI; font-size: 12px;
    }}
    QCheckBox::indicator {{
        width: 16px; height: 16px;
        border: 2px solid {C['rim']}; background: {C['deep']};
    }}
    QCheckBox::indicator:checked {{
        background: {C['cyan']}; border: 2px solid {C['cyan']};
    }}
"""
