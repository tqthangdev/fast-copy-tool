"""Centralized Qt stylesheet generated from semantic design tokens."""

from ui.tokens import THEMES, TYPOGRAPHY


def build_stylesheet(theme_name="dark"):
    t = THEMES.get(theme_name, THEMES["dark"])
    ty = TYPOGRAPHY

    return f"""
QWidget {{
    background-color: {t["bg"]};
    color: {t["text_primary"]};
    font-family: {ty["font_family"]};
    font-size: {ty["size_base"]}px;
}}

QDialog {{
    background-color: {t["bg"]};
}}

QWidget#card, QFrame#card {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
}}

QFrame#statusStrip {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
}}

QLabel#aboutInfo {{
    background: transparent;
    color: {t["text_primary"]};
}}

QLabel#appTitle {{
    color: {t["text_primary"]};
    font-size: {ty["size_xl"]}px;
    font-weight: 650;
    background: transparent;
}}

QLabel#appSubtitle {{
    color: {t["text_secondary"]};
    font-size: {ty["size_sm"]}px;
    background: transparent;
}}

QLabel#sectionTitle {{
    color: {t["text_secondary"]};
    font-size: {ty["size_xs"]}px;
    font-weight: 700;
    background: transparent;
}}

QLabel#mutedLabel {{
    color: {t["text_secondary"]};
    font-size: {ty["size_sm"]}px;
    background: transparent;
}}

QLabel#monoStats {{
    color: {t["text_primary"]};
    font-family: {ty["mono_family"]};
    font-size: {ty["size_sm"]}px;
    background: transparent;
}}

QLabel#statusBadge {{
    font-size: {ty["size_xs"]}px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 4px;
    background-color: {t["elevated"]};
    color: {t["text_secondary"]};
}}

QLineEdit {{
    background-color: {t["input"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 7px 10px;
    color: {t["text_primary"]};
    selection-background-color: {t["primary"]};
    min-height: 22px;
}}

QLineEdit:hover {{
    border-color: {t["text_muted"]};
}}

QLineEdit:focus {{
    border: 1px solid {t["border_focus"]};
}}

QLineEdit:disabled {{
    background-color: {t["disabled_bg"]};
    color: {t["disabled_fg"]};
}}

QPushButton {{
    background-color: {t["control"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 5px 9px;
    color: {t["text_primary"]};
    font-weight: 550;
    min-height: 22px;
}}

QPushButton:hover {{
    background-color: {t["hover"]};
    border-color: {t["text_muted"]};
}}

QPushButton:pressed {{
    background-color: {t["pressed"]};
}}

QPushButton:focus {{
    border: 1px solid {t["border_focus"]};
}}

QPushButton:disabled {{
    background-color: {t["disabled_bg"]};
    color: {t["disabled_fg"]};
    border-color: {t["border"]};
}}

QPushButton#primary {{
    background-color: {t["primary"]};
    border: 1px solid {t["primary"]};
    color: #ffffff;
    font-weight: 650;
}}

QPushButton#primary:hover {{
    background-color: {t["primary_hover"]};
    border-color: {t["primary_hover"]};
}}

QPushButton#primary:pressed {{
    background-color: {t["primary_pressed"]};
}}

QPushButton#primary:disabled {{
    background-color: {t["primary_disabled_bg"]};
    border-color: {t["primary_disabled_bg"]};
    color: {t["primary_disabled_fg"]};
}}

QPushButton#danger {{
    background-color: {t["danger"]};
    border: 1px solid {t["danger"]};
    color: #ffffff;
    font-weight: 650;
}}

QPushButton#danger:hover {{
    background-color: {t["danger_hover"]};
    border-color: {t["danger_hover"]};
}}

QPushButton#danger:pressed {{
    background-color: {t["danger_pressed"]};
}}

QPushButton#danger:disabled {{
    background-color: {t["danger_disabled_bg"]};
    border-color: {t["danger_disabled_bg"]};
    color: {t["danger_disabled_fg"]};
}}

QPushButton#ghostBtn {{
    background-color: transparent;
    border: 1px solid {t["border"]};
    color: {t["text_secondary"]};
    padding: 4px 8px;
    min-height: 20px;
}}

QPushButton#ghostBtn:hover {{
    background-color: {t["hover"]};
    color: {t["text_primary"]};
}}

QProgressBar {{
    background-color: {t["input"]};
    border: 1px solid {t["border"]};
    border-radius: 5px;
    text-align: center;
    color: {t["text_primary"]};
    font-family: {ty["mono_family"]};
    font-size: {ty["size_sm"]}px;
    font-weight: 650;
    min-height: 12px;
    max-height: 12px;
}}

QProgressBar::chunk {{
    background-color: {t["primary"]};
    border-radius: 4px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {t["border"]};
    min-height: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background: {t["text_muted"]};
}}
"""
