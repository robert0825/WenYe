"""Export WenYe artwork, platform icons and the blank-document preview."""
import os
import struct
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QBuffer, QIODevice, QByteArray, Qt
from PySide6.QtGui import QFontDatabase, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication
from wenye_qt import WenYe, light_theme, icon
from wenye_brand import artwork


BRAND = Path(__file__).resolve().parent / "branding"


def write_brand():
    BRAND.mkdir(exist_ok=True)
    for name, lockup, dark in (("WenYe", False, False), ("WenYe-horizontal", True, False),
                               ("WenYe-horizontal-dark", True, True)):
        svg = artwork(lockup, dark)
        (BRAND / (name+".svg")).write_text(svg, encoding="utf-8")
        renderer = QSvgRenderer(QByteArray(svg.encode()))
        for height in ((320, 640) if lockup else (256, 512, 1024)):
            width = round(height * renderer.viewBoxF().width()/renderer.viewBoxF().height())
            image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            renderer.render(painter)
            painter.end()
            image.save(str(BRAND / f"{name}-{height}.png"))


def write_icon():
    sizes = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
    data = bytearray()
    directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    for side in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        icon("logo").pixmap(side, side).save(buffer, "PNG")
        blob = bytes(buffer.data())
        directory.extend(struct.pack("<BBBBHHII", side % 256, side % 256, 0, 0, 1, 32, len(blob),
                                     6 + 16 * len(sizes) + len(data)))
        data.extend(blob)
    payload = directory + data
    (BRAND / "WenYe.ico").write_bytes(payload)
    (BRAND.parent / "packaging" / "WenYe.ico").write_bytes(payload)


if __name__ == "__main__":
    app = QApplication([])
    # The offscreen platform does not enumerate Windows fonts on its own.
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for item in ("msyh.ttc", "msyhbd.ttc", "simsun.ttc", "segoeui.ttf", "segoeuib.ttf"):
        if (fonts / item).exists():
            QFontDatabase.addApplicationFont(str(fonts / item))
    light_theme(app)
    write_brand()
    write_icon()
    window = WenYe(recover=False)
    window.resize(1480, 855)
    window.show()
    app.processEvents()
    window.active.editor.setFocus()
    app.processEvents()
    preview = window.grab()
    preview.save(str(BRAND / "WenYe-desktop.png"))
    dist = BRAND.parent / "dist"
    dist.mkdir(exist_ok=True)
    preview.save(str(dist / "WenYe-preview.png"))
    window.close()
