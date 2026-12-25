"""The document ribbon and its selection-sensitive formatting controls."""
from functools import partial

from PySide6.QtCore import Qt, QSignalBlocker, QSize
from PySide6.QtGui import (QColor, QFont, QPainter, QTextBlockFormat, QTextCharFormat, QTextCursor,
                           QTextListFormat, QTextOption)
from PySide6.QtWidgets import (QWidget, QFrame, QFontComboBox, QComboBox, QStackedWidget,
                               QSizePolicy, QToolButton, QColorDialog)
from wenye_icons import icon, BLUE
from wenye_ui import box, button, line, popup


ALIGNMENTS = [
    ("align_left", "左对齐", Qt.AlignmentFlag.AlignLeft, "Ctrl+L"),
    ("align_center", "居中", Qt.AlignmentFlag.AlignHCenter, "Ctrl+E"),
    ("align_right", "右对齐", Qt.AlignmentFlag.AlignRight, "Ctrl+R"),
    ("align_justify", "两端对齐", Qt.AlignmentFlag.AlignJustify, "Ctrl+J")
]
STYLES = ["正文", "标题 1", "标题 2", "标题 3"]
SIZES = [6, 7, 8, 9, 10, 10.5, 11, 12, 14, 15, 16, 18, 20, 22, 24, 26, 28, 32, 36, 42, 48, 56, 72, 96]
VA = QTextCharFormat.VerticalAlignment


class Arrow:
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        icon("down", "#505866").paint(painter, self.width()-18, (self.height()-14)//2, 14, 14)
        painter.end()


class FontField(Arrow, QFontComboBox):
    pass


class SizeField(Arrow, QComboBox):
    pass


class Ribbon(QStackedWidget):
    def __init__(self, window):
        super().__init__()
        self.host = window
        self.controls = {}
        self.painter_format = None
        self.panels = {}
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.build_home()
        self.build_pages()

    @property
    def edit(self):
        return self.host.active.editor

    def panel(self, name):
        panel = QWidget()
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.panels[name] = self.addWidget(panel)
        return box(panel, 6, (10, 5, 10, 5))

    def show_page(self, name):
        self.setCurrentIndex(self.panels[name])

    def small(self, row, symbol, tip, action, checked=False, width=31):
        btn = button(symbol, tip, action, width=width, check=checked)
        self.controls[symbol] = btn
        row.addWidget(btn)
        return btn

    def build_home(self):
        row = self.panel("开始")
        self.brush = button("brush", "格式刷", self.brush_toggle, "big", 54, True)
        row.addWidget(self.brush)
        row.addWidget(button("paste", "粘贴  Ctrl+V", lambda: self.edit.paste(), "big", 45))
        clipboard = box(vertical=True, gap=3)
        self.small(clipboard, "cut", "剪切  Ctrl+X", lambda: self.edit.cut())
        self.small(clipboard, "copy", "复制  Ctrl+C", lambda: self.edit.copy())
        row.addLayout(clipboard)
        line(row)
        fonts = box(vertical=True, gap=3)
        top = box(gap=3)
        self.families = FontField()
        self.families.setToolTip("字体")
        self.families.setFixedSize(146, 28)
        self.families.currentFontChanged.connect(lambda f: self.change("setFontFamilies", [f.family()]))
        self.families.activated.connect(lambda *_: self.edit.setFocus())
        self.sizes = SizeField()
        self.sizes.setToolTip("字号（磅）")
        self.sizes.setEditable(True)
        self.sizes.addItems([str(num) for num in SIZES])
        self.sizes.setFixedSize(62, 28)
        self.sizes.activated.connect(self.commit_size)
        self.sizes.lineEdit().returnPressed.connect(self.commit_size)
        top.addWidget(self.families)
        top.addWidget(self.sizes)
        self.small(top, "grow", "增大字号", lambda: self.step_size(1), width=28)
        self.small(top, "shrink", "减小字号", lambda: self.step_size(-1), width=28)
        self.small(top, "clear", "清除字符格式", self.clear, width=28)
        top.addStretch()
        fonts.addLayout(top)
        bottom = box(gap=2)
        for sym, tip, func in [
                ("bold", "加粗  Ctrl+B", self.toggle_bold),
                ("italic", "斜体  Ctrl+I", lambda: self.change("setFontItalic", not self.edit.fontItalic())),
                ("underline", "下划线  Ctrl+U", lambda: self.change("setFontUnderline", not self.edit.fontUnderline())),
                ("strike", "删除线", lambda: self.change("setFontStrikeOut", not self.edit.currentCharFormat().fontStrikeOut())),
                ("super", "上标", lambda: self.vertical(VA.AlignSuperScript)),
                ("sub", "下标", lambda: self.vertical(VA.AlignSubScript))]:
            self.small(bottom, sym, tip, func, True, 30)
        line(bottom, 17)
        self.highlight = QColor("#ffdf38")
        self.foreground = QColor(BLUE)
        for sym, name, attr, setter in [("marker", "高亮", "highlight", "setBackground"),
                                        ("color", "字体颜色", "foreground", "setForeground")]:
            self.small(bottom, sym, name,
                       lambda a=attr, s=setter: self.change(s, getattr(self, a)), width=30)
            arrow = button("down", "选择" + name, partial(self.pick_color, attr, sym, setter), width=16)
            arrow.setIconSize(QSize(12, 12))
            bottom.addWidget(arrow)
        bottom.addStretch()
        fonts.addLayout(bottom)
        row.addLayout(fonts)
        line(row)
        para = box(vertical=True, gap=3)
        top, bottom = box(gap=3), box(gap=3)
        self.small(top, "bullets", "项目符号", lambda: self.list_style(QTextListFormat.Style.ListDisc), True)
        self.small(top, "numbers", "编号", lambda: self.list_style(QTextListFormat.Style.ListDecimal), True)
        self.small(top, "outdent", "减少缩进", lambda: self.indent(-1))
        self.small(top, "indent", "增加缩进", lambda: self.indent(1))
        self.small(top, "paragraph", "显示或隐藏段落标记", self.toggle_marks, True)
        for sym, tip, align, key in ALIGNMENTS:
            self.small(bottom, sym, tip + "  " + key, partial(self.align, align), True)
        self.small(bottom, "spacing", "段落行距", self.spacing)
        para.addLayout(top)
        para.addLayout(bottom)
        row.addLayout(para)
        line(row)

        self.gallery = QFrame()
        self.gallery.setObjectName("gallery")
        self.gallery.setFixedHeight(61)
        self.gallery.setMaximumWidth(610)
        cards = box(self.gallery, 4, (4, 4, 4, 4))
        self.cards = []
        for level, label in enumerate(STYLES):
            card = QToolButton()
            card.setText(label)
            card.setToolTip("应用" + label + "样式")
            card.setObjectName("style")
            card.setCheckable(True)
            card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            font = QFont()
            font.setPixelSize((14, 21, 18, 16)[level])
            font.setBold(bool(level))
            card.setFont(font)
            card.clicked.connect(lambda _, n=level: self.apply_style(n))
            cards.addWidget(card, 1)
            self.cards.append(card)
        more = button("down", "全部样式", self.all_styles, width=18)
        more.setIconSize(QSize(14, 14))
        self.more_styles = more
        cards.addWidget(more)
        row.addWidget(self.gallery, 1)
        line(row)
        row.addWidget(button("search", "查找  Ctrl+F", self.host.find_text, "big", 49))
        edit = box(vertical=True, gap=3)
        edit.addWidget(button("replace", "替换  Ctrl+H", self.host.replace_text, "label", 69))
        edit.addWidget(button("select", "全选  Ctrl+A", lambda: self.edit.selectAll(), "label", 69))
        row.addLayout(edit)
        self.extra = QWidget()
        tools = box(self.extra, 5)
        line(tools)
        tools.addWidget(button("table", "表格", self.host.insert_table, "big", 53))
        tools.addWidget(button("image", "图片", self.host.insert_image, "big", 53))
        tools.addWidget(button("count", "字数统计", self.host.word_count, "big", 69))
        row.addWidget(self.extra)
        self.spacer = QWidget()
        self.spacer.setMinimumWidth(0)
        row.addWidget(self.spacer)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = event.size().width()
        self.extra.setVisible(w >= 1280)
        self.cards[3].setVisible(w >= 1150)
        self.cards[2].setVisible(w >= 1040)
        self.cards[1].setVisible(w >= 945)
        self.spacer.setFixedWidth(max(0, w - 1650))
        self.families.setFixedWidth(146 if w >= 1040 else 127)

    def build_pages(self):
        h = self.host
        self.table_ops = []
        def group(*entries):
            for symbol, tip, run in entries:
                btn = button(symbol, tip, run, "big", max(65, 18 + 14 * len(tip)))
                row.addWidget(btn)
                if symbol in ("addrow", "addcol"):
                    self.table_ops.append(btn)
                if symbol == "prev":
                    self.prev = btn
                if symbol == "next":
                    self.next = btn
        row = self.panel("插入")
        group(("table", "表格", h.insert_table), ("addrow", "添加行", lambda: self.edit.textCursor().currentTable().appendRows(1)),
              ("addcol", "添加列", lambda: self.edit.textCursor().currentTable().appendColumns(1)))
        line(row)
        group(("image", "本地图片", h.insert_image), ("break", "分页符", h.page_break),
              ("calendar", "日期", h.insert_date))
        line(row)
        group(*[(sym, label, partial(h.new_document, label)) for sym, label in
                zip(("file", "resume", "report", "letter"), h.templates)])
        row.addStretch()
        row = self.panel("页面布局")
        group(("page", "纸张大小", h.paper_size), ("margin", "页边距", h.page_margins),
              ("landscape", "切换方向", h.orientation))
        line(row)
        group(("break", "分页符", h.page_break), ("preview", "打印预览", h.preview),
              ("print", "打印", h.print_document))
        row.addStretch()
        row = self.panel("审阅")
        group(("search", "查找", h.find_text), ("replace", "替换", h.replace_text),
              ("count", "字数统计", h.word_count), ("eye", "只读模式", h.reading))
        row.addStretch()
        row = self.panel("视图")
        group(("zoom_out", "缩小", lambda: h.zoom_by(-10)), ("zoom_in", "放大", lambda: h.zoom_by(10)),
              ("file", "实际大小", lambda: h.set_zoom(100)), ("width", "适合页宽", h.fit_width))
        line(row)
        group(("margin", "页边标记", h.toggle_corners), ("paragraph", "段落标记", self.toggle_marks),
              ("eye", "只读模式", h.reading), ("focus", "全屏", h.fullscreen))
        row.addStretch()
        row = self.panel("工具")
        group(("open", "打开", h.open_file), ("save", "保存", h.save), ("saveas", "另存为", h.save_as))
        line(row)
        group(("export", "导出 PDF", h.export_pdf), ("preview", "打印预览", h.preview),
              ("print", "打印", h.print_document), ("count", "字数统计", h.word_count))
        row.addStretch()
        row = self.panel("PDF")
        group(("first", "首页", lambda: h.turn_page(-1000000)), ("prev", "上一页", lambda: h.turn_page(-1)),
              ("next", "下一页", lambda: h.turn_page(1)), ("last", "末页", lambda: h.turn_page(1000000)))
        line(row)
        group(("edit", "替换文字", h.replace_pdf_text), ("image", "插入图片", h.add_pdf_image),
              ("outline", "文字面板", h.toggle_sidebar))
        line(row)
        group(("zoom_out", "缩小", lambda: h.zoom_by(-10)), ("zoom_in", "放大", lambda: h.zoom_by(10)),
              ("width", "适合页宽", h.fit_width), ("print", "打印", h.print_document))
        row.addStretch()

    def sync(self):
        if not self.host.active or self.host.active.pdf is not None:
            return
        e = self.edit
        cursor, fmt = e.textCursor(), e.currentCharFormat()
        families = fmt.fontFamilies() or e.document().defaultFont().families()
        family = families[0] if families else e.document().defaultFont().family()
        with QSignalBlocker(self.families), QSignalBlocker(self.sizes):
            if not self.families.hasFocus():
                self.families.setCurrentFont(QFont(family))
                if family in ("宋体", "SimSun"):
                    self.families.setEditText("宋体")
            if not self.sizes.hasFocus():
                self.sizes.setCurrentText(f"{self.point_size():g}")
        for sym in ("cut", "copy"):
            self.controls[sym].setEnabled(cursor.hasSelection())
        self.controls["bold"].setChecked(e.fontWeight() >= QFont.Weight.Bold)
        self.controls["italic"].setChecked(e.fontItalic())
        self.controls["underline"].setChecked(e.fontUnderline())
        self.controls["strike"].setChecked(fmt.fontStrikeOut())
        self.controls["super"].setChecked(fmt.verticalAlignment() == VA.AlignSuperScript)
        self.controls["sub"].setChecked(fmt.verticalAlignment() == VA.AlignSubScript)
        self.controls["paragraph"].setChecked(bool(e.document().defaultTextOption().flags()
                                                    & QTextOption.Flag.ShowLineAndParagraphSeparators))
        lst = cursor.currentList()
        for sym, kind in (("numbers", QTextListFormat.Style.ListDecimal), ("bullets", QTextListFormat.Style.ListDisc)):
            self.controls[sym].setChecked(lst is not None and lst.format().style() == kind)
        for sym, _, flag, _ in ALIGNMENTS:
            self.controls[sym].setChecked(bool(e.alignment() & flag))
        for level, card in enumerate(self.cards):
            card.setChecked(cursor.blockFormat().headingLevel() == level)
        for control in self.table_ops:
            control.setEnabled(cursor.currentTable() is not None)

    def change(self, setter, value):
        if self.host.active is None or self.host.active.pdf is not None or self.edit.isReadOnly():
            return
        fmt = QTextCharFormat()
        getattr(fmt, setter)(value)
        self.edit.mergeCurrentCharFormat(fmt)
        self.sync()

    def point_size(self):
        return self.edit.fontPointSize() or self.edit.document().defaultFont().pointSizeF()

    def commit_size(self, *_):
        try:
            size = float(self.sizes.currentText())
            if 5 <= size <= 144:
                self.change("setFontPointSize", size)
        except ValueError:
            pass
        self.edit.setFocus()
        self.sync()

    def step_size(self, sense):
        current = self.point_size()
        sizes = SIZES if sense > 0 else reversed(SIZES)
        self.change("setFontPointSize", next((v for v in sizes if (v-current)*sense > 0), current))

    def toggle_bold(self):
        self.change("setFontWeight", QFont.Weight.Normal if self.edit.fontWeight() >= QFont.Weight.Bold
                    else QFont.Weight.Bold)

    def vertical(self, mode):
        self.change("setVerticalAlignment", VA.AlignNormal if self.edit.currentCharFormat().verticalAlignment() == mode else mode)

    def clear(self):
        self.edit.setCurrentCharFormat(QTextCharFormat())
        self.sync()

    def pick_color(self, attr, sym, setter):
        color = QColorDialog.getColor(getattr(self, attr), self.host, "选择颜色")
        if color.isValid():
            setattr(self, attr, color)
            self.controls[sym].setIcon(icon(sym, accent=color.name()))
            self.change(setter, color)

    def brush_toggle(self):
        self.painter_format = self.edit.currentCharFormat() if self.brush.isChecked() else None
        self.edit.viewport().setCursor(Qt.CursorShape.CrossCursor if self.painter_format else Qt.CursorShape.IBeamCursor)

    def finish_brush(self):
        if self.painter_format is not None and self.edit.textCursor().hasSelection():
            fmt = self.painter_format
            self.cancel_brush()
            self.edit.setCurrentCharFormat(fmt)
            self.sync()

    def cancel_brush(self):
        self.painter_format = None
        self.brush.setChecked(False)
        self.edit.viewport().setCursor(Qt.CursorShape.IBeamCursor)

    def align(self, alignment):
        self.edit.setAlignment(alignment)
        self.sync()

    def indent(self, delta):
        fmt = QTextBlockFormat()
        fmt.setIndent(max(0, min(9, self.edit.textCursor().blockFormat().indent() + delta)))
        self.edit.textCursor().mergeBlockFormat(fmt)

    def spacing(self):
        popup(self.controls["spacing"], [(name, None, partial(self.set_spacing, value))
                                        for name, value in [("单倍行距", 100), ("1.15 倍", 115),
                                                            ("1.5 倍", 150), ("2 倍", 200)]])

    def set_spacing(self, percent):
        fmt = QTextBlockFormat()
        fmt.setLineHeight(percent, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        self.edit.textCursor().mergeBlockFormat(fmt)

    def toggle_marks(self):
        doc = self.edit.document()
        option = doc.defaultTextOption()
        option.setFlags(option.flags() ^ QTextOption.Flag.ShowLineAndParagraphSeparators)
        doc.setDefaultTextOption(option)
        self.sync()

    def list_style(self, style):
        c = self.edit.textCursor()
        lst = c.currentList()
        if lst and lst.format().style() == style:
            fmt = QTextBlockFormat()
            fmt.setObjectIndex(-1)
            fmt.setIndent(0)
            c.mergeBlockFormat(fmt)
        else:
            c.createList(style)
        self.sync()

    def all_styles(self):
        popup(self.more_styles, [(name, None, partial(self.apply_style, i)) for i, name in enumerate(STYLES)])

    def apply_style(self, level):
        c = self.edit.textCursor()
        c.beginEditBlock()
        if not c.hasSelection():
            c.select(QTextCursor.SelectionType.BlockUnderCursor)
        fmt = QTextCharFormat()
        fmt.setFontPointSize((12, 22, 18, 15)[level])
        fmt.setFontWeight(QFont.Weight.Bold if level else QFont.Weight.Normal)
        block = QTextBlockFormat()
        block.setHeadingLevel(level)
        block.setBottomMargin(9 if level else 0)
        c.mergeBlockFormat(block)
        c.mergeBlockCharFormat(fmt)
        c.mergeCharFormat(fmt)
        c.endEditBlock()
        self.edit.mergeCurrentCharFormat(fmt)
        self.edit.setFocus()
        self.sync()
