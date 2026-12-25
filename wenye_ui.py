"""Window chrome, ribbon controls and the paper surface for WenYe."""
from PySide6.QtCore import Qt, QSize, QPoint
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QImage, QPalette
from PySide6.QtWidgets import (QWidget, QToolButton, QVBoxLayout, QHBoxLayout, QFrame,
                               QScrollArea, QTextEdit, QTabBar, QSizePolicy, QGraphicsDropShadowEffect,
                               QMenu)
from wenye_icons import icon, BLUE, INK


THEME = """
QWidget#window {background: qlineargradient(x1:0,y1:0,x2:.35,y2:1,
    stop:0 #e9eef6, stop:.48 #e8ebe9, stop:1 #f0eddb);}
QToolButton {background: transparent; border:0; padding:0; border-radius:5px;color:#252d3b;}
QToolButton:hover {background:rgba(45,76,112,22);}
QToolButton:pressed {background:rgba(45,76,112,40);}
QToolButton:checked {background:#e1ebff;color:#155edb;}
QToolButton:checked:hover {background:#d4e4ff;}
QToolButton:disabled {color:#abb3be;}
QToolButton#danger:hover {background:#e25759;}
QToolButton#export {background:#2366eb;color:white;border-radius:5px;padding-left:10px;}
QToolButton#export:hover {background:#1859d7;}
QToolButton#brand {font-size:16px;font-weight:600;color:#1f3455;padding-left:7px;}
QToolButton#label {padding-left:5px;}
QToolButton#style {background:#fff;border:1px solid #dce0e6;border-radius:5px;}
QToolButton#style:checked {border:2px solid #296af0;}
QToolButton#style:hover {background:#f2f7ff;border-color:#6699ee;}
QFrame#line {background:#d8dde3;border:0;}
QFrame#gallery {background:#f3f5f8;border-radius:6px;}
QFrame#ribbon {background:white;border:1px solid #d3d8df;border-radius:9px;}
QFrame#toolbar {background:rgba(255,255,255,104);border-top:1px solid #d5d9d6;}
QFrame#toolbar QLabel {color:#425063;font-size:12px;}
QFrame#toolbar QToolButton {font-size:12px;}
QFrame#side {background:#fafbfd;border:1px solid #d4dbe3;border-radius:7px;}
QLabel#secondary {color:#4c5b70;font-size:12px;}
QTabBar::tab {background:transparent;border:0;padding:0;}
QTabBar#docs::tab {height:32px;padding:0 16px 0 12px;margin-right:4px;
    color:#465571;background:rgba(47,68,100,11);border-radius:6px;}
QTabBar#docs::tab:hover {background:rgba(255,255,255,165);}
QTabBar#docs::tab:selected {background:#fff;color:#202e48;}
QTabBar#sections::tab {padding:0 4px;margin:0 10px;color:#202838;
    border-bottom:2px solid transparent;font-size:14px;height:29px;}
QTabBar#sections::tab:hover {color:#2762bc;}
QTabBar#sections::tab:selected {color:#115deb;font-weight:600;border-bottom:2px solid #2064eb;}
QComboBox {background:white;border:1px solid #ced3db;padding:0 4px 0 6px;border-radius:4px;}
QComboBox::drop-down {border:0;width:20px;}
QComboBox::down-arrow {image:none;width:0;height:0;}
QComboBox:hover, QComboBox:focus {border-color:#88a9e7;}
QComboBox QAbstractItemView {background:#fff;selection-background-color:#e4eeff;
    selection-color:#1b55c9;outline:0;border:1px solid #d2d9e4;}
QListWidget {border:0; background:transparent;outline:0;}
QListWidget::item {padding:7px;border-radius:4px;}
QListWidget::item:selected {background:#e2edff;color:#124cb4;}
QToolTip {border:1px solid #cfd7e2; background:white;color:#263246;padding:5px;}
QMenu {background:white; border:1px solid #d1d8e2;padding:5px;}
QMenu::item {border-radius:4px;padding:7px 24px 7px 30px;}
QMenu::item:selected {background:#eaf1ff;color:#1755bf;}
QMenu::separator {height:1px;background:#e2e6ee;margin:4px 8px;}
QSlider::groove:horizontal {height:3px;background:#b6bdc9;border-radius:1px;}
QSlider::sub-page:horizontal {background:#306ee8;border-radius:1px;}
QSlider::handle:horizontal {background:white;border:2px solid #3271ec;border-radius:6px;
    width:8px;margin:-5px 0;}
QScrollArea {border:0;background:transparent;}
QScrollBar:vertical {width:13px;background:transparent;}
QScrollBar:horizontal {height:13px;background:transparent;}
QScrollBar::handle {border-radius:4px;background:rgba(74,85,98,88);min-height:32px;min-width:32px;margin:3px;}
QScrollBar::handle:hover {background:rgba(74,85,98,147);}
QScrollBar::add-line, QScrollBar::sub-line {width:0;height:0;border:0;}
QScrollBar::add-page, QScrollBar::sub-page {background:transparent;}
"""


def light_theme(app):
    app.setStyle("Fusion")
    palette = app.palette()
    for key, value in (("Window", "#f6f8fc"), ("Base", "#ffffff"), ("Text", "#212833"),
                       ("WindowText", INK), ("Button", "#f2f5fa"), ("ButtonText", INK),
                       ("Highlight", BLUE), ("HighlightedText", "#ffffff"),
                       ("PlaceholderText", "#9da5b1"), ("ToolTipText", INK), ("ToolTipBase", "#fff")):
        palette.setColor(getattr(QPalette.ColorRole, key), QColor(value))
    app.setPalette(palette)
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "Noto Sans CJK SC", "WenQuanYi Micro Hei", "sans-serif"])
    font.setPixelSize(13)
    app.setFont(font)
    app.setWindowIcon(icon("logo"))
    app.setStyleSheet(THEME)


def box(parent=None, gap=0, margins=(0, 0, 0, 0), vertical=False):
    layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return layout


def line(row, height=60):
    bar = QFrame()
    bar.setObjectName("line")
    bar.setFixedSize(1, height)
    row.addWidget(bar)
    return bar


def shadow(widget, blur=8, offset=2, alpha=30):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setColor(QColor(41, 54, 76, alpha))
    effect.setOffset(0, offset)
    widget.setGraphicsEffect(effect)


def button(symbol, title, action=None, mode="small", width=None, check=False, ink=INK):
    btn = QToolButton()
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    btn.setToolTip(title)
    btn.setAccessibleName(title.split("  ")[0])
    btn.setCheckable(check)
    size, w, h = {"small": (20, 31, 30), "big": (26, 59, 64), "quick": (19, 30, 29),
                  "status": (17, 27, 24), "label": (18, 68, 29), "win": (16, 44, 36)}[mode]
    if symbol:
        btn.setIcon(icon(symbol, ink))
    btn.setIconSize(QSize(size, size))
    btn.setFixedSize(width or w, h)
    if mode == "label":
        btn.setObjectName("label")
    if mode in ("big", "label") or not symbol:
        btn.setText((" " if mode == "label" else "") + btn.accessibleName())
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon if mode == "big"
                               else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    if action:
        btn.clicked.connect(lambda _checked=False: action())
    return btn


def popup(parent, entries):
    menu = QMenu(parent)
    for item in entries:
        if item is None:
            menu.addSeparator()
            continue
        label, symbol, callback = item
        command = menu.addAction(label)
        if symbol:
            command.setIcon(icon(symbol))
        command.triggered.connect(lambda _=False, run=callback: run())
    menu.exec(parent.mapToGlobal(QPoint(0, parent.height() + 3)))
    menu.deleteLater()


class Switch(QToolButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(True)
        self.setFixedSize(33, 22)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("自动保存恢复草稿")
        self.setToolTip("定时写入本地恢复草稿，手动保存才会覆盖原文件")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BLUE if self.isChecked() else "#939eae"))
        p.drawRoundedRect(0, 2, 33, 18, 9, 9)
        p.setBrush(QColor("white"))
        p.drawEllipse(17 if self.isChecked() else 2, 4, 14, 14)
        p.end()


class FileTabs(QTabBar):
    def __init__(self):
        super().__init__()
        self.setObjectName("docs")
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setElideMode(Qt.TextElideMode.ElideRight)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(18, 18))
        self.setUsesScrollButtons(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def tabSizeHint(self, index):
        return QSize(228, 32)

    def minimumTabSizeHint(self, index):
        return QSize(136, 32)


class TitleRow(QWidget):
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().maximize_restore()


class WriterEdit(QTextEdit):
    def __init__(self, workspace):
        super().__init__(workspace)
        self.workspace = workspace
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("QTextEdit{background:#fff;border:none;selection-color:#18233a;"
                           "selection-background-color:#c6dcff;}")
        self.setPlaceholderText("  在这里开始写作…")
        self.document().setDocumentMargin(0)
        font = QFont()
        available = set(QFontDatabase.families())
        preferred = ["宋体", "SimSun", "Noto Serif CJK SC", "Noto Sans CJK SC", "WenQuanYi Micro Hei"]
        font.setFamilies([name for name in preferred if name in available] or ["serif"])
        font.setPointSizeF(12)
        self.setFont(font)
        self.document().setDefaultFont(font)
        self.setCurrentFont(font)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTabStopDistance(36)
        self.setCursorWidth(2)

    def wheelEvent(self, event):
        self.workspace.wheelEvent(event)

    def insertFromMimeData(self, source):
        if source.hasImage() and not source.hasHtml():
            from wenye_docx import image_format
            image = QImage(source.imageData())
            if not image.isNull():
                width = min(image.width(), (self.width() - 10) * 100 / self.workspace.zoom)
                self.textCursor().insertImage(image_format(image, width))
                return
        super().insertFromMimeData(source)


class Paper(QWidget):
    def __init__(self):
        super().__init__()
        self.margin_x = self.margin_y = 0
        self.markers = True
        self.setCursor(Qt.CursorShape.IBeamCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff"))
        if self.markers:
            x, y = self.margin_x, self.margin_y
            length = min(x - 4, y - 4, max(15, self.width() // 34))
            p.setPen(QColor("#c8cdd4"))
            for i, dx in ((x, -1), (self.width() - x, 1)):
                for j, dy in ((y, -1), (self.height() - y, 1)):
                    p.drawLine(i, j, i + dx * length, j)
                    p.drawLine(i, j, i, j + dy * length)
        p.setPen(QColor("#c8cdd2"))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


class PageShadow(QWidget):
    def paintEvent(self, event):
        # Paint just the edges, without rasterizing the whole document on each keystroke.
        p = QPainter(self)
        for step, alpha in enumerate((16, 11, 8, 6, 4, 3, 2, 1)):
            a = 26 - step
            p.setPen(QColor(28, 39, 56, alpha))
            p.drawRect(self.rect().adjusted(a, a+2, -a-1, -a-3))
        p.end()


class PaperView(QScrollArea):
    """A single scroll surface. Scale the layout device, never rewrite user font sizes."""
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.viewport().setAutoFillBackground(False)
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.sheet = PageShadow()
        self.setWidget(self.sheet)
        self.sheet.setAutoFillBackground(False)
        self.paper = Paper()
        self.paper.setParent(self.sheet)
        self.editor = WriterEdit(self)
        self.editor.setParent(self.paper)
        self.setFocusProxy(self.editor)
        self.paper.mousePressEvent = lambda event: self.editor.setFocus()
        self.zoom = 100
        self.paper_type = "A4"
        self.landscape = False
        self.margins = (31.8, 25.4)
        self.device = QImage(1, 1, QImage.Format.Format_RGB32)
        self.update_page()
        self.editor.document().documentLayout().documentSizeChanged.connect(self.grow)
        self.editor.cursorPositionChanged.connect(self.follow)

    def update_page(self):
        w, h = {"A4": (210, 297), "A5": (148, 210), "Letter": (215.9, 279.4)}[self.paper_type]
        if self.landscape:
            w, h = h, w
        self.base_width = round(w * 96 / 25.4)
        scale = 96 * self.zoom / 2540
        dpi = round(scale * 1000)
        self.device.setDotsPerMeterX(dpi)
        self.device.setDotsPerMeterY(dpi)
        doc = self.editor.document()
        doc.documentLayout().setPaintDevice(self.device)
        self.width_px = round(w * scale)
        self.height_px = round(h * scale)
        x, y = (round(m * scale) for m in self.margins)
        self.paper.margin_x, self.paper.margin_y = x, y
        self.editor.move(x + 1, y + 1)
        self.editor.setFixedWidth(self.width_px - 2*x - 2)
        doc.markContentsDirty(0, doc.characterCount())
        self.grow()
        self.paper.update()

    def grow(self, *_):
        dh = int(self.editor.document().size().height()) + 12
        h = max(self.height_px, dh + 2 * self.paper.margin_y + 2)
        self.sheet.setFixedSize(self.width_px + 54, h + 58)
        self.paper.setGeometry(27, 27, self.width_px, h)
        self.editor.setFixedHeight(h - self.paper.margin_y * 2 - 2)
        self.editor.verticalScrollBar().setValue(0)

    def follow(self):
        rect = self.editor.cursorRect()
        point = self.editor.mapTo(self.sheet, rect.center())
        self.ensureVisible(point.x(), point.y(), 24, rect.height() + 24)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.window().zoom_by(10 if event.angleDelta().y() > 0 else -10)
            event.accept()
        else:
            super().wheelEvent(event)
