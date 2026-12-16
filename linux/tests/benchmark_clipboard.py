"""Fresh-process cost of normalizing a synthetic opaque 4K QImage, not GUI latency."""
import json
from pathlib import Path
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shelf import G, normalize


def measure():
    image = G.QImage(3840, 2160, G.QImage.Format_RGB32)
    image.fill(0xffd0e0f0)
    painter = G.QPainter(image)
    for i in range(30):
        painter.fillRect(30, 40 + i * 60, 500 + i * 78, 42, G.QColor(30 + i * 5, 120, 180))
    painter.end()
    start = time.monotonic()
    card = normalize(image.copy())
    elapsed = time.monotonic() - start
    print(json.dumps(dict(normalize_ms=round(elapsed * 1000, 1), digest=card.digest.hex(),
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__ == "__main__":
    measure()
