# Clean Debian 13 OCR acceptance container.
ARG DEBIAN_BASE=debian:13-slim
FROM ${DEBIAN_BASE}
ENV DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 LANG=C.UTF-8
WORKDIR /opt/check
COPY . .
RUN sha256sum -c SHA256SUMS && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install -y --no-install-recommends \
       ./pkg/snapline-preview_1.7.0~preview3_all.deb \
       python3-pyside2.qtwidgets python3-pil libseccomp2 tesseract-ocr \
       xvfb xauth x11-utils libxtst6 imagemagick libreoffice-writer \
       fonts-dejavu-core fonts-noto-cjk poppler-utils curl ca-certificates && \
    test "$(dpkg-query -W -f='${Status}' snapline-preview)" = 'install ok installed' && \
    test -z "$(dpkg --audit)" && \
    sh GET_MODELS.sh /opt/pinned-models && \
    apt-get clean && rm -rf /var/lib/apt/lists/*
ENTRYPOINT ["/bin/bash","/opt/check/run-gate.sh"]
