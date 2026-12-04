#!/usr/bin/env python3
"""Generate a newspaper front page (1024x1024 PNG) summing up world news
for Friday 4 December 2026. Pure Python 3.13 standard library only:
no network, no third-party packages, no external fonts or files.
The news text is baked into this file as fixed strings, and the bitmap
font below was drawn by hand for this entry. Output is deterministic:
the same bytes are produced on every run.
"""

import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# ---------------------------------------------------------------------------
# Hand-drawn 5x7 bitmap font. Each glyph is 7 rows of 5 characters;
# '#' is an inked pixel, '.' is empty. Only the characters used by the
# page text are defined; everything is rendered in capitals.
# ---------------------------------------------------------------------------

FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "$": ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    "&": (".##..", "#..#.", "#..#.", ".#...", "#.#.#", "#..#.", ".###."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}

# Colours (RGB).
INK = (0, 0, 0)
PAPER = (255, 255, 255)
GREY = (210, 210, 210)
DARKGREY = (120, 120, 120)


class Canvas:
    """An RGB pixel buffer with simple drawing helpers."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.pixels = bytearray(PAPER * (width * height))

    def set_pixel(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i:i + 3] = bytes(colour)

    def fill_rect(self, x, y, w, h, colour):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set_pixel(xx, yy, colour)

    def hline(self, x, y, w, colour, thickness=1):
        self.fill_rect(x, y, w, thickness, colour)

    def draw_glyph(self, x, y, char, scale, colour):
        glyph = FONT.get(char, FONT[" "])
        for row, line in enumerate(glyph):
            for col, cell in enumerate(line):
                if cell == "#":
                    self.fill_rect(x + col * scale, y + row * scale,
                                   scale, scale, colour)

    def text_width(self, text, scale):
        # Each glyph occupies 6 units (5 pixels + 1 space), minus the
        # trailing space of the last character.
        if not text:
            return 0
        return (len(text) * 6 - 1) * scale

    def draw_text(self, x, y, text, scale, colour=INK):
        cx = x
        for char in text:
            self.draw_glyph(cx, y, char, scale, colour)
            cx += 6 * scale
        return cx

    def draw_text_centred(self, y, text, scale, colour=INK):
        w = self.text_width(text, scale)
        x = (self.width - w) // 2
        self.draw_text(x, y, text, scale, colour)
        return x


def wrap_text(text, scale, max_width):
    """Greedy word wrap; returns a list of lines fitting max_width."""
    char_w = 6 * scale
    max_chars = max(1, max_width // char_w)
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split(" ")
        line = ""
        for word in words:
            trial = word if not line else line + " " + word
            if len(trial) <= max_chars:
                line = trial
            else:
                if line:
                    lines.append(line)
                # A single over-long word is split across lines.
                while len(word) > max_chars:
                    lines.append(word[:max_chars])
                    word = word[max_chars:]
                line = word
        if line:
            lines.append(line)
    return lines


def draw_block(canvas, x, y, width, headline, headline_scale, body,
               body_scale, headline_gap=14, body_leading=8):
    """Draw a headline (wrapped) followed by a body paragraph (wrapped).
    Returns the y coordinate just below the block."""
    lines = wrap_text(headline, headline_scale, width)
    for line in lines:
        canvas.draw_text(x, y, line, headline_scale)
        y += 7 * headline_scale + 6
    y += headline_gap
    body_lines = wrap_text(body, body_scale, width)
    for line in body_lines:
        canvas.draw_text(x, y, line, body_scale)
        y += 7 * body_scale + body_leading
    return y


def build_page():
    canvas = Canvas(WIDTH, HEIGHT)
    margin = 48
    content_w = WIDTH - 2 * margin
    y = 32

    # Masthead.
    canvas.draw_text_centred(y, "THE WORLD", 12)
    y += 7 * 12 + 12
    canvas.hline(margin, y, content_w, INK, 4)
    y += 8
    canvas.hline(margin, y, content_w, INK, 1)
    y += 10
    canvas.draw_text_centred(y, "FRIDAY 4 DECEMBER 2026", 3)
    y += 7 * 3 + 12
    canvas.hline(margin, y, content_w, INK, 1)
    y += 18

    # Lead story.
    y = draw_block(
        canvas, margin, y, content_w,
        "RUSSIA STRIKES KYIV FOR A THIRD STRAIGHT DAY",
        5,
        "MOSCOW'S BOMBARDMENT HIT A SHOPPING MALL IN THE CAPITAL. "
        "AT LEAST FIVE PEOPLE WERE KILLED AS THE ATTACKS ON KYIV "
        "CONTINUED FOR A THIRD CONSECUTIVE DAY.",
        3,
        headline_gap=10, body_leading=6,
    )
    y += 4

    # Picture-style panel under the lead story, with a caption.
    panel_h = 100
    canvas.fill_rect(margin, y, content_w, panel_h, GREY)
    canvas.hline(margin, y, content_w, INK, 2)
    canvas.hline(margin, y + panel_h - 2, content_w, INK, 2)
    canvas.draw_text(margin + 16, y + panel_h // 2 - 10,
                     "KYIV UNDER BOMBARDMENT", 3, DARKGREY)
    y += panel_h + 8
    canvas.draw_text(margin, y, "SMOKE RISES OVER THE CAPITAL AFTER THE LATEST STRIKES.", 2)
    y += 7 * 2 + 18
    canvas.hline(margin, y, content_w, INK, 1)
    y += 18

    # Two secondary stories, side by side.
    col_gap = 40
    col_w = (content_w - col_gap) // 2
    left_y = draw_block(
        canvas, margin, y, col_w,
        "UAE WITHDRAWS FROM QUAD GROUP ON SUDAN",
        4,
        "THE UNITED ARAB EMIRATES SAID IT WAS LEAVING THE GROUP "
        "WORKING ON THE SUDAN CONFLICT, CITING DIFFERENCES OVER "
        "THE APPROACH TO PEACE.",
        3,
        headline_gap=10, body_leading=6,
    )
    right_y = draw_block(
        canvas, margin + col_w + col_gap, y, col_w,
        "KIM JONG UN CONCLUDES STATE VISIT TO CHINA",
        4,
        "THE NORTH KOREAN LEADER WRAPPED UP HIS STATE VISIT AFTER "
        "MEETING PRESIDENT XI JINPING IN BEIJING.",
        3,
        headline_gap=10, body_leading=6,
    )
    y = max(left_y, right_y) + 18
    canvas.hline(margin, y, content_w, INK, 1)
    y += 16

    # Footer item.
    y = draw_block(
        canvas, margin, y, content_w,
        "UN SEEKS $2.8 BILLION FOR HORN OF AFRICA",
        3,
        "THE UNITED NATIONS IS APPEALING FOR $2.8 BILLION TO TACKLE "
        "HUNGER AND FAMINE RISK IN THE HORN OF AFRICA.",
        2,
        headline_gap=8, body_leading=6,
    )
    y += 8
    canvas.hline(margin, y, content_w, INK, 1)
    y += 12
    canvas.draw_text_centred(
        y, "THE WORLD - FRIDAY 4 DECEMBER 2026", 2, DARKGREY)

    return canvas


# ---------------------------------------------------------------------------
# Minimal deterministic PNG encoder (RGB, 8-bit, no ancillary chunks,
# fixed zlib compression level, no timestamps anywhere).
# ---------------------------------------------------------------------------

def _chunk(chunk_type, data):
    chunk = struct.pack(">I", len(data)) + chunk_type + data
    chunk += struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    return chunk


def encode_png(canvas):
    ihdr = struct.pack(">IIBBBBB", canvas.width, canvas.height,
                       8, 2, 0, 0, 0)
    raw = bytearray()
    row_bytes = canvas.width * 3
    for row in range(canvas.height):
        raw.append(0)  # filter: none
        start = row * row_bytes
        raw += canvas.pixels[start:start + row_bytes]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", idat)
            + _chunk(b"IEND", b""))


def main():
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    canvas = build_page()
    data = encode_png(canvas)
    path = os.path.join(output_dir, "front-page.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
