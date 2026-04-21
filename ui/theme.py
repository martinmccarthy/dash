"""
Terminal Noir palette and label/line factory helpers.
Import everything from here: `from ui.theme import C, _label, _hline, _vline`
"""

from PyQt6.QtWidgets import QLabel, QFrame

C = {
    # Backgrounds — warm blacks
    'void':    '#050402',
    'abyss':   '#0a0907',
    'deep':    '#111008',
    'surface': '#181610',
    'card':    '#1f1c12',
    'edge':    '#2d2a16',
    'rim':     '#3f3c1e',
    'bright':  '#534f28',

    # Accents
    'cyan':    '#ffc904',   # gold — primary accent
    'cyan_lo': '#271f00',   # dark gold (avatar bg, selection highlight)
    'amber':   '#ff9800',   # orange — secondary / file badges
    'jade':    '#4cde7a',   # success / active
    'rose':    '#ff3355',   # error / destructive

    # Text
    'text':    '#f0e8c8',   # warm ivory
    'sub':     '#857840',   # muted gold
    'ghost':   '#4e4a24',   # dim warm (subtle labels)
    'white':   '#ffffff',
}


def _label(text: str, color: str, size: int = 11, bold: bool = False,
           family: str = 'Consolas', spacing: str = '') -> QLabel:
    lbl = QLabel(text)
    weight = 'bold' if bold else 'normal'
    ls = f'letter-spacing: {spacing};' if spacing else ''
    lbl.setStyleSheet(
        f'color: {color}; font-family: {family}; font-size: {size}px; '
        f'font-weight: {weight}; background: transparent; {ls}'
    )
    return lbl


def _hline(color: str = None) -> QFrame:
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f'background: {color or C["edge"]}; border: none;')
    return f


def _vline(color: str = None) -> QFrame:
    f = QFrame()
    f.setFixedWidth(1)
    f.setStyleSheet(f'background: {color or C["edge"]}; border: none;')
    return f
