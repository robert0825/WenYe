"""WenYe desktop editor."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import date
from functools import partial

import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QSize, QEvent, QSignalBlocker, QMarginsF
from PySide6.QtGui import (QImage, QPixmap, QShortcut, QTextCursor,
                           QTextFormat, QTextDocument,
                           QPageLayout, QPageSize, QPainter)
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QLabel, QLineEdit, QListWidget,
                               QMainWindow, QMessageBox, QScrollArea, QSlider, QStackedWidget,
                               QTabBar, QWidget, QInputDialog, QDialog, QSizePolicy)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewDialog

from wenye_icons import icon
from wenye_docx import read_docx, write_docx, image_format, table_format
from wenye_ui import TitleRow, FileTabs, Switch, PaperView, light_theme, box, shadow, button, line, popup
from wenye_ribbon import Ribbon, ALIGNMENTS

APP_NAME = "文页"
if sys.platform == "win32":
    DATA_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home()))
elif sys.platform == "darwin":
    DATA_ROOT = Path.home() / "Library" / "Application Support"
else:
    DATA_ROOT = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
APP_DIR = DATA_ROOT / "WenYe"
DRAFT_DIR = APP_DIR / "Drafts"
MAX_INPUT_BYTES = 200 * 1024 * 1024
TEMPLATES = {
    "空白文档": "",
    "简历": "个人简历\n\n姓名：\n电话：\n邮箱：\n\n教育经历\n\n工作经历\n\n技能特长\n",
    "报告": "报告标题\n\n一、摘要\n\n二、背景\n\n三、内容\n\n四、结论\n",
    "信件": "称呼：\n\n您好！\n\n\n此致\n敬礼\n\n署名：\n日期：\n",
}


def atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".wenye-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


class Document:
    def __init__(self, name, view, path=None, pdf=None):
        self.name = name
        self.view = view
        self.path = path
        self.pdf = pdf
        self.editor = view.editor if pdf is None else None
        self.page = 0
        self.zoom = 100
        self.dirty = False
        self.pending = False
        self.recovered = False
        self.draft_id = uuid.uuid4().hex
        self.opened_docx = bool(path and path.suffix.lower() == ".docx")

    def pdf_bytes(self):
        return self.pdf.tobytes(garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP)


class WenYe(QMainWindow):
    templates = TEMPLATES

    def __init__(self, *, recover=True):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(960, 560)
        screen = self.screen().availableGeometry()
        self.resize(min(1500, screen.width()-60), min(960, screen.height()-60))
        self.documents = []
        self.active = None
        self.serial = 0
        self.previous_tab = 0
        self.mode_before_fullscreen = False
        self.build()
        self.new_document()
        self.shortcuts()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.autosave)
        self.timer.start(2400)
        QApplication.instance().installEventFilter(self)
        if recover:
            QTimer.singleShot(0, self.recover)

    def build(self):
        root = QWidget()
        root.setObjectName("window")
        self.setCentralWidget(root)
        outer = box(root, vertical=True)
        self.title_row = TitleRow()
        self.title_row.setFixedHeight(42)
        top = box(self.title_row, 3, (9, 3, 2, 0))
        brand = button("logo", "文页", self.file_menu, "label", 88)
        brand.setIconSize(QSize(28, 28))
        brand.setObjectName("brand")
        top.addWidget(brand)
        top.addSpacing(7)
        self.files = FileTabs()
        self.files.currentChanged.connect(self.switch)
        top.addWidget(self.files)
        top.addWidget(button("new", "新建文档  Ctrl+N", self.new_document, "quick"))
        self.switcher = button("down", "切换文档", self.tab_list, "quick", 22)
        self.switcher.setIconSize(QSize(14, 14))
        top.addWidget(self.switcher)
        top.addStretch()
        top.addWidget(button("minus", "最小化", self.showMinimized, "win"))
        self.max_btn = button("maximize", "最大化", self.maximize_restore, "win")
        top.addWidget(self.max_btn)
        close = button("close", "关闭文页", self.close, "win")
        close.setObjectName("danger")
        top.addWidget(close)
        outer.addWidget(self.title_row)

        self.commands = QWidget()
        self.commands.setFixedHeight(37)
        cmd = box(self.commands, 1, (11, 0, 14, 3))
        self.file_btn = button("menu", "文件", self.file_menu, "label", 61)
        cmd.addWidget(self.file_btn)
        cmd.addSpacing(6)
        line(cmd, 17)
        cmd.addSpacing(11)
        self.auto_label = QLabel("自动保存")
        cmd.addWidget(self.auto_label)
        cmd.addSpacing(6)
        self.auto = Switch()
        cmd.addWidget(self.auto)
        cmd.addSpacing(9)
        self.quick = {}
        for sym, text, callback in (("open", "打开  Ctrl+O", self.open_file),
                                    ("save", "保存  Ctrl+S", self.save),
                                    ("print", "打印  Ctrl+P", self.print_document),
                                    ("preview", "打印预览", self.preview),
                                    ("undo", "撤销  Ctrl+Z", lambda: self.active.editor.undo()),
                                    ("redo", "重做  Ctrl+Y", lambda: self.active.editor.redo())):
            b = button(sym, text, callback, "quick")
            self.quick[sym] = b
            cmd.addWidget(b)
        cmd.addStretch(4)
        self.sections = QTabBar()
        self.sections.setObjectName("sections")
        self.sections.setFixedSize(396, 33)
        self.sections.setDrawBase(False)
        self.sections.setExpanding(False)
        self.sections.setUsesScrollButtons(False)
        self.sections.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.sections.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for text in ("开始", "插入", "页面布局", "审阅", "视图", "工具", "PDF"):
            self.sections.addTab(text)
        self.sections.setTabVisible(6, False)
        cmd.addWidget(self.sections)
        cmd.addStretch(6)
        self.local = button("desktop", "仅本地", self.show_location, "label", 86)
        self.local.setToolTip("查看当前文件位置")
        cmd.addWidget(self.local)
        cmd.addSpacing(8)
        self.export = button("export", "导出 PDF", self.export_pdf, "label", 102, ink="#ffffff")
        self.export.setObjectName("export")
        cmd.addWidget(self.export)
        outer.addWidget(self.commands)

        self.ribbon_container = QWidget()
        self.ribbon_container.setFixedHeight(88)
        shelf = box(self.ribbon_container, margins=(11, 1, 11, 6))
        card = QFrame()
        card.setObjectName("ribbon")
        shadow(card, 6, 2, 33)
        shelf.addWidget(card)
        tray = box(card, 0, (0, 0, 5, 0))
        self.ribbon = Ribbon(self)
        tray.addWidget(self.ribbon, 1)
        self.fold = button("up", "收起功能区  Ctrl+F1", self.collapse, "quick", 22)
        self.fold.setIconSize(QSize(15, 15))
        tray.addWidget(self.fold, 0, Qt.AlignmentFlag.AlignBottom)
        outer.addWidget(self.ribbon_container)
        self.sections.currentChanged.connect(self.section)
        self.sections.tabBarClicked.connect(self.show_ribbon)
        self.sections.tabBarDoubleClicked.connect(self.collapse)
        self.views = QStackedWidget()
        outer.addWidget(self.views, 1)
        self.status = QFrame()
        self.status.setObjectName("toolbar")
        self.status.setFixedHeight(31)
        foot = box(self.status, 5, (16, 1, 8, 0))
        self.page_info = QLabel("A4")
        foot.addWidget(self.page_info)
        foot.addSpacing(8)
        line(foot, 15)
        self.counter = button(None, "字数  0", self.word_count, "status", 85)
        foot.addWidget(self.counter)
        line(foot, 15)
        foot.addSpacing(8)
        self.state_icon = QLabel()
        foot.addWidget(self.state_icon)
        self.state = QLabel()
        foot.addWidget(self.state)
        foot.addStretch(1)
        self.reader = button("eye", "只读模式", self.reading, "status", check=True)
        foot.addWidget(self.reader)
        self.marks_btn = button("margin", "页边标记", self.toggle_corners, "status", check=True)
        foot.addWidget(self.marks_btn)
        foot.addWidget(button("width", "适合页宽", self.fit_width, "status"))
        line(foot, 16)
        self.percent = button(None, "100%", lambda: self.set_zoom(100), "status", 56)
        self.percent.setToolTip("恢复 100% 显示")
        foot.addWidget(self.percent)
        foot.addWidget(button("minus", "缩小", lambda: self.zoom_by(-10), "status"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(50, 200)
        self.slider.setFixedWidth(140)
        self.slider.setValue(100)
        self.slider.setTracking(False)
        self.slider.valueChanged.connect(self.set_zoom)
        foot.addWidget(self.slider)
        foot.addWidget(button("new", "放大", lambda: self.zoom_by(10), "status"))
        line(foot, 16)
        foot.addWidget(button("focus", "全屏  F11", self.fullscreen, "status"))
        outer.addWidget(self.status)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "local"):
            self.local.setVisible(self.width() > 1080)
            self.quick["preview"].setVisible(self.width() > 1010)
            self.files.setMaximumWidth(max(240, self.width() - 365))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "max_btn"):
            large = self.isMaximized() or self.isFullScreen()
            self.max_btn.setIcon(icon("restore" if large else "maximize"))
            self.max_btn.setToolTip("还原" if large else "最大化")

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.MouseButtonRelease and self.active and self.active.editor:
            if obj is self.active.editor.viewport():
                self.ribbon.finish_brush()
        if (kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress) and isinstance(obj, QWidget)
                and obj.window() is self and not self.isMaximized() and not self.isFullScreen()):
            pos = self.mapFromGlobal(event.globalPosition().toPoint())
            side = Qt.Edge(0)
            if pos.x() < 5:
                side |= Qt.Edge.LeftEdge
            elif pos.x() >= self.width()-5:
                side |= Qt.Edge.RightEdge
            if pos.y() < 4:
                side |= Qt.Edge.TopEdge
            elif pos.y() >= self.height()-4:
                side |= Qt.Edge.BottomEdge
            if side and kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                return self.windowHandle().startSystemResize(side)
        return super().eventFilter(obj, event)

    def maximize_restore(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def fullscreen(self):
        if self.isFullScreen():
            self.showMaximized() if self.mode_before_fullscreen else self.showNormal()
            self.title_row.show()
        else:
            self.mode_before_fullscreen = self.isMaximized()
            self.title_row.hide()
            self.showFullScreen()

    def shortcuts(self):
        for key, callback in (("Ctrl+N", self.new_document), ("Ctrl+O", self.open_file),
                              ("Ctrl+S", self.save), ("Ctrl+Shift+S", self.save_as),
                              ("Ctrl+W", self.close_tab), ("Ctrl+P", self.print_document),
                              ("Ctrl+F1", self.collapse), ("F11", self.fullscreen),
                              ("Esc", self.escape), ("Ctrl+0", lambda: self.set_zoom(100)),
                              ("Ctrl+Tab", lambda: self.files.setCurrentIndex((self.files.currentIndex()+1) % len(self.documents)))):
            QShortcut(key, self, callback)
        self.edit_keys = []
        for key, callback in [("Ctrl+F", self.find_text), ("Ctrl+H", self.replace_text),
                              ("Ctrl+B", self.ribbon.controls["bold"].click),
                              ("Ctrl+I", self.ribbon.controls["italic"].click),
                              ("Ctrl+U", self.ribbon.controls["underline"].click)] + [
                (key, partial(self.ribbon.align, flag)) for _, _, flag, key in ALIGNMENTS]:
            self.edit_keys.append(QShortcut(key, self, callback))

    def escape(self):
        if self.isFullScreen():
            self.fullscreen()
        if self.active.editor:
            self.ribbon.cancel_brush()
            if self.active.editor.isReadOnly():
                self.reading()

    def collapse(self, *_):
        self.ribbon_container.setVisible(self.ribbon_container.isHidden())

    def show_ribbon(self, *_):
        self.ribbon_container.show()

    def section(self, index):
        if index >= 0:
            self.ribbon.show_page(self.sections.tabText(index))

    def file_menu(self):
        entries = [("新建文档\tCtrl+N", "new", self.new_document),
                   ("打开文件…\tCtrl+O", "open", self.open_file), None,
                   ("保存\tCtrl+S", "save", self.save), ("另存为…\tCtrl+Shift+S", "saveas", self.save_as),
                   ("导出 PDF…", "export", self.export_pdf), None,
                   ("打印预览", "preview", self.preview), ("打印…\tCtrl+P", "print", self.print_document),
                   None, ("恢复草稿…", "clock", partial(self.recover, True)),
                   ("关闭文档\tCtrl+W", "close", self.close_tab)]
        popup(self.file_btn, entries)

    def tab_list(self):
        popup(self.switcher, [(d.name, "pdf" if d.pdf else "doc", partial(self.files.setCurrentIndex, i))
                             for i, d in enumerate(self.documents)])

    def show_location(self):
        text = str(self.active.path) if self.active.path else "这份文档还没有保存到文件。"
        QMessageBox.information(self, "本地文件", text)

    def attach(self, doc):
        self.documents.append(doc)
        self.views.addWidget(doc.view)
        if doc.editor:
            doc.editor.textChanged.connect(lambda: self.changed(doc))
            doc.editor.currentCharFormatChanged.connect(lambda *_: self.format_changed(doc))
            doc.editor.cursorPositionChanged.connect(lambda: self.format_changed(doc))
            doc.editor.selectionChanged.connect(lambda: self.format_changed(doc))
            doc.editor.undoAvailable.connect(lambda *_: self.format_changed(doc))
            doc.editor.redoAvailable.connect(lambda *_: self.format_changed(doc))
        with QSignalBlocker(self.files):
            index = self.files.addTab(icon("pdf" if doc.pdf else "doc"), doc.name)
            close = button("close", "关闭文档  Ctrl+W", lambda: self.close_tab(doc), "status", 23)
            close.setIconSize(QSize(14, 14))
            self.files.setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
            self.files.setCurrentIndex(index)
        self.switch(index)

    def switch(self, index):
        if not 0 <= index < len(self.documents):
            return
        if self.active and self.active.editor:
            self.ribbon.cancel_brush()
            self.previous_tab = max(0, self.sections.currentIndex())
        d = self.active = self.documents[index]
        self.views.setCurrentWidget(d.view)
        pdf = d.pdf is not None
        with QSignalBlocker(self.sections):
            self.sections.setFixedWidth(73 if pdf else 396)
            self.sections.setTabVisible(6, pdf)
            for i in range(6):
                self.sections.setTabVisible(i, not pdf)
            self.sections.setCurrentIndex(6 if pdf else min(5, self.previous_tab))
        self.section(self.sections.currentIndex())
        self.reader.setVisible(not pdf)
        self.marks_btn.setVisible(not pdf)
        self.counter.setVisible(not pdf)
        if pdf:
            self.render_pdf()
        else:
            self.marks_btn.setChecked(d.view.paper.markers)
            self.reader.setChecked(d.editor.isReadOnly())
            d.editor.setFocus()
        self.refresh(d)
        self.zoom_display()
        self.format_changed(d)

    def format_changed(self, d):
        if d is not self.active:
            return
        writable = bool(d.editor and not d.editor.isReadOnly())
        self.quick["undo"].setEnabled(writable and d.editor.document().isUndoAvailable())
        self.quick["redo"].setEnabled(writable and d.editor.document().isRedoAvailable())
        self.ribbon.widget(0).setEnabled(writable)
        self.ribbon.widget(1).setEnabled(writable)
        self.ribbon.widget(2).setEnabled(writable)
        for key in getattr(self, "edit_keys", []):
            key.setEnabled(writable)
        self.ribbon.sync()

    def changed(self, d):
        d.dirty = d.pending = True
        self.refresh(d)

    def refresh(self, d):
        if d not in self.documents:
            return
        i = self.documents.index(d)
        text = d.name + ("  •" if d.dirty else "")
        self.files.setTabText(i, text)
        self.files.setTabToolTip(i, str(d.path or d.name))
        if d is not self.active:
            return
        self.setWindowTitle(f"{text} - {APP_NAME}")
        if d.editor:
            self.counter.setText(f"字数  {self.count(d)}")
            self.page_info.setText(f"{d.view.paper_type}   {'横向' if d.view.landscape else '纵向'}")
        else:
            self.page_info.setText(f"第 {d.page+1} / {len(d.pdf)} 页")
        if d.dirty:
            self.message("未保存" if d.pending else "已保存本地草稿", "clock" if d.pending else "check")
        elif d.path:
            self.message("已保存到本地", "check")
        else:
            self.message("就绪", "check")
        if d.editor and d.editor.isReadOnly():
            self.message("只读模式 · 按 Esc 退出", "eye")

    @staticmethod
    def count(d):
        return len("".join(d.editor.toPlainText().split()))

    def message(self, text, symbol="check"):
        self.state.setText(text)
        self.state_icon.setPixmap(icon(symbol, "#40745d" if symbol == "check" else "#697890").pixmap(16, 16))

    def new_document(self, template="空白文档"):
        self.serial += 1
        view = PaperView()
        d = Document(f"文档{self.serial}" if template == "空白文档" else f"{template}{self.serial}", view)
        if TEMPLATES[template]:
            view.editor.setPlainText(TEMPLATES[template])
            d.dirty = d.pending = True
        self.attach(d)

    def close_tab(self, doc=None):
        d = doc or self.active
        if d.dirty:
            result = QMessageBox.question(self, "关闭文档", f"要保存对“{d.name}”的修改吗？\n选择不保存会保留本地恢复草稿。",
                                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.No |
                                          QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Save)
            if result == QMessageBox.StandardButton.Cancel:
                return
            if result == QMessageBox.StandardButton.Save:
                self.files.setCurrentIndex(self.documents.index(d))
                if not self.save():
                    return
            elif not self.write_draft(d):
                QMessageBox.warning(self, "无法关闭", "草稿写入失败，请先另存为。")
                return
        i = self.documents.index(d)
        with QSignalBlocker(self.files):
            self.files.removeTab(i)
            self.documents.pop(i)
        if d is self.active:
            self.active = None
        self.views.removeWidget(d.view)
        d.view.deleteLater()
        if d.pdf:
            d.pdf.close()
        if self.documents:
            self.switch(self.files.currentIndex())
        else:
            self.new_document()

    def open_file(self):
        name, _ = QFileDialog.getOpenFileName(self, "打开文件", "", "文档和 PDF (*.docx *.doc *.txt *.pdf)")
        if name:
            self.open_path(Path(name))

    def open_path(self, path):
        for i, existing in enumerate(self.documents):
            if existing.path == path:
                self.files.setCurrentIndex(i)
                return
        try:
            if path.stat().st_size > MAX_INPUT_BYTES:
                raise ValueError("文件超过 200 MB。")
            ext = path.suffix.lower()
            if ext == ".pdf":
                d = self.open_pdf(path)
                if not d:
                    return
            elif ext in (".docx", ".txt"):
                view = PaperView()
                d = Document(path.name, view, path)
                if ext == ".docx":
                    read_docx(path, view)
                else:
                    d.editor.setPlainText(path.read_text(encoding="utf-8-sig"))
            else:
                raise ValueError("请选择 DOCX、TXT 或 PDF 文件。旧版 DOC 需先转换为 DOCX。")
            self.attach(d)
        except (ValueError, OSError, KeyError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as exc:
            QMessageBox.warning(self, "无法打开", str(exc))

    def save_as(self):
        return self.save(True)

    def save(self, choose=False):
        d = self.active
        path = d.path
        if choose or path is None or d.recovered:
            types = "PDF (*.pdf)" if d.pdf else "Word 文档 (*.docx);;文本文件 (*.txt)"
            default = str(path) if path else d.name + (".pdf" if d.pdf else ".docx")
            name, selected = QFileDialog.getSaveFileName(self, "另存为", default, types)
            if not name:
                return False
            path = Path(name)
            if not path.suffix:
                path = path.with_suffix(".pdf" if d.pdf else ".txt" if "*.txt" in selected else ".docx")
                if path.exists() and QMessageBox.question(self, "确认覆盖", f"覆盖已有的 {path.name} 吗？") != QMessageBox.StandardButton.Yes:
                    return False
        if path.suffix.lower() not in ((".pdf",) if d.pdf else (".docx", ".txt")):
            QMessageBox.warning(self, "无法保存", "请选择匹配的文件扩展名。")
            return False
        if any(other is not d and other.path == path for other in self.documents):
            QMessageBox.warning(self, "无法保存", "目标文件已在另一个标签页中打开。")
            return False
        if d.opened_docx and d.path == path:
            result = QMessageBox.warning(self, "确认覆盖 DOCX",
                "当前仅支持基础文档。原有复杂排版、页眉页脚等内容可能丢失。是否覆盖？",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if result != QMessageBox.StandardButton.Save:
                return False
        try:
            if d.pdf:
                data = d.pdf_bytes()
            elif path.suffix.lower() == ".docx":
                data = write_docx(d.view)
            else:
                data = d.editor.toPlainText().encode("utf-8")
            atomic_write(path, data)
            d.name, d.path = path.name, path
            d.dirty = d.pending = d.opened_docx = d.recovered = False
            self.clear_draft(d)
            self.refresh(d)
            return True
        except Exception as exc:
            QMessageBox.critical(self, "保存失败", str(exc))
            return False

    def new_printer(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        d = self.active
        if d.editor:
            v = d.view
            x, y = v.margins
            orientation = QPageLayout.Orientation.Landscape if v.landscape else QPageLayout.Orientation.Portrait
            printer.setPageLayout(QPageLayout(QPageSize(getattr(QPageSize.PageSizeId, v.paper_type)),
                                               orientation, QMarginsF(x, y, x, y), QPageLayout.Unit.Millimeter))
        return printer

    def export_pdf(self):
        d = self.active
        if d.pdf:
            return self.save_as()
        name, _ = QFileDialog.getSaveFileName(self, "导出 PDF", Path(d.name).stem + ".pdf", "PDF (*.pdf)")
        if not name:
            return
        target = Path(name)
        if target.suffix.lower() != ".pdf" or any(v.path == target for v in self.documents):
            QMessageBox.warning(self, "无法导出", "请选择未在文页打开的 .pdf 文件。")
            return
        try:
            with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                out = Path(tmp) / "document.pdf"
                printer = self.new_printer()
                printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                printer.setOutputFileName(str(out))
                self.paint_print(printer)
                if out.stat().st_size == 0:
                    raise OSError("PDF 写入失败。")
                os.replace(out, target)
            self.message("PDF 已导出")
        except Exception as exc:
            QMessageBox.warning(self, "无法导出 PDF", str(exc))

    def print_document(self):
        printer = self.new_printer()
        if QPrintDialog(printer, self).exec() == QDialog.DialogCode.Accepted:
            self.paint_print(printer)

    def preview(self):
        printer = self.new_printer()
        dialog = QPrintPreviewDialog(printer, self)
        dialog.setWindowTitle("打印预览")
        dialog.paintRequested.connect(self.paint_print)
        dialog.resize(900, 750)
        dialog.exec()
        dialog.deleteLater()

    def paint_print(self, printer):
        d = self.active
        if d.editor:
            d.editor.document().print_(printer)
            return
        p = QPainter(printer)
        if not p.isActive():
            return
        try:
            start, stop = max(0, printer.fromPage()-1), min(printer.toPage() or len(d.pdf), len(d.pdf))
            for i in range(start, stop):
                if i > start:
                    printer.newPage()
                page = d.pdf[i]
                scale = min(2.5, 3000 / max(page.rect.width, page.rect.height, 1))
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                img = QImage.fromData(pix.tobytes("png"))
                rect = p.viewport()
                size = img.size().scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
                center = rect.center()
                rect.setSize(size)
                rect.moveCenter(center)
                p.drawImage(rect, img)
        finally:
            p.end()

    def open_pdf(self, path):
        pdf = fitz.open(stream=path.read_bytes(), filetype="pdf")
        if pdf.needs_pass:
            password, ok = QInputDialog.getText(self, "PDF 密码", "输入密码", QLineEdit.EchoMode.Password)
            if not ok:
                pdf.close()
                return None
            if not pdf.authenticate(password):
                pdf.close()
                raise ValueError("PDF 密码错误。")
        if not len(pdf):
            pdf.close()
            raise ValueError("PDF 没有页面。")
        view = QWidget()
        d = Document(path.name, view, path, pdf)
        area = box(view, 16, (14, 12, 12, 10))
        d.panel = QFrame()
        d.panel.setObjectName("side")
        d.panel.setFixedWidth(258)
        panel = box(d.panel, 6, (10, 8, 10, 10), vertical=True)
        head = box()
        head.addWidget(QLabel("  本页文字"))
        head.addStretch()
        head.addWidget(button("close", "隐藏面板", self.toggle_sidebar, "status"))
        panel.addLayout(head)
        d.blocks = QListWidget()
        d.blocks.itemDoubleClicked.connect(lambda *_: self.replace_pdf_text())
        panel.addWidget(d.blocks)
        area.addWidget(d.panel)
        d.scroll = QScrollArea()
        d.scroll.viewport().setAutoFillBackground(False)
        d.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        d.canvas = QLabel()
        d.scroll.setWidget(d.canvas)
        area.addWidget(d.scroll, 1)
        return d

    def render_pdf(self):
        d = self.active
        page = d.pdf[d.page]
        scale = min(d.zoom / 75, 4900 / max(1, page.rect.width, page.rect.height))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = QImage.fromData(pix.tobytes("png"))
        d.canvas.setPixmap(QPixmap.fromImage(image))
        d.canvas.setFixedSize(image.size())
        d.blocks.clear()
        d.texts = [(b[4].strip(), b[:4]) for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
        for text, _ in d.texts:
            d.blocks.addItem(" ".join(text.split())[:140])
        self.ribbon.prev.setEnabled(d.page > 0)
        self.ribbon.next.setEnabled(d.page + 1 < len(d.pdf))
        self.refresh(d)

    def toggle_sidebar(self):
        panel = self.active.panel
        panel.setVisible(panel.isHidden())

    def turn_page(self, delta):
        d = self.active
        d.page = min(len(d.pdf)-1, max(0, d.page + delta))
        self.render_pdf()
        d.scroll.verticalScrollBar().setValue(0)

    def replace_pdf_text(self):
        d = self.active
        i = d.blocks.currentRow()
        if i < 0:
            d.panel.show()
            self.message("请先在左侧选择要修改的文字块", "edit")
            return
        original, rect = d.texts[i]
        new, ok = QInputDialog.getMultiLineText(self, "替换 PDF 文字", "替换内容", original)
        if not ok or new == original:
            return
        page = d.pdf[d.page]
        if page.first_annot is not None and any(a.type[0] == fitz.PDF_ANNOT_REDACT for a in page.annots()):
            QMessageBox.warning(self, "无法替换", "该页已有待处理的密文标记。请先在原软件中处理。")
            return
        if not d.pdf.permissions & fitz.PDF_PERM_MODIFY:
            QMessageBox.warning(self, "只读文件", "该 PDF 不允许修改。")
            return
        try:
            area = fitz.Rect(rect)
            size = min(14, area.height / max(1, len(original.splitlines())) * .68)
            while new.strip() and size >= 5:
                shape = page.new_shape()
                if shape.insert_textbox(area, new, fontname="china-s", fontsize=size) >= 0:
                    break
                size -= .5
            if size < 5 and new.strip():
                QMessageBox.warning(self, "文字过长", "内容超出原区域，原文已保留。请缩短内容。")
                return
            page.add_redact_annot(area, fill=False)
            page.apply_redactions(images=0, graphics=0)
            if new.strip():
                shape.commit(overlay=True)
            self.changed(d)
            self.render_pdf()
        except Exception as exc:
            QMessageBox.warning(self, "替换失败", str(exc))

    def add_pdf_image(self):
        d = self.active
        if not d.pdf.permissions & fitz.PDF_PERM_MODIFY:
            QMessageBox.warning(self, "只读文件", "该 PDF 不允许修改。")
            return
        name, _ = QFileDialog.getOpenFileName(self, "插入图片", "", "图片 (*.jpg *.jpeg *.png *.bmp)")
        if name:
            try:
                page = d.pdf[d.page]
                page.insert_image(fitz.Rect(40, 40, 260, 210), filename=name, overlay=True)
                self.changed(d)
                self.render_pdf()
            except Exception as exc:
                QMessageBox.warning(self, "插入失败", str(exc))

    def zoom_display(self):
        with QSignalBlocker(self.slider):
            self.slider.setValue(self.active.zoom)
        self.percent.setText(f"{self.active.zoom}%")

    def set_zoom(self, value):
        d = self.active
        d.zoom = min(200, max(50, int(value)))
        if d.pdf:
            self.render_pdf()
        else:
            scroll = d.view.verticalScrollBar()
            old_y = scroll.value() / max(1, d.view.zoom)
            d.view.zoom = d.zoom
            d.view.update_page()
            scroll.setValue(round(old_y*d.zoom))
        self.zoom_display()

    def zoom_by(self, delta):
        self.set_zoom(self.active.zoom + delta)

    def fit_width(self):
        d = self.active
        if d.pdf:
            self.set_zoom((d.scroll.viewport().width()-16)*75 / max(1, d.pdf[d.page].rect.width))
        else:
            self.set_zoom((d.view.viewport().width()-60)*100 / d.view.base_width)

    def toggle_corners(self):
        paper = self.active.view.paper
        paper.markers = not paper.markers
        paper.update()
        self.marks_btn.setChecked(paper.markers)

    def reading(self):
        d = self.active
        d.editor.setReadOnly(not d.editor.isReadOnly())
        self.reader.setChecked(d.editor.isReadOnly())
        self.format_changed(d)
        self.refresh(d)

    def paper_size(self):
        v = self.active.view
        sizes = ["A4", "A5", "Letter"]
        val, ok = QInputDialog.getItem(self, "纸张大小", "纸张", sizes, sizes.index(v.paper_type), False)
        if ok:
            v.paper_type = val
            v.update_page()
            self.changed(self.active)

    def page_margins(self):
        v = self.active.view
        choices = {"标准  ·  上下 25.4 / 左右 31.8 mm": (31.8, 25.4), "窄  ·  12.7 mm": (12.7, 12.7),
                   "适中  ·  20 mm": (20, 20), "宽  ·  32 mm": (32, 32)}
        label, ok = QInputDialog.getItem(self, "页边距", "选择页边距", list(choices),
                                         next((i for i, v0 in enumerate(choices.values()) if v0 == v.margins), 0), False)
        if ok:
            v.margins = choices[label]
            v.update_page()
            self.changed(self.active)

    def orientation(self):
        v = self.active.view
        v.landscape = not v.landscape
        v.update_page()
        self.changed(self.active)

    def word_count(self):
        d = self.active
        text = d.editor.toPlainText()
        QMessageBox.information(self, "字数统计", f"字符数（不含空格）  {self.count(d)}\n"
                                f"字符数（含空格）  {len(text)}\n段落数  {d.editor.document().blockCount()}")

    def find_text(self):
        edit = self.active.editor
        value, ok = QInputDialog.getText(self, "查找", "查找内容", text=edit.textCursor().selectedText())
        if ok and value:
            if not edit.find(value):
                hit = edit.document().find(value, 0)
                if hit.isNull():
                    self.message("未找到匹配内容", "search")
                    return
                edit.setTextCursor(hit)
            edit.setFocus()
            self.active.view.follow()

    def replace_text(self):
        edit = self.active.editor
        if edit.isReadOnly():
            return
        old, ok = QInputDialog.getText(self, "替换", "查找内容", text=edit.textCursor().selectedText())
        if not ok or not old:
            return
        new, ok = QInputDialog.getText(self, "全部替换", "替换为")
        if not ok:
            return
        cursor = QTextCursor(edit.document())
        cursor.beginEditBlock()
        count = 0
        pos = 0
        while True:
            match = edit.document().find(old, pos, QTextDocument.FindFlag.FindCaseSensitively)
            if match.isNull():
                break
            match.insertText(new)
            pos = match.position()
            count += 1
        cursor.endEditBlock()
        self.message(f"已替换 {count} 处")

    def insert_table(self):
        rows, ok = QInputDialog.getInt(self, "插入表格", "行数", 3, 1, 60)
        if not ok:
            return
        cols, ok = QInputDialog.getInt(self, "插入表格", "列数", 3, 1, 12)
        if ok:
            self.active.editor.textCursor().insertTable(rows, cols, table_format())
            self.active.editor.setFocus()

    def insert_image(self):
        name, _ = QFileDialog.getOpenFileName(self, "插入图片", "", "图片 (*.png *.jpg *.jpeg *.bmp)")
        if not name:
            return
        image = QImage(name)
        if image.isNull():
            QMessageBox.warning(self, "无法插入", "请使用有效图片。")
            return
        edit = self.active.editor
        w = min(image.width(), (edit.width() - 10) * 100 / self.active.zoom)
        edit.textCursor().insertImage(image_format(image, w))

    def insert_date(self):
        self.active.editor.insertPlainText(date.today().strftime("%Y年%m月%d日"))

    def page_break(self):
        c = self.active.editor.textCursor()
        c.insertBlock()
        fmt = c.blockFormat()
        fmt.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
        c.setBlockFormat(fmt)
        self.message("已插入分页符，可在打印预览查看")

    def autosave(self):
        if self.auto.isChecked():
            for d in self.documents:
                if d.pending:
                    self.write_draft(d)

    def write_draft(self, d):
        if not d.pending:
            return True
        try:
            DRAFT_DIR.mkdir(parents=True, exist_ok=True)
            suffix = ".pdf" if d.pdf else ".html"
            data = d.pdf_bytes() if d.pdf else d.editor.toHtml().encode("utf-8")
            if len(data) > MAX_INPUT_BYTES:
                raise ValueError("草稿过大")
            atomic_write(DRAFT_DIR / (d.draft_id + suffix), data)
            info = {"type": suffix[1:], "name": d.name, "source": str(d.path or "")}
            if d.editor:
                info.update(paper=d.view.paper_type, landscape=d.view.landscape, margins=d.view.margins)
            atomic_write(DRAFT_DIR / (d.draft_id + ".json"), json.dumps(info, ensure_ascii=False).encode("utf-8"))
            d.pending = False
            self.refresh(d)
            return True
        except Exception:
            self.message("草稿保存失败，请手动保存", "clock")
            return False

    def clear_draft(self, d):
        for ext in (".json", ".pdf", ".html"):
            try:
                (DRAFT_DIR / (d.draft_id + ext)).unlink(missing_ok=True)
            except OSError:
                self.message("原文件已保存，旧草稿未能清理", "clock")

    def recover(self, manual=False):
        opened = {d.draft_id for d in self.documents}
        candidates = []
        for meta in DRAFT_DIR.glob("*.json"):
            if meta.stem in opened:
                continue
            try:
                if meta.stat().st_size > 65536:
                    continue
                info = json.loads(meta.read_text(encoding="utf-8"))
                if meta.name == "recovery.json":
                    file = Path(info["draft"])
                else:
                    if uuid.UUID(meta.stem).hex != meta.stem:
                        continue
                    file = meta.with_suffix("." + info["type"])
                if file.resolve().parent != DRAFT_DIR.resolve() or file.suffix not in (".txt", ".pdf", ".html"):
                    continue
                if file.is_file() and file.stat().st_size <= MAX_INPUT_BYTES:
                    candidates.append((meta, info, file))
            except (OSError, TypeError, ValueError, KeyError):
                continue
        if not candidates:
            if manual:
                QMessageBox.information(self, "恢复草稿", "没有其他可恢复的草稿。")
            return
        if QMessageBox.question(self, "恢复草稿", f"找到 {len(candidates)} 份本地草稿。现在打开吗？") != QMessageBox.StandardButton.Yes:
            return
        for meta, info, file in candidates:
            try:
                path = Path(info["source"]) if info.get("source") else None
                name = info.get("name") or (path.name if path else "未命名文档")
                if file.suffix == ".pdf":
                    d = self.open_pdf(file)
                    if d is None:
                        continue
                    d.name, d.path = name, path
                else:
                    d = Document(name, PaperView(), path)
                    if info.get("paper") in ("A4", "A5", "Letter"):
                        d.view.paper_type = info["paper"]
                        d.view.landscape = bool(info.get("landscape"))
                        x, y = info.get("margins", (31.8, 25.4))
                        d.view.margins = (max(5, min(45, float(x))), max(5, min(45, float(y))))
                        d.view.update_page()
                    data = file.read_text(encoding="utf-8")
                    if file.suffix == ".html":
                        d.editor.setHtml(data)
                    else:
                        d.editor.setPlainText(data)
                if meta.name != "recovery.json":
                    d.draft_id = meta.stem
                d.dirty = d.recovered = True
                self.attach(d)
                if meta.name == "recovery.json":
                    d.pending = True
                    if self.write_draft(d):
                        meta.unlink(missing_ok=True)
            except Exception:
                QMessageBox.warning(self, "恢复失败", "无法读取一份本地草稿，原草稿仍在。")

    def closeEvent(self, event):
        for doc in self.documents:
            if doc.pending and not self.write_draft(doc):
                QMessageBox.warning(self, "草稿保存失败", "请先手动保存未完成的文档。")
                event.ignore()
                return
        QApplication.instance().removeEventFilter(self)
        for doc in self.documents:
            if doc.pdf:
                doc.pdf.close()
        event.accept()


def main():
    app = QApplication(sys.argv)
    if sys.platform.startswith("linux"):
        app.setApplicationName("WenYe")
        app.setDesktopFileName("WenYe")
        app.setApplicationDisplayName(APP_NAME)
    else:
        app.setApplicationName(APP_NAME)
    light_theme(app)
    window = WenYe()
    for arg in sys.argv[1:]:
        path = Path(arg)
        if path.is_file():
            window.open_path(path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
