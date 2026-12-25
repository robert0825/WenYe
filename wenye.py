"""WenYe: a small, local-first Windows document editor MVP."""
from __future__ import annotations

import hashlib
import base64
import json
import os
import shutil
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    import fitz
except ImportError:
    fitz = None

APP_NAME = "文页"
APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "WenYe"
DRAFT_DIR = APP_DIR / "Drafts"
MAX_INPUT_BYTES = 200 * 1024 * 1024
NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", NS)

TEMPLATES = {
    "空白文档": "",
    "简历": "个人简历\n\n姓名：\n电话：\n邮箱：\n\n教育经历\n\n工作经历\n\n技能特长\n",
    "报告": "报告标题\n\n一、摘要\n\n二、背景\n\n三、内容\n\n四、结论\n",
    "信件": "称呼：\n\n您好！\n\n\n此致\n敬礼\n\n署名：\n日期：\n",
}


def atomic_write(path: Path, data: bytes) -> None:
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


def docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        info = zf.getinfo("word/document.xml")
        if info.file_size > 30 * 1024 * 1024:
            raise ValueError("文档主体过大，无法安全打开。")
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    body = root.find(f"{{{NS}}}body")
    if body is None:
        return ""
    paragraphs = []
    for paragraph in body.iter(f"{{{NS}}}p"):
        paragraphs.append("".join(t.text or "" for t in paragraph.iter(f"{{{NS}}}t")))
    return "\n".join(paragraphs)


def make_docx(text: str) -> bytes:
    paragraphs = []
    for line in text.splitlines() or [""]:
        paragraphs.append("<w:p><w:r><w:t xml:space=\"preserve\">" +
                          xml_escape(line) + "</w:t></w:r></w:p>")
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<w:document xmlns:w="{NS}"><w:body>{"".join(paragraphs)}'
                '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
                '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
                'w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
                '</w:sectPr></w:body></w:document>')
    content_types = ('<?xml version="1.0" encoding="UTF-8"?>'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    out = tempfile.SpooledTemporaryFile()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document)
    out.seek(0)
    return out.read()


def xml_escape(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


class WenYe(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1100x760")
        self.minsize(760, 520)
        self.path: Path | None = None
        self.docx_warning = False
        self.pdf_doc = None
        self.pdf_path: Path | None = None
        self.pdf_password: str | None = None
        self.pdf_ui = None
        self.pdf_page = 0
        self.pdf_scale = 1.0
        self.pdf_image = None
        self.pdf_blocks: list[tuple[str, tuple]] = []
        self.dirty = False
        self._load_recovery()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(1500, self._autosave)

    def _build(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="新建", command=self.new_document)
        file_menu.add_command(label="打开…", command=self.open_file)
        file_menu.add_command(label="保存", command=self.save)
        file_menu.add_command(label="导出 PDF…", command=self.export_pdf)
        file_menu.add_separator()
        file_menu.add_command(label="打印…", command=self.print_file)
        menu.add_cascade(label="文件", menu=file_menu)
        template_menu = tk.Menu(menu, tearoff=False)
        for name in TEMPLATES:
            template_menu.add_command(label=name, command=lambda n=name: self.use_template(n))
        menu.add_cascade(label="模板", menu=template_menu)
        self.config(menu=menu)
        self.bind_all("<Control-s>", lambda _e: self.save())
        self.bind_all("<Control-o>", lambda _e: self.open_file())

        self.configure(background="#e5eae6")
        quick = tk.Frame(self, bg="#e8eeeb", height=38)
        quick.pack(fill="x")
        quick.pack_propagate(False)
        tk.Button(quick, text="☰ 文件", command=self.open_file, bg="#e8eeeb", relief="flat",
                  padx=12, font=("Microsoft YaHei UI", 9)).pack(side="left", fill="y")
        for label, command in (("新建", self.new_document), ("打开", self.open_file),
                               ("保存", self.save), ("↶", lambda: self.editor.event_generate("<<Undo>>")),
                               ("↷", lambda: self.editor.event_generate("<<Redo>>")),
                               ("打印", self.print_file)):
            tk.Button(quick, text=label, command=command, bg="#e8eeeb", relief="flat",
                      padx=8, font=("Microsoft YaHei UI", 9)).pack(side="left", fill="y")
        tk.Label(quick, text="文页", bg="#e8eeeb", fg="#24352f",
                 font=("Microsoft YaHei UI", 12, "bold")).pack(side="left", padx=26)
        tk.Label(quick, text="本地文档", bg="#e8eeeb", fg="#60736b",
                 font=("Microsoft YaHei UI", 9)).pack(side="right", padx=16)

        self.tab_row = tk.Frame(self, bg="#e8eeeb", height=34)
        self.tab_row.pack(fill="x")
        self.ribbon_host = tk.Frame(self, bg="#f5f7f5", height=104,
                                    highlightbackground="#cdd5d0", highlightthickness=1)
        self.ribbon_host.pack(fill="x")
        tabs = ("开始", "插入", "页面布局", "引用", "审阅", "视图", "工具")
        self.ribbon_tabs = {}
        for tab in tabs:
            button = tk.Button(self.tab_row, text=tab, command=lambda t=tab: self._show_ribbon_tab(t),
                               bg="#e8eeeb", activebackground="#e8eeeb", relief="flat",
                               padx=15, pady=6, font=("Microsoft YaHei UI", 9))
            button.pack(side="left")
            self.ribbon_tabs[tab] = button
        self._show_ribbon_tab("开始")

        self.body = tk.Frame(self, bg="#e5eae6")
        self.body.pack(fill="both", expand=True)
        self.page_frame = tk.Frame(self.body, bg="white", width=770, height=1050,
                                   highlightbackground="#ccd2ce", highlightthickness=1)
        self.page_frame.pack(anchor="n", pady=24)
        self.page_frame.pack_propagate(False)
        self.editor = tk.Text(self.page_frame, wrap="word", undo=True, font=("Microsoft YaHei UI", 11),
                              padx=0, pady=0, borderwidth=0, bg="white", relief="flat",
                              insertbackground="#20352d", selectbackground="#b8d7ca")
        self.editor.pack(fill="both", expand=True, padx=78, pady=74)
        scroll = ttk.Scrollbar(self.body, command=self.editor.yview)
        self.editor_scroll = scroll
        scroll.pack(side="right", fill="y")
        self.editor.configure(yscrollcommand=scroll.set)
        self.editor.bind("<<Modified>>", self._on_modified)
        self.status = tk.Label(self, text="第 1 页    字数 0    就绪 · 文件保存在本地",
                               anchor="w", bg="#eef1ef", fg="#52615a", padx=12, pady=5,
                               font=("Microsoft YaHei UI", 8))
        self.status.pack(fill="x", side="bottom")
        self._recover_offer()

    def _show_ribbon_tab(self, tab):
        for name, button in self.ribbon_tabs.items():
            button.configure(fg="#16775b" if name == tab else "#26332e",
                             font=("Microsoft YaHei UI", 9, "bold" if name == tab else "normal"))
        for child in self.ribbon_host.winfo_children():
            child.destroy()
        if tab == "开始":
            self._start_ribbon()
        elif tab == "插入":
            self._ribbon_button("插入", "图片", self.add_image_placeholder)
            self._ribbon_button("插入", "表格", self.insert_table)
            self._ribbon_button("插入", "模板", lambda: self.use_template("空白文档"))
        elif tab == "页面布局":
            self._ribbon_button("页面", "纸张大小", self.page_setup)
            self._ribbon_button("页面", "页边距", self.page_setup)
            self._ribbon_button("页面", "方向", self.page_setup)
        elif tab == "引用":
            self._ribbon_button("引用", "目录", lambda: self._not_ready("目录"))
            self._ribbon_button("引用", "脚注", lambda: self._not_ready("脚注"))
        elif tab == "审阅":
            self._ribbon_button("审阅", "批注", lambda: self._not_ready("批注"))
            self._ribbon_button("审阅", "字数统计", self.word_count)
        elif tab == "视图":
            self._ribbon_button("视图", "页面视图", lambda: self._not_ready("页面视图"))
            self._ribbon_button("视图", "缩放 +", lambda: self._zoom(1))
            self._ribbon_button("视图", "缩放 −", lambda: self._zoom(-1))
        else:
            self._ribbon_button("工具", "查找", self.find_text)
            self._ribbon_button("工具", "导出 PDF", self.export_pdf)

    def _group(self, label):
        box = tk.Frame(self.ribbon_host, bg="#f5f7f5", padx=9, pady=5)
        box.pack(side="left", fill="y")
        tk.Label(box, text=label, bg="#f5f7f5", fg="#77837e",
                 font=("Microsoft YaHei UI", 8)).pack(side="bottom")
        return box

    def _start_ribbon(self):
        clipboard = self._group("剪贴板")
        self._rb_button(clipboard, "粘贴", lambda: self.editor.event_generate("<<Paste>>"), big=True)
        self._rb_button(clipboard, "复制", lambda: self.editor.event_generate("<<Copy>>"))
        self._rb_button(clipboard, "剪切", lambda: self.editor.event_generate("<<Cut>>"))

        font = self._group("字体")
        row = tk.Frame(font, bg="#f5f7f5")
        row.pack(anchor="w")
        self.font_name = ttk.Combobox(row, values=("Microsoft YaHei UI", "微软雅黑", "宋体", "黑体", "Arial"),
                                      width=19, state="readonly")
        self.font_name.set("Microsoft YaHei UI")
        self.font_name.pack(side="left", padx=(0, 4))
        self.font_name.bind("<<ComboboxSelected>>", lambda _e: self._apply_font())
        self.font_size = ttk.Combobox(row, values=("9", "10", "11", "12", "14", "16", "18", "20", "24", "36"),
                                      width=4, state="readonly")
        self.font_size.set("11")
        self.font_size.pack(side="left")
        self.font_size.bind("<<ComboboxSelected>>", lambda _e: self._apply_font())
        row2 = tk.Frame(font, bg="#f5f7f5")
        row2.pack(anchor="w", pady=(5, 0))
        self._rb_button(row2, "加粗", lambda: self._toggle_style("bold"))
        self._rb_button(row2, "斜体", lambda: self._toggle_style("italic"))
        self._rb_button(row2, "下划线", lambda: self._toggle_style("underline"))
        self._rb_button(row2, "颜色", lambda: self._not_ready("字体颜色"))

        paragraph = self._group("段落")
        row3 = tk.Frame(paragraph, bg="#f5f7f5")
        row3.pack(anchor="w")
        for label, value in (("左对齐", "left"), ("居中", "center"),
                             ("右对齐", "right"), ("两端", "justify")):
            self._rb_button(row3, label, lambda v=value: self._align(v))
        row4 = tk.Frame(paragraph, bg="#f5f7f5")
        row4.pack(anchor="w", pady=(5, 0))
        self._rb_button(row4, "项目符号", lambda: self._insert_prefix("• "))
        self._rb_button(row4, "编号", lambda: self._insert_prefix("1. "))
        self._rb_button(row4, "行距", lambda: self._not_ready("行距"))

        styles = self._group("样式")
        for label, size in (("正文", 11), ("标题 1", 22), ("标题 2", 16), ("标题 3", 13)):
            self._rb_button(styles, label, lambda s=size: self._apply_font(size=s), big=True)

        edit = self._group("编辑")
        self._rb_button(edit, "查找", self.find_text, big=True)
        self._rb_button(edit, "替换", self.replace_text)

    def _rb_button(self, parent, label, command, big=False):
        tk.Button(parent, text=label, command=command, bg="#f5f7f5", activebackground="#e1eae5",
                  relief="flat", padx=7, pady=4, font=("Microsoft YaHei UI", 9 if not big else 10)).pack(side="left")

    def _ribbon_button(self, group, label, command):
        box = self._group(group)
        self._rb_button(box, label, command, big=True)

    def _selection(self):
        try:
            return self.editor.index("sel.first"), self.editor.index("sel.last")
        except tk.TclError:
            messagebox.showinfo("选择文字", "请先选中要设置的文字。")
            return None

    def _apply_font(self, size=None):
        selected = self._selection()
        if not selected:
            return
        start, end = selected
        family = self.font_name.get() if hasattr(self, "font_name") else "Microsoft YaHei UI"
        point = int(size or (self.font_size.get() if hasattr(self, "font_size") else 11))
        tag = f"font_{family}_{point}".replace(" ", "_")
        self.editor.tag_configure(tag, font=(family, point))
        self.editor.tag_add(tag, start, end)
        self.dirty = True
        self._set_title()

    def _toggle_style(self, style):
        selected = self._selection()
        if not selected:
            return
        start, end = selected
        tag = "style_" + style
        if style == "underline":
            self.editor.tag_configure(tag, underline=True)
        else:
            self.editor.tag_configure(tag, font=("Microsoft YaHei UI", 11, style))
        if tag in self.editor.tag_names(start):
            self.editor.tag_remove(tag, start, end)
        else:
            self.editor.tag_add(tag, start, end)
        self.dirty = True
        self._set_title()

    def _align(self, value):
        start = self.editor.index("insert linestart")
        end = self.editor.index("insert lineend +1c")
        tag = f"align_{value}"
        self.editor.tag_configure(tag, justify=value)
        self.editor.tag_add(tag, start, end)
        self.dirty = True
        self._set_title()

    def _insert_prefix(self, prefix):
        self.editor.insert("insert linestart", prefix)

    def find_text(self):
        value = simpledialog.askstring("查找", "查找内容：", parent=self)
        if value:
            start = self.editor.search(value, "insert", stopindex="end", nocase=True)
            if not start:
                start = self.editor.search(value, "1.0", stopindex="insert", nocase=True)
            if start:
                end = f"{start}+{len(value)}c"
                self.editor.tag_remove("sel", "1.0", "end")
                self.editor.tag_add("sel", start, end)
                self.editor.see(start)
                self.editor.mark_set("insert", end)
            else:
                messagebox.showinfo("查找", "没有找到匹配内容。")

    def replace_text(self):
        old = simpledialog.askstring("替换", "查找内容：", parent=self)
        if not old:
            return
        new = simpledialog.askstring("替换", "替换为：", parent=self)
        if new is None:
            return
        count = 0
        pos = "1.0"
        while True:
            hit = self.editor.search(old, pos, stopindex="end", nocase=False)
            if not hit:
                break
            end = f"{hit}+{len(old)}c"
            self.editor.delete(hit, end)
            self.editor.insert(hit, new)
            pos = f"{hit}+{max(1, len(new))}c"
            count += 1
        self.status.config(text=f"已替换 {count} 处")

    def insert_table(self):
        rows = simpledialog.askinteger("插入表格", "行数：", minvalue=1, maxvalue=30, parent=self)
        cols = simpledialog.askinteger("插入表格", "列数：", minvalue=1, maxvalue=12, parent=self) if rows else None
        if rows and cols:
            self.editor.insert("insert", "\n".join("\t".join([" "] * cols) for _ in range(rows)))

    def add_image_placeholder(self):
        messagebox.showinfo("插入图片", "图片插入到文档的功能将在后续版本加入。PDF 中可使用 PDF 工具栏的“加图片”。")

    def page_setup(self):
        messagebox.showinfo("页面布局", "页面设置控件将在后续版本加入。")

    def word_count(self):
        text = self.editor.get("1.0", "end-1c")
        messagebox.showinfo("字数统计", f"字符数：{len(text)}\n非空白字符：{sum(not c.isspace() for c in text)}")

    def _zoom(self, direction):
        current = self.editor.cget("font")
        font = tkfont.Font(font=current)
        font.configure(size=max(8, min(28, font.cget("size") + direction)))
        self.editor.configure(font=font)

    def _not_ready(self, feature):
        messagebox.showinfo(feature, f"“{feature}”功能将在后续版本加入。")

    def _on_modified(self, _event=None):
        if self.editor.edit_modified():
            self.dirty = True
            self.editor.edit_modified(False)
            self._set_title()

    def _set_title(self):
        name = self.path.name if self.path else "未命名文档"
        self.title(f"{name}{' •' if self.dirty else ''} - {APP_NAME}")

    def new_document(self):
        self._show_editor()
        self._detach_pdf()
        self.path = None
        self.docx_warning = False
        self.editor.configure(state="normal")
        self.editor.delete("1.0", "end")
        self.dirty = False
        self._set_title()

    def use_template(self, name):
        self.new_document()
        self.editor.insert("1.0", TEMPLATES[name])
        self.dirty = True
        self._set_title()

    def open_file(self):
        filename = filedialog.askopenfilename(title="打开文件", filetypes=[
            ("文档和 PDF", "*.docx *.doc *.txt *.pdf"), ("所有文件", "*.*")])
        if filename:
            self.open_path(Path(filename))

    def open_path(self, path: Path):
        try:
            if path.stat().st_size > MAX_INPUT_BYTES:
                raise ValueError("文件超过 200 MB，暂不打开。")
            if path.suffix.lower() == ".pdf":
                if fitz is None:
                    raise RuntimeError("PDF 组件不可用。")
                self._open_pdf(path)
                return
            if path.suffix.lower() == ".doc":
                raise ValueError("旧版 .doc 需要 Microsoft Word 或 WPS 的转换组件；当前 MVP 暂不支持直接编辑此格式。")
            if path.suffix.lower() == ".docx":
                data = docx_text(path)
                self.docx_warning = True
            else:
                data = path.read_text(encoding="utf-8-sig")
            self._show_editor()
            self._detach_pdf()
            self.path = path
            self.editor.configure(state="normal")
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", data)
            self.dirty = False
            self._set_title()
            self.status.config(text=f"已打开：{path}")
        except Exception as e:
            messagebox.showerror("无法打开文件", str(e))

    def save(self):
        if self.pdf_doc is not None:
            return self._save_pdf()
        if self.path is None:
            return self.save_as()
        try:
            text = self.editor.get("1.0", "end-1c")
            if self.docx_warning and self.path.suffix.lower() == ".docx":
                proceed = messagebox.askyesno(
                    "简化 DOCX 保存",
                    "当前版本会把 DOCX 主体重建为纯文字段落，原有字体排版、图片、表格和页眉页脚可能丢失。\n\n仍要覆盖原文件吗？",
                    icon="warning")
                if not proceed:
                    return False
            data = make_docx(text) if self.path.suffix.lower() == ".docx" else text.encode("utf-8")
            atomic_write(self.path, data)
            self.docx_warning = False
            self.dirty = False
            self._set_title()
            self._clear_recovery()
            self.status.config(text=f"已保存：{self.path}")
            return True
        except Exception as e:
            messagebox.showerror("保存失败", str(e))
            return False

    def save_as(self):
        filename = filedialog.asksaveasfilename(title="另存为", defaultextension=".docx",
            filetypes=[("Word 文档", "*.docx"), ("文本文件", "*.txt")])
        if not filename:
            return False
        self.path = Path(filename)
        return self.save()

    def _open_pdf(self, path: Path, from_recovery=False):
        doc = fitz.open(path)
        password = None
        if doc.needs_pass:
            password = simpledialog.askstring("PDF 密码", "输入密码（仅用于本次打开）：", show="•", parent=self)
            if password is None or not doc.authenticate(password):
                doc.close()
                raise ValueError("密码错误或已取消。")
        if not len(doc):
            doc.close()
            raise ValueError("PDF 没有页面。")
        self._detach_pdf()
        self.pdf_doc = doc
        self.pdf_password = password
        self.pdf_path = path
        self.path = path
        self.pdf_page = 0
        self._show_pdf_page()
        self.status.config(text=f"PDF 第 1/{len(doc)} 页 · 可选中左侧文字块后点“替换选中文字”")

    def _show_pdf_page(self):
        if self.pdf_doc is None:
            return
        page = self.pdf_doc[self.pdf_page]
        pix = page.get_pixmap(matrix=fitz.Matrix(self.pdf_scale, self.pdf_scale), alpha=False)
        png = pix.tobytes("png")
        self.pdf_image = tk.PhotoImage(data=base64.b64encode(png))
        im_width, im_height = pix.width, pix.height
        if self.pdf_ui is not None:
            self.pdf_ui.destroy()
        self.editor.pack_forget()
        self.page_frame.pack_forget()
        self.editor_scroll.pack_forget()
        self.pdf_ui = ttk.Frame(self.body)
        self.pdf_ui.pack(fill="both", expand=True)
        self.pdf_list_panel = ttk.Frame(self.pdf_ui, width=340)
        self.pdf_list_panel.pack(side="left", fill="y")
        actions = ttk.Frame(self.pdf_list_panel)
        actions.pack(fill="x")
        ttk.Button(actions, text="上一页", command=lambda: self._page(-1)).pack(side="left")
        ttk.Button(actions, text="下一页", command=lambda: self._page(1)).pack(side="left")
        ttk.Button(actions, text="替换选中文字", command=self.replace_pdf_text).pack(side="left")
        ttk.Button(actions, text="加图片", command=self.add_pdf_image).pack(side="left")
        self.pdf_list = tk.Listbox(self.pdf_list_panel, font=("Microsoft YaHei UI", 10), width=44)
        self.pdf_list.pack(fill="both", expand=True)
        self.pdf_blocks = []
        for block in page.get_text("blocks"):
            value = " ".join(str(block[4]).split())
            if value:
                self.pdf_blocks.append((value, tuple(block[:4])))
                self.pdf_list.insert("end", value[:160])
        canvas_wrap = ttk.Frame(self.pdf_ui)
        canvas_wrap.pack(side="left", fill="both", expand=True)
        self.pdf_canvas = tk.Canvas(canvas_wrap, background="#777777", highlightthickness=0)
        sx = ttk.Scrollbar(canvas_wrap, orient="horizontal", command=self.pdf_canvas.xview)
        sy = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.pdf_canvas.yview)
        self.pdf_canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.pdf_canvas.pack(fill="both", expand=True)
        self.pdf_canvas.create_image(0, 0, image=self.pdf_image, anchor="nw")
        self.pdf_canvas.configure(scrollregion=(0, 0, im_width, im_height))

    def _page(self, delta):
        if self.pdf_doc is not None:
            self.pdf_page = max(0, min(len(self.pdf_doc) - 1, self.pdf_page + delta))
            self._show_pdf_page()
            self.status.config(text=f"PDF 第 {self.pdf_page + 1}/{len(self.pdf_doc)} 页")

    def replace_pdf_text(self):
        selected = self.pdf_list.curselection()
        if not selected:
            messagebox.showinfo("选择文字", "请先在左侧选择一个文字块。")
            return
        old, rect = self.pdf_blocks[selected[0]]
        new = simpledialog.askstring("替换 PDF 文字", "输入替换内容：", initialvalue=old, parent=self)
        if new is None:
            return
        page = self.pdf_doc[self.pdf_page]
        page.add_redact_annot(fitz.Rect(rect), fill=(1, 1, 1))
        page.apply_redactions(images=0)
        box = fitz.Rect(rect)
        remaining = page.insert_textbox(box, new, fontsize=max(6, min(12, box.height * .75)),
                                        fontname="helv", color=(0, 0, 0), overlay=True)
        if remaining < 0:
            messagebox.showwarning("文字较长", "替换文字超出原文字块区域，部分内容可能未显示。")
        self.dirty = True
        self._show_pdf_page()
        self._set_title()

    def add_pdf_image(self):
        filename = filedialog.askopenfilename(title="选择图片", filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp")])
        if not filename:
            return
        page = self.pdf_doc[self.pdf_page]
        rect = page.rect
        w, h = min(rect.width * .4, 240), min(rect.height * .3, 180)
        page.insert_image(fitz.Rect(40, 40, 40 + w, 40 + h), filename=filename, overlay=True)
        self.dirty = True
        self._show_pdf_page()
        self._set_title()

    def _save_pdf(self):
        try:
            target = self.pdf_path
            if target is None:
                return False
            temp = target.with_name("." + target.name + ".wenye-tmp.pdf")
            if temp.exists():
                temp.unlink()
            if temp.exists():
                temp.unlink()
            save_options = {"garbage": 3, "deflate": True}
            if self.pdf_password:
                save_options.update(encryption=fitz.PDF_ENCRYPT_AES_256,
                                    user_pw=self.pdf_password, owner_pw=self.pdf_password)
            self.pdf_doc.save(temp, **save_options)
            self.pdf_doc.close()
            os.replace(temp, target)
            self.pdf_doc = fitz.open(target)
            self.dirty = False
            self._clear_recovery()
            self._set_title()
            self.status.config(text=f"PDF 已保存：{target}")
            self._show_pdf_page()
            return True
        except Exception as e:
            messagebox.showerror("PDF 保存失败", str(e))
            return False

    def export_pdf(self):
        if self.pdf_doc is not None:
            return self.save()
        filename = filedialog.asksaveasfilename(title="导出 PDF", defaultextension=".pdf",
                                                filetypes=[("PDF 文件", "*.pdf")])
        if not filename:
            return
        try:
            doc = fitz.open()
            page = doc.new_page(width=595, height=842)
            text = self.editor.get("1.0", "end-1c")
            page.insert_textbox(fitz.Rect(50, 50, 545, 790), text, fontsize=11,
                                fontname="china-s", lineheight=1.35)
            doc.save(filename, garbage=3, deflate=True)
            doc.close()
            self.status.config(text=f"已导出：{filename}")
        except Exception as e:
            messagebox.showerror("导出失败", str(e))

    def print_file(self):
        target = self.pdf_path if self.pdf_doc is not None else self.path
        if target is None:
            messagebox.showinfo("打印", "请先保存文档，再使用系统打印功能。")
            return
        if self.dirty and not self.save():
            return
        try:
            os.startfile(str(target), "print")
        except Exception as e:
            messagebox.showerror("打印失败", f"无法调用系统打印程序：{e}")

    def _draft_key(self):
        return hashlib.sha256(str(self.path or "untitled").encode("utf-8")).hexdigest()[:24]

    def _autosave(self):
        try:
            if self.dirty:
                DRAFT_DIR.mkdir(parents=True, exist_ok=True)
                key = self._draft_key()
                if self.pdf_doc is not None:
                    draft_pdf = DRAFT_DIR / f"{key}.pdf"
                    temp = DRAFT_DIR / f".{key}.tmp.pdf"
                    if temp.exists():
                        temp.unlink()
                    save_options = {"garbage": 3, "deflate": True}
                    if self.pdf_password:
                        save_options.update(encryption=fitz.PDF_ENCRYPT_AES_256,
                                            user_pw=self.pdf_password, owner_pw=self.pdf_password)
                    self.pdf_doc.save(temp, **save_options)
                    os.replace(temp, draft_pdf)
                    state = {"type": "pdf", "source": str(self.path) if self.path else "", "draft": str(draft_pdf)}
                else:
                    draft_txt = DRAFT_DIR / f"{key}.txt"
                    atomic_write(draft_txt, self.editor.get("1.0", "end-1c").encode("utf-8"))
                    state = {"type": "text", "source": str(self.path) if self.path else "", "draft": str(draft_txt)}
                atomic_write(DRAFT_DIR / "recovery.json", json.dumps(state, ensure_ascii=False).encode("utf-8"))
                self.recovery = state
        except Exception:
            pass
        self.after(1500, self._autosave)

    def _load_recovery(self):
        self.recovery = None
        try:
            state_file = DRAFT_DIR / "recovery.json"
            if state_file.exists():
                state = json.loads(state_file.read_text(encoding="utf-8"))
                draft = Path(state["draft"])
                if draft.is_file() and draft.stat().st_size <= MAX_INPUT_BYTES:
                    self.recovery = state
        except Exception:
            self.recovery = None

    def _recover_offer(self):
        if not self.recovery:
            return
        source = self.recovery.get("source") or "未命名文档"
        if messagebox.askyesno("恢复草稿", f"发现上次未保存的草稿：\n{source}\n\n是否恢复？"):
            try:
                draft = Path(self.recovery["draft"])
                if self.recovery["type"] == "pdf":
                    self._open_pdf(draft, True)
                    self.pdf_path = Path(source) if source else None
                    self.path = self.pdf_path
                else:
                    self.path = Path(source) if source else None
                    self.editor.insert("1.0", draft.read_text(encoding="utf-8"))
                    self.dirty = True
                    self._set_title()
            except Exception as e:
                messagebox.showerror("恢复失败", str(e))

    def _clear_recovery(self):
        try:
            if self.recovery:
                Path(self.recovery.get("draft", "")).unlink(missing_ok=True)
            (DRAFT_DIR / "recovery.json").unlink(missing_ok=True)
            self.recovery = None
        except OSError:
            pass

    def _close(self):
        self._autosave()
        if self.pdf_doc is not None:
            self.pdf_doc.close()
        self.pdf_password = None
        self.destroy()

    def _show_editor(self):
        if self.pdf_ui is not None:
            self.pdf_ui.destroy()
            self.pdf_ui = None
        self.page_frame.pack(anchor="n", pady=24)
        self.editor.pack(fill="both", expand=True, padx=78, pady=74)
        self.editor_scroll.pack(side="right", fill="y")

    def _detach_pdf(self):
        if self.pdf_doc is not None:
            self.pdf_doc.close()
        self.pdf_doc = None
        self.pdf_path = None
        self.pdf_password = None


if __name__ == "__main__":
    WenYe().mainloop()
