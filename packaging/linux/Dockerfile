FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates python3-venv libpython3.12t64 binutils libglib2.0-0t64 \
    libgl1 libegl1 libdbus-1-3 libfontconfig1 libgssapi-krb5-2 libx11-xcb1 \
    libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 \
    libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 libxcb-randr0 libxcb-xfixes0 \
    libxcb-sync1 libxcb-xkb1 libxcb-shm0 libxcb-render0 libxcb1 libsm6 libice6 \
    libwayland-client0 libwayland-cursor0 libwayland-egl1 libegl-mesa0 \
    libxrender1 libxext6 libxi6 libcups2t64
WORKDIR /build
COPY requirements.txt .
RUN python3 -m venv /opt/wenye
ENV PATH="/opt/wenye/bin:${PATH}"
RUN pip install --no-cache-dir -r requirements.txt pyinstaller
RUN apt-get install -y --no-install-recommends libgtk-3-0t64 libxcb-glx0 libxcb-util1 libxcb-xinerama0 libxcb-xinput0 libxcb-xkb1 libxkbcommon0 libvulkan1
CMD ["bash", "/src/build-linux.sh"]
