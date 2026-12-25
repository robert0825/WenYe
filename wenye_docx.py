"""Map basic Word paragraphs and character properties to the editor's text model."""
import base64
import io
import re
import zipfile
import xml.etree.ElementTree as ET

from PySide6.QtCore import Qt, QBuffer, QIODevice
from PySide6.QtGui import (QColor, QImage, QTextImageFormat, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextFormat,
                           QTextTable, QTextTableFormat, QTextLength)


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ET.register_namespace("w", W[1:-1])
ALIGN = {"left": Qt.AlignmentFlag.AlignLeft, "right": Qt.AlignmentFlag.AlignRight,
         "center": Qt.AlignmentFlag.AlignHCenter, "both": Qt.AlignmentFlag.AlignJustify}
VA = QTextCharFormat.VerticalAlignment
SCRIPT = {"superscript": VA.AlignSuperScript, "subscript": VA.AlignSubScript}
LINE = QTextBlockFormat.LineHeightTypes.ProportionalHeight.value


def table_format():
    fmt = QTextTableFormat()
    fmt.setBorder(1)
    fmt.setBorderCollapse(True)
    fmt.setBorderBrush(QColor("#4d5b71"))
    fmt.setCellPadding(6)
    fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
    return fmt


def value(node, tag, key="val", default=""):
    child = node.find(W + tag)
    return child.get(W + key, default) if child is not None else default


def read_run(node):
    fmt = QTextCharFormat()
    props = node.find(W + "rPr")
    if props is None:
        return fmt
    for tag, setter in [("b", lambda enabled: fmt.setFontWeight(QFont.Weight.Bold if enabled else QFont.Weight.Normal)),
                        ("i", fmt.setFontItalic), ("u", fmt.setFontUnderline), ("strike", fmt.setFontStrikeOut)]:
        if props.find(W + tag) is not None:
            setter(value(props, tag) not in ("0", "false", "off", "none"))
    font = value(props, "rFonts", "eastAsia") or value(props, "rFonts", "ascii")
    if font:
        fmt.setFontFamilies([font])
    size = value(props, "sz")
    if size.isdecimal() and 10 <= int(size) <= 288:
        fmt.setFontPointSize(int(size)/2)
    for color, setter in ((value(props, "color"), fmt.setForeground),
                          (value(props, "shd", "fill"), fmt.setBackground)):
        if re.fullmatch("[a-fA-F0-9]{6}", color):
            setter(QColor("#" + color))
    script = value(props, "vertAlign")
    if script in SCRIPT:
        fmt.setVerticalAlignment(SCRIPT[script])
    return fmt


REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
DRAW = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"


def image_format(image, width):
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf, "PNG"):
        raise ValueError("无法处理图片。")
    fmt = QTextImageFormat()
    fmt.setName("data:image/png;base64," + bytes(buf.data().toBase64()).decode("ascii"))
    fmt.setWidth(width)
    fmt.setHeight(width*image.height()/image.width())
    return fmt


def embedded_images(zf, root):
    result = {}
    rels = "word/_rels/document.xml.rels"
    if rels not in zf.namelist() or zf.getinfo(rels).file_size > 2000000:
        return result
    targets = {r.get("Id"): r.get("Target", "") for r in ET.fromstring(zf.read(rels))
               if r.get("TargetMode") != "External" and r.get("Type", "").endswith("/image")}
    remaining = 64000000
    for drawing in root.iter(W+"drawing"):
        blip = drawing.find(".//{%s}blip" % DRAW)
        if blip is None:
            continue
        target = targets.get(blip.get("{%s}embed" % REL), "")
        if not re.fullmatch(r"media/[^/\\]+\.(png|jpe?g|bmp)", target, re.I):
            continue
        info = zf.getinfo("word/" + target)
        remaining -= info.file_size
        if remaining < 0:
            raise ValueError("内嵌图片体积过大。")
        image = QImage.fromData(zf.read(info))
        if image.isNull():
            continue
        extent = drawing.find(".//{%s}extent" % WP)
        width = int(extent.get("cx", "0")) / 9525 if extent is not None else image.width()
        result[drawing] = image_format(image, min(800, max(10, width)))
    return result


def read_paragraph(node, cursor, pictures):
    fmt = QTextBlockFormat()
    props = node.find(W + "pPr")
    if props is not None:
        fmt.setAlignment(ALIGN.get(value(props, "jc"), Qt.AlignmentFlag.AlignLeft))
        level = value(props, "outlineLvl")
        if level in ("0", "1", "2"):
            fmt.setHeadingLevel(int(level)+1)
        height = value(props, "spacing", "line")
        if height.isdecimal() and value(props, "spacing", "lineRule", "auto") == "auto":
            fmt.setLineHeight(min(300, max(80, int(height)/2.4)), LINE)
        indent = value(props, "ind", "left")
        if indent.isdecimal():
            fmt.setIndent(min(9, round(int(indent)/600)))
        if props.find(W + "pageBreakBefore") is not None:
            fmt.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
    cursor.setBlockFormat(fmt)
    for run in node.iter(W + "r"):
        text = "".join((part.text or "") if part.tag == W+"t" else
                       "\t" if part.tag == W+"tab" else "\u2028" if part.tag in (W+"br", W+"cr") else ""
                       for part in run)
        if text:
            cursor.insertText(text, read_run(run))
        for drawing in run.findall(W+"drawing"):
            if drawing in pictures:
                cursor.insertImage(pictures[drawing])


def read_docx(path, view):
    with zipfile.ZipFile(path) as zf:
        info = zf.getinfo("word/document.xml")
        if info.file_size > 30 * 1024 * 1024:
            raise ValueError("文档主体过大，无法安全打开。")
        root = ET.fromstring(zf.read(info))
        pictures = embedded_images(zf, root)
    body = root.find(W + "body")
    if body is None:
        raise ValueError("文件中没有 Word 文档正文。")
    section = body.find(W + "sectPr")
    if section is not None:
        view.landscape = value(section, "pgSz", "orient") == "landscape"
        width = value(section, "pgSz", "h" if view.landscape else "w")
        if width.isdecimal():
            view.paper_type = min({"A4": 11906, "A5": 8391, "Letter": 12240}.items(),
                                  key=lambda item: abs(int(width)-item[1]))[0]
        left, top = value(section, "pgMar", "left"), value(section, "pgMar", "top")
        if left.isdecimal() and top.isdecimal():
            view.margins = tuple(max(5, min(45, round(int(v)*25.4/1440, 1))) for v in (left, top))
        view.update_page()
    doc = view.editor.document()
    cursor = QTextCursor(doc)
    cursor.beginEditBlock()
    after_text = False
    for node in body:
        if node.tag == W+"p":
            if after_text:
                cursor.insertBlock()
            read_paragraph(node, cursor, pictures)
            after_text = True
        elif node.tag == W+"tbl":
            rows = [r.findall(W+"tc") for r in node.findall(W+"tr")]
            cols = max(map(len, rows), default=0)
            if not cols:
                continue
            if len(rows)*cols > 10000:
                raise ValueError("表格过大。")
            table = cursor.insertTable(len(rows), cols, table_format())
            for i, row in enumerate(rows):
                for j, cell in enumerate(row):
                    cell_cursor = table.cellAt(i, j).firstCursorPosition()
                    for n, p in enumerate(cell.iter(W+"p")):
                        if n:
                            cell_cursor.insertBlock()
                        read_paragraph(p, cell_cursor, pictures)
            cursor.setPosition(table.lastPosition()+1)
            after_text = False
    cursor.endEditBlock()
    doc.clearUndoRedoStacks()
    view.editor.moveCursor(QTextCursor.MoveOperation.Start)


def element(parent, tag, **values):
    return ET.SubElement(parent, W+tag, {W+k: str(v) for k, v in values.items()})


def write_image(run, fmt, images):
    if not fmt.name().startswith("data:image/png;base64,"):
        raise ValueError("请通过「插入图片」添加本地图片，再保存为 DOCX。")
    images.append(base64.b64decode(fmt.name().split(",", 1)[1], validate=True))
    n = len(images)
    x, y = round(fmt.width()*9525), round(fmt.height()*9525)
    run.append(ET.fromstring(f"""
    <w:drawing xmlns:w="{W[1:-1]}" xmlns:a="{DRAW}" xmlns:wp="{WP}" xmlns:r="{REL}" xmlns:pic="{PIC}">
      <wp:inline><wp:extent cx="{x}" cy="{y}"/><wp:docPr id="{n}" name="Image {n}"/>
        <a:graphic><a:graphicData uri="{PIC}"><pic:pic>
          <pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}.png"/><pic:cNvPicPr/></pic:nvPicPr>
          <pic:blipFill><a:blip r:embed="im{n}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
          <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{x}" cy="{y}"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
        </pic:pic></a:graphicData></a:graphic>
      </wp:inline>
    </w:drawing>"""))


def paragraph(parent, block, images):
    p = element(parent, "p")
    props = element(p, "pPr")
    bf = block.blockFormat()
    if bf.pageBreakPolicy() & QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore:
        element(props, "pageBreakBefore")
    if bf.lineHeightType() == LINE:
        element(props, "spacing", line=round(bf.lineHeight()*2.4), lineRule="auto")
    if bf.indent():
        element(props, "ind", left=bf.indent()*600)
    for key, flag in ALIGN.items():
        if bf.alignment() & flag:
            element(props, "jc", val=key)
            break
    if bf.headingLevel():
        element(props, "outlineLvl", val=bf.headingLevel()-1)
    if block.textList():
        text = block.textList().itemText(block)
        element(element(p, "r"), "t").text = text + "\u00a0"
    it = block.begin()
    while not it.atEnd():
        fragment = it.fragment()
        it += 1
        fmt = fragment.charFormat()
        if fmt.isImageFormat():
            write_image(element(p, 'r'), fmt.toImageFormat(), images)
            continue
        run = element(p, "r")
        props = element(run, "rPr")
        family = (fmt.fontFamilies() or ["宋体"])[0]
        element(props, "rFonts", ascii=family, hAnsi=family, eastAsia=family)
        for tag, enabled in (("b", fmt.fontWeight() >= QFont.Weight.Bold),
                             ("i", fmt.fontItalic()), ("strike", fmt.fontStrikeOut())):
            if enabled:
                element(props, tag)
        if fmt.foreground().style() != Qt.BrushStyle.NoBrush:
            element(props, "color", val=fmt.foreground().color().name()[1:])
        element(props, "sz", val=round((fmt.fontPointSize() or 12)*2))
        if fmt.fontUnderline():
            element(props, "u", val="single")
        if fmt.background().style() != Qt.BrushStyle.NoBrush:
            element(props, "shd", fill=fmt.background().color().name()[1:])
        for script, mode in SCRIPT.items():
            if fmt.verticalAlignment() == mode:
                element(props, "vertAlign", val=script)
        for part in re.split(r"([\t\u2028])", fragment.text()):
            if part in ("\t", "\u2028"):
                element(run, "tab" if part == "\t" else "br")
            elif part:
                t = element(run, "t")
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t.text = part


def write_frame(parent, frame, images):
    it = frame.begin()
    while not it.atEnd():
        child = it.currentFrame()
        if isinstance(child, QTextTable):
            tbl = element(parent, "tbl")
            props = element(tbl, "tblPr")
            element(props, "tblW", w=5000, type="pct")
            edges = element(props, "tblBorders")
            for key in ("top", "left", "bottom", "right", "insideH", "insideV"):
                element(edges, key, val="single", sz=4, color="4D5B71")
            grid = element(tbl, "tblGrid")
            for _ in range(child.columns()):
                element(grid, "gridCol", w=8300//child.columns())
            for i in range(child.rows()):
                tr = element(tbl, "tr")
                for j in range(child.columns()):
                    write_frame(element(tr, "tc"), child.cellAt(i, j), images)
        elif child:
            write_frame(parent, child, images)
        elif it.currentBlock().isValid():
            paragraph(parent, it.currentBlock(), images)
        it += 1


def write_docx(view):
    root = ET.Element(W + "document")
    body = element(root, "body")
    images = []
    write_frame(body, view.editor.document().rootFrame(), images)
    section = element(body, "sectPr")
    w, h = {"A4": (11906, 16838), "A5": (8391, 11906), "Letter": (12240, 15840)}[view.paper_type]
    if view.landscape:
        element(section, "pgSz", w=h, h=w, orient="landscape")
    else:
        element(section, "pgSz", w=w, h=h)
    x, y = (round(m * 1440 / 25.4) for m in view.margins)
    element(section, "pgMar", top=y, bottom=y, left=x, right=x, header=720, footer=720, gutter=0)
    document = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    types = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="png" ContentType="image/png"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
             '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    with io.BytesIO() as stream:
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", types)
            zf.writestr("_rels/.rels", rels)
            zf.writestr("word/document.xml", document)
            if images:
                links = ET.Element("Relationships", xmlns="http://schemas.openxmlformats.org/package/2006/relationships")
                for i, data in enumerate(images, 1):
                    name = f"media/image{i}.png"
                    ET.SubElement(links, "Relationship", Id=f"im{i}", Type=REL+"/image", Target=name)
                    zf.writestr("word/"+name, data)
                zf.writestr("word/_rels/document.xml.rels", ET.tostring(links))
        stream.seek(0)
        return stream.read()
