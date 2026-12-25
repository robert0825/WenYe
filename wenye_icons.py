"""WenYe's toolbar symbols. Strokes are drawn on a 24-unit grid."""
from functools import lru_cache

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from wenye_brand import artwork


INK = "#2e3542"
BLUE = "#2466ed"

# Each entry is the foreground drawing followed by optional accent strokes.
PATHS = {
    "menu": ("M3 5h18M3 12h18M3 19h18",),
    "new": ("M12 4v16M4 12h16",),
    "minus": ("M4 12h16",),
    "close": ("M5 5l14 14M19 5L5 19",),
    "maximize": ("M4.5 4.5h15v15h-15z",),
    "restore": ("M4 8h12v12H4zM8 5V4h12v12h-1",),
    "down": ("M5 9l7 7 7-7",),
    "up": ("M5 15l7-7 7 7",),
    "prev": ("M15 5l-7 7 7 7",),
    "next": ("M9 5l7 7-7 7",),
    "first": ("M5 5v14M18 5l-7 7 7 7",),
    "last": ("M19 5v14M6 5l7 7-7 7",),
    "save": ("M4 3h12l5 5v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM7 3v6h9V4M7 21v-8h10v8M13 5v1",),
    "saveas": ("M11 21H3V3h13l5 5v3M7 3v6h8V3M7 21v-8h5", "M14 18l6-6 2 2-6 6-3 1z"),
    "open": ("M2 18V5h7l2 3h9v3M2 19l3-8h17l-3 8H2z",),
    "undo": ("M8 4L2.5 9 8 14M3 9h11a6 6 0 0 1 0 12h-3",),
    "redo": ("M16 4l5.5 5-5.5 5M21 9H10a6 6 0 0 0 0 12h3",),
    "print": ("M6 8V3h12v5M6 17H2V8h20v9h-4M6 14h12v7H6zM18 11h1",),
    "preview": ("M13 21H4V3h11l4 4v3M14 3v5h5M7 11h4M7 15h2", "M20 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0M19 19l3 3"),
    "desktop": ("M3 4h18v13H3zM12 17v3M8 20h8",),
    "check": ("M21 12a9 9 0 1 1-9-9c1 0 2 .2 3 .5M8 11l4 4 9-10",),
    "export": ("M12 21H5V3h10l4 4v3M14 3v5h5M11 16h11M18 12l4 4-4 4",),
    "paste": ("M8 4H4v16h5M16 4h3v4M8 2h7v5H8z","M11 10h10v12H11zM14 14h4M14 17h4"),
    "brush": ("M3 5h18v6H3zM5 11v4h5v5q2 3 4 0v-5h5v-4", "M7 6v2M10 6v1M13 6v2", "#df8626"),
    "copy": ("M8 8h12v13H8zM5 16H3V3h12v2",),
    "cut": ("M6 14a3.5 3.5 0 1 0 0 7 3.5 3.5 0 1 0 0-7M18 14a3.5 3.5 0 1 0 0 7 3.5 3.5 0 1 0 0-7M8.5 15L19 3M15.5 15L5 3",),
    "bold": ("M6.5 12h8a4.25 4.25 0 0 0 0-8.5h-8v17h8.8a4.25 4.25 0 0 0 0-8.5",),
    "italic": ("M10 4h9M5 20h9M15 4L9 20",),
    "underline": ("M6 3v8a6 6 0 0 0 12 0V3M4 21h16",),
    "strike": ("M18 6c-2-4-12-4-12 1q0 2 3 3M6 17c2 5 12 4 12-1q0-2-3-3M2 12h20",),
    "super": ("M3 9l10 11M3 20L13 9M15 5q1-3 4-2t0 4l-4 3h6",),
    "sub": ("M3 4l10 11M3 15L13 4M15 16q1-3 4-2t0 4l-4 3h6",),
    "grow": ("M2 20L9 4l7 16M5 14h8","M16 6h6M19 3v6"),
    "shrink": ("M2 20L9 4l7 16M5 14h8","M16 6h6"),
    "clear": ("M2 16L8 3l4 9M4 11h7M9 17l8-9 5 5-7 8h-2zM21 21h-6","M14 12l5 5"),
    "color": ("M5 16l7-13 7 13M8 12h8","M4 21h16"),
    "marker": ("M4 15l3-3-1-3 8-7 7 7-7 7-3-1-3 3zM10 6l7 7","M3 21h18","#f3ce24"),
    "bullets": ("M9 5h12M9 12h12M9 19h12","M3 5h1M3 12h1M3 19h1"),
    "numbers": ("M10 6h11M10 12h11M10 18h11","M2 4l2-1v6M2 15q2-3 4-1c1 2-2 4-4 6h5"),
    "outdent": ("M3 4h18M11 9h10M11 15h10M3 20h18","M6 9l-3 3 3 3"),
    "indent": ("M3 4h18M11 9h10M11 15h10M3 20h18","M3 9l3 3-3 3"),
    "align_left": ("M3 4.5h18M3 9.5h12M3 14.5h18M3 19.5h10",),
    "align_center": ("M3 4.5h18M6 9.5h12M3 14.5h18M7 19.5h10",),
    "align_right": ("M3 4.5h18M9 9.5h12M3 14.5h18M11 19.5h10",),
    "align_justify": ("M3 4.5h18M3 9.5h18M3 14.5h18M3 19.5h18",),
    "spacing": ("M11 5h10M11 12h10M11 19h10","M5 3v18M2 6l3-3 3 3M2 18l3 3 3-3"),
    "paragraph": ("M14 4v16M18 4v16M21 4H9a5 5 0 0 0 0 10h5M10 4v10",),
    "search": ("M17.5 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0M16 16l5.5 5.5",),
    "replace": ("M3 6h17l-4-4M21 18H4l4 4M7 15l3-6 3 6M8 13h4", "M17 10h3M17 13h3"),
    "select": ("M4 3l16 8-7 2-2 7zM14 14l6 6",),
    "image": ("M2 4h20v16H2zM2 17l6-6 4 4 5-6 5 6","M11 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0"),
    "table": ("M2 4h20v16H2zM2 14h20M9 9v11M15 9v11","M2 9h20"),
    "addrow": ("M2 4h19v11H2zM2 9h19M9 4v11M15 4v11","M12 17v5M9.5 19.5h5"),
    "addcol": ("M2 4h13v16H2zM2 10h13M2 15h13M8 4v16","M17 12h5M19.5 9.5v5"),
    "break": ("M5 8V2h14v6M5 16v6h14v-6","M2 12h2m3 0h2m3 0h2m3 0h2m3 0h.1"),
    "calendar": ("M3 5h18v16H3zM7 3v4M17 3v4M3 10h18","M7 14h2m3 0h2m-7 3h2"),
    "count": ("M5 3h14v18H5zM8 7h8M8 11h6","M9 15l2 2 4-4"),
    "page": ("M5 2h10l4 4v16H5zM14 2v5h5","M9 11h6M9 15h6"),
    "file": ("M5 2h10l4 4v16H5zM14 2v5h5",),
    "resume": ("M4 2h16v20H4zM8 15h8M8 18h6","M11 7a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0M7 12q2-4 5 0M14 7h3M14 10h3"),
    "report": ("M4 2h16v20H4zM8 7h8","M8 17v-4M12 17v-7M16 17v-5"),
    "letter": ("M2 5h20v14H2z","M3 6l9 7 9-7"),
    "margin": ("M4 2h16v20H4z","M8 6h8v12H8z"),
    "landscape": ("M2 6h20v13H2z","M6 12h12m-3-3 3 3-3 3M9 9l-3 3 3 3"),
    "width": ("M3 4v16M21 4v16M6 12h12M9 9l-3 3 3 3M15 9l3 3-3 3",),
    "zoom_in": ("M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0M16 16l6 6","M6 10h8M10 6v8"),
    "zoom_out": ("M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0M16 16l6 6","M6 10h8"),
    "eye": ("M1 12Q12-4 23 12 12 28 1 12zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",),
    "focus": ("M3 9V3h6M15 3h6v6M3 15v6h6M15 21h6v-6",),
    "outline": ("M3 4h18v16H3zM9 4v16","M12 8h6M12 12h6M12 16h4"),
    "edit": ("M4 15L16 3q1-1 2 0l3 3q1 1 0 2L9 20l-6 1zM14 5l5 5","M14 21h7"),
    "clock": ("M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9z","M12 7v5l4 2"),
}


@lru_cache(maxsize=256)
def icon(name, ink=INK, accent=None):
    if name == "logo":
        return vector_icon(artwork(), (16, 20, 22, 24, 28, 32, 40, 48, 56, 64, 96, 128, 256))
    if name in ("doc", "pdf"):
        fill = "#306ff0" if name == "doc" else "#e45150"
        shape = (f'<path fill="{fill}" d="M3 3q0-2 2-2h10l6 6v14q0 2-2 2H5q-2 0-2-2z"/>'
                 '<path fill="#fff" opacity=".55" d="M15 1v6h6z"/>'
                 '<path stroke="white" stroke-width="1.7" stroke-linecap="round" d="M8 11h8M8 15h6"/>')
    else:
        path, *detail = PATHS[name]
        weight = {"bold": 3, "italic": 2.4, "underline": 2.1}.get(name, 1.8)
        shape = f'<path d="{path}" stroke="{ink}" stroke-width="{weight}"/>'
        if detail:
            color = accent or (detail[1] if len(detail) > 1 else BLUE)
            weight = 3.6 if name in ("color", "marker") else 2.6 if name == "bullets" else 1.9
            shape += f'<path d="{detail[0]}" stroke="{color}" stroke-width="{weight}"/>'
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
           '<g fill="none" stroke-linejoin="round" stroke-linecap="round">' + shape + '</g></svg>')
    return vector_icon(svg, (14, 16, 18, 20, 22, 24, 26, 28, 32, 36, 40, 48, 56, 64))


def vector_icon(svg, sizes):
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    result = QIcon()
    for side in sizes:
        # Render small marks at higher resolution for clean diagonal edges.
        scale = 4 if side <= 48 else 1
        pm = QPixmap(side * scale, side * scale)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        renderer.render(painter)
        painter.end()
        if scale > 1:
            pm = pm.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        result.addPixmap(pm)
    return result
