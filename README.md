# 文页（WenYe）

文页在本机编辑文字文档和 PDF。本次提供 Windows x64 与 Linux x86_64 两个桌面版本。

![文页工具栏和纸张编辑区](branding/WenYe-desktop.png)

## 使用

- Windows 可直接运行 `dist/WenYe.exe`。另一个独立路径 `dist/WenYe-Windows-x64/WenYe.exe` 也提供了带折页 W 图标的版本。
- Linux 包基于 Ubuntu 24.04 构建，在图形桌面解压 `dist/WenYe-linux-x86_64.tar.gz` 后运行 `./WenYe`。显示中文需要系统中有中文字体，如 Noto Sans CJK SC。
- Linux 用户可在解压目录运行 `bash install.sh`，将程序安装到 `~/.local/bin/WenYe` 并在当前用户的应用菜单添加文页图标。安装无需 sudo，不改变默认文件关联。
- 点击标签栏的加号新建文档。用 Ctrl+O 打开其他文档，Ctrl+Tab 切换标签，Ctrl+W 关闭当前文档。
- 在「开始」页，鼠标停在图标上可查看说明。选择文字后可用 Ctrl+B、Ctrl+I、Ctrl+U 设置加粗、斜体和下划线。格式刷会将当前字符格式应用于下一次鼠标选择的文字。按 Esc 取消。
- 在「插入」页可以添加普通表格、图片和日期，也可以从空白、简历、报告和信件模板新建文档。
- Ctrl+F1 收起或展开工具栏，F11 切换全屏。Ctrl 加鼠标滚轮缩放视图，Ctrl+0 还原至 100%。点击状态栏的眼睛图标进入只读模式，按 Esc 退出。
- 「页面布局」提供 A4、A5、Letter、方向、页边距和打印预览。编辑区按连续纸张显示，实际分页请看打印预览或导出的 PDF。
- 打开 PDF 后，工具栏自动切换到翻页、文字块替换、图片插入、缩放和打印。双击左侧文字块可修改内容。

## 保存与恢复

用 Ctrl+S 手动保存或 Ctrl+Shift+S 另存为。自动保存开关控制定时草稿。关闭文档或退出应用时仍会写入尚未保存的内容。重新启动或打开「文件 → 恢复草稿」即可找回。恢复后首次保存会提示选择位置。

- Windows 草稿目录为 `%LOCALAPPDATA%\WenYe\Drafts`。
- Linux 草稿目录为 `$XDG_DATA_HOME/WenYe/Drafts`，未配置时使用 `~/.local/share/WenYe/Drafts`。
- 应用以同目录临时文件替换目标文件。密码不写入配置或草稿，PDF 保存使用原文件加密设置。

## 格式兼容范围

- DOCX 使用基础读写模块，支持常用字符格式、对齐、标题层级、简单表格和部分内嵌图片。列表导出为静态文字。复杂样式、合并单元格、浮动对象、页眉页脚、批注和修订等可能丢失。处理这类文件请先另存副本。旧版 DOC 需先转换为 DOCX。
- TXT 只保存 UTF-8 纯文字。PDF 按文字块替换并近似排版，扫描件不做 OCR。图片工具可添加图片，暂不支持修改已有图片。

## 开发与构建

使用 Python 3.10 或以上版本，建议在虚拟环境中安装依赖。入口为 `wenye_qt.py`，旧的 `wenye.py` 不参与打包。

```sh
python -m pip install -r requirements.txt pyinstaller
python wenye_qt.py
```

Windows 在项目根目录运行 `.\build.ps1` 生成 `dist/WenYe.exe`。如旧版本正在运行，用 `.\build.ps1 -SideBySide` 将新版输出到 `dist/WenYe-Windows-x64`。

应用窗口、Windows EXE 和 Linux 启动器使用同一款[折页 W 图标](branding/WenYe.svg)。修改 `wenye_brand.py` 后，先运行 `python render_assets.py` 更新 `branding` 中的图标和空白文档预览，再构建程序。预览不会加载个人草稿。

Linux 原生构建使用 `bash build-linux.sh`，或在项目根目录使用 Docker 构建。打包过程需要的系统库见 `packaging/linux/Dockerfile`。

```sh
mkdir -p dist
docker build -t wenye-builder:ubuntu24 -f packaging/linux/Dockerfile .
docker run --rm --network none -v "$PWD:/src:ro" -v "$PWD/dist:/out" -e WENYE_DIST=/out wenye-builder:ubuntu24
```

## 第三方组件

应用使用 Qt for Python（PySide6 Essentials）和 PyMuPDF。正式分发前请核对 PySide6 的 LGPL、GPL 或商业许可证以及 PyMuPDF 的 AGPL 或商业许可证要求。
