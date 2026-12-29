"""Where things go on a board. Plain arithmetic in points, from the top left corner; every box is [top, left, bottom, right]."""
import math

from records.words import Stop

POINT = 72 / 25.4
LAYOUTS = ("grid", "hero", "strips")
MOST = 40
LARGEST = 15500  # points: InDesign's own limit is a page of 216 inches


def sizes(width, height):
    """Margins, gaps and type, from the sheet's short side, so a small sheet and a large one look alike."""
    short = min(width, height)
    return {"margin": short * 0.05, "gap": short * 0.02, "title": max(18.0, short * 0.035), "caption": max(7.0, short * 0.009)}


def _cells(count, top, left, bottom, right, gap):
    """`count` equal cells in rows, as near to square as the space allows; the last row's cells share its full width."""
    wide, high = right - left, bottom - top
    columns = min(count, max(1, round(math.sqrt(count * wide / high)))) if high > 0 else count
    rows = math.ceil(count / columns)
    out, tall = [], (high - gap * (rows - 1)) / rows
    for row in range(rows):
        here = min(columns, count - row * columns)
        across = (wide - gap * (here - 1)) / here
        y = top + row * (tall + gap)
        out += [[y, left + k * (across + gap), y + tall, left + k * (across + gap) + across] for k in range(here)]
    return out


def arrange(kind, count, width_mm, height_mm):
    """{page, margin, type sizes, title box, cells: [{image, caption}]} for `count` images. A Stop when they cannot fit."""
    if kind not in LAYOUTS:
        raise Stop("request", "a layout is one of %s, not %r. Choose one." % (", ".join(LAYOUTS), kind))
    if not 1 <= count <= MOST:
        raise Stop("request", "a board holds 1 to %d images; the folder has %d. Use a folder with fewer." % (MOST, count))
    width, height = width_mm * POINT, height_mm * POINT
    if max(width, height) > LARGEST or min(width, height) < 144:
        raise Stop("request", "InDesign cannot make a sheet of that size. Choose another.")
    s = sizes(width, height)
    m, gap = s["margin"], s["gap"]
    title = [m, m, m + s["title"] * 1.6, width - m]
    top, bottom, right = title[2] + gap, height - m, width - m
    if kind == "strips":
        tall = (bottom - top - gap * (count - 1)) / count
        boxes = [[top + k * (tall + gap), m, top + k * (tall + gap) + tall, right] for k in range(count)]
    elif kind == "hero" and count > 1:
        split = top + (bottom - top) * 0.6
        boxes = [[top, m, split, right]] + _cells(count - 1, split + gap, m, bottom, right, gap)
    else:
        boxes = _cells(count, top, m, bottom, right, gap)
    line = s["caption"] * 1.8
    if any(b[2] - b[0] < line * 3 or b[3] - b[1] < line * 3 for b in boxes):
        raise Stop("request", "%d images do not fit on that sheet in this layout. Use fewer, a larger sheet, or `grid`." % count)
    return {"page": [width, height], "margin": m, "title_size": s["title"], "caption_size": s["caption"], "title": title,
            "cells": [{"image": [b[0], b[1], b[2] - line, b[3]], "caption": [b[2] - line, b[1], b[2], b[3]]} for b in boxes]}


def dots_per_inch(pixels, box):
    """The resolution an image has once it is fitted into `box`, or None when its size is not known."""
    if not pixels or not all(pixels):
        return None
    across, down = (box[3] - box[1]) / 72, (box[2] - box[0]) / 72
    return max(pixels[0] / across, pixels[1] / down)
