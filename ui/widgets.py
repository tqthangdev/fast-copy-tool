"""Reusable UI widgets for Fast Copy Tool."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.tokens import SPACING, THEMES


class PathSelectorRow(QWidget):
    """Labelled path input paired with a browse button."""

    browse_clicked = Signal()
    text_edited = Signal(str)

    def __init__(self, button_text, placeholder, button_width=136, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["sm"])

        self.btn_browse = QPushButton(button_text)
        self.btn_browse.setMinimumWidth(button_width)
        self.btn_browse.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_browse.setCursor(Qt.PointingHandCursor)
        self.btn_browse.clicked.connect(self.browse_clicked.emit)

        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText(placeholder)
        self.line_edit.setClearButtonEnabled(True)
        self.line_edit.textEdited.connect(self.text_edited.emit)

        layout.addWidget(self.btn_browse)
        layout.addWidget(self.line_edit, 1)

    def text(self):
        return self.line_edit.text()

    def setText(self, value):
        self.line_edit.setText(value)

    def setToolTip(self, tip):
        self.line_edit.setToolTip(tip)

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.btn_browse.setEnabled(enabled)
        self.line_edit.setEnabled(enabled)


class TransferProgressCard(QFrame):
    """Displays transfer status, progress, and live transfer stats."""

    details_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        layout.setSpacing(SPACING["sm"])

        top_row = QHBoxLayout()
        top_row.setSpacing(SPACING["sm"])

        self.status_badge = QLabel("READY")
        self.status_badge.setObjectName("statusBadge")

        self.detail_btn = QPushButton("Details")
        self.detail_btn.setObjectName("ghostBtn")
        self.detail_btn.setCursor(Qt.PointingHandCursor)
        self.detail_btn.setVisible(False)
        self.detail_btn.clicked.connect(self.details_requested.emit)

        top_row.addWidget(self.status_badge)
        top_row.addStretch(1)
        top_row.addWidget(self.detail_btn)
        layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        layout.addWidget(self.progress_bar)

        self.stats_label = QLabel("0 B of 0 B  •  0 B/s")
        self.stats_label.setObjectName("monoStats")
        self.stats_label.setWordWrap(True)
        self.stats_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.stats_label)

    def set_badge(self, text, role="neutral", theme_name="dark"):
        t = THEMES.get(theme_name, THEMES["dark"])
        palette = {
            "neutral": (t["elevated"], t["text_secondary"]),
            "running": (t["primary"], "#ffffff"),
            "paused": (t["warning"], "#111827"),
            "success": (t["success"], "#ffffff"),
            "error": (t["error"], "#ffffff"),
        }
        bg, fg = palette.get(role, palette["neutral"])
        self.status_badge.setText(text.upper())
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; "
            "font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px;"
        )

    def reset_transfer(self, theme_name="dark"):
        self.progress_bar.setValue(0)
        self.stats_label.setText("0 B of 0 B  •  0 B/s")
        self.detail_btn.setVisible(False)
        self.set_badge("Running", role="running", theme_name=theme_name)
