"""Is a file whole? Read from its own first and last bytes, because a size alone passes a file cut short."""
import os
import struct

STARTS = {".pdf": b"%PDF", ".png": b"\x89PNG\r\n\x1a\n", ".3dm": b"3D Geometry File Format", ".indd": b"\x06\x06\xed\xf5\xd8\x1d\x46\xe5"}
ENDS = {".pdf": b"%%EOF", ".png": b"IEND"}
IMAGES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".psd", ".pdf", ".ai")
JPEG_SIZES = b"\xc0\xc1\xc2\xc3\xc5\xc6\xc7\xc9\xca\xcb\xcd\xce\xcf"


def whole(path):
    """True when `path` is a regular, non-empty file that starts and ends as its kind must."""
    kind = os.path.splitext(path)[1].lower()
    if os.path.islink(path) or not os.path.isfile(path) or not os.path.getsize(path) or kind not in STARTS:
        return False
    with open(path, "rb") as h:
        if not h.read(32).startswith(STARTS[kind]):
            return False
        h.seek(max(0, os.path.getsize(path) - 1024))
        return ENDS.get(kind, b"") in h.read()


def pixels(path):
    """(width, height) of a PNG or JPEG, or None when the file does not say."""
    try:
        with open(path, "rb") as h:
            head = h.read(24)
            if head.startswith(STARTS[".png"]) and head[12:16] == b"IHDR":
                return struct.unpack(">II", head[16:24])
            if not head.startswith(b"\xff\xd8"):
                return None
            h.seek(2)
            while True:
                mark = h.read(2)
                if len(mark) < 2 or mark[0] != 0xFF:
                    return None
                if mark[1] == 0xFF:
                    h.seek(-1, 1)
                    continue
                if mark[1] in JPEG_SIZES:
                    height, width = struct.unpack(">3xHH", h.read(7))
                    return width, height
                h.seek(struct.unpack(">H", h.read(2))[0] - 2, 1)
    except (OSError, struct.error):
        return None
