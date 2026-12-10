"""Scalable SVG icon helper for PySide6 desktop UI."""

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVG_PATHS = {
    "folder": (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" '
        'fill="none" stroke="{color}" stroke-width="1.75" stroke-linejoin="round"/>'
    ),
    "folder_out": (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" '
        'fill="none" stroke="{color}" stroke-width="1.75" stroke-linejoin="round"/>'
        '<path d="M12 11v5m0 0-2-2m2 2 2-2" fill="none" stroke="{color}" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "copy": (
        '<rect x="8" y="8" width="11" height="11" rx="2" fill="none" '
        'stroke="{color}" stroke-width="1.75"/>'
        '<path d="M5 15V6a1 1 0 0 1 1-1h9" fill="none" stroke="{color}" '
        'stroke-width="1.75" stroke-linecap="round"/>'
    ),
    "move": (
        '<path d="M5 12h14m0 0-4-4m4 4-4 4" fill="none" stroke="{color}" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "pause": (
        '<rect x="7" y="6" width="3.2" height="12" rx="1" fill="{color}"/>'
        '<rect x="13.8" y="6" width="3.2" height="12" rx="1" fill="{color}"/>'
    ),
    "play": (
        '<path d="M8 6.5v11l9-5.5z" fill="{color}" stroke="{color}" '
        'stroke-linejoin="round"/>'
    ),
    "stop": (
        '<rect x="7" y="7" width="10" height="10" rx="1.5" fill="{color}"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="9" fill="none" stroke="{color}" stroke-width="1.75"/>'
        '<path d="M12 11v5m0-8h.01" fill="none" stroke="{color}" '
        'stroke-width="1.9" stroke-linecap="round"/>'
    ),
    "theme": (
        '<circle cx="12" cy="12" r="4.5" fill="none" stroke="{color}" stroke-width="1.75"/>'
        '<path d="M12 3v2m0 14v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41'
        'M3 12h2m14 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41" '
        'fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round"/>'
    ),
}


def make_svg_icon(name, color="#f1f5f9", size=16):
    body = _SVG_PATHS.get(name, _SVG_PATHS["info"]).format(color=color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
        f'height="{size}" viewBox="0 0 24 24">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)
