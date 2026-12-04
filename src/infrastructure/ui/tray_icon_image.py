from typing import NamedTuple

from PIL import (
    Image,
    ImageDraw,
)


ICON_SIZE = 256


class StatusStyle(NamedTuple):
    color: tuple
    glyph: str


STATUSES = {
    "idle": StatusStyle((31, 41, 51), "spark"),
    "recording": StatusStyle((229, 72, 77), "record"),
    "downloading": StatusStyle((62, 99, 221), "download"),
    "processing": StatusStyle((240, 140, 0), "progress"),
    "speaking": StatusStyle((142, 78, 198), "speaker"),
}


def _draw_spark(draw: ImageDraw.ImageDraw, size: int) -> None:
    cx = cy = size / 2
    reach, waist = size * 0.30, size * 0.065
    white = (255, 255, 255, 255)
    draw.polygon(
        [
            (cx, cy - reach), (cx + waist, cy - waist), (cx + reach, cy), (cx + waist, cy + waist),
            (cx, cy + reach), (cx - waist, cy + waist), (cx - reach, cy), (cx - waist, cy - waist),
        ],
        fill=white,
    )
    draw.ellipse([size * 0.68, size * 0.15, size * 0.82, size * 0.29], fill=(52, 211, 153, 255))


def _draw_record(draw: ImageDraw.ImageDraw, size: int) -> None:
    c, r = size / 2, size * 0.21
    draw.ellipse([c - r, c - r, c + r, c + r], fill=(255, 255, 255, 255))


def _draw_download(draw: ImageDraw.ImageDraw, size: int) -> None:
    white = (255, 255, 255, 255)
    cx = size / 2
    width = size * 0.075
    top, bottom = size * 0.24, size * 0.56
    half_head = size * 0.17
    draw.rounded_rectangle(
        [cx - width / 2, top, cx + width / 2, bottom + width], radius=width / 2, fill=white,
    )
    draw.polygon([(cx - half_head, bottom), (cx + half_head, bottom), (cx, size * 0.78)], fill=white)
    draw.rounded_rectangle(
        [size * 0.25, size * 0.82, size * 0.75, size * 0.82 + width], radius=width / 2, fill=white,
    )


def _draw_progress(draw: ImageDraw.ImageDraw, size: int) -> None:
    r = size * 0.26
    c = size / 2
    draw.arc([c - r, c - r, c + r, c + r], start=300, end=240, fill=(255, 255, 255, 110), width=int(size * 0.08))
    draw.arc([c - r, c - r, c + r, c + r], start=300, end=150, fill=(255, 255, 255, 255), width=int(size * 0.08))


def _draw_speaker(draw: ImageDraw.ImageDraw, size: int) -> None:
    white = (255, 255, 255, 255)
    cx, cy = size * 0.44, size / 2
    draw.polygon(
        [
            (cx - size * 0.16, cy - size * 0.08), (cx - size * 0.06, cy - size * 0.08),
            (cx + size * 0.06, cy - size * 0.19), (cx + size * 0.06, cy + size * 0.19),
            (cx - size * 0.06, cy + size * 0.08), (cx - size * 0.16, cy + size * 0.08),
        ],
        fill=white,
    )
    for i, reach in enumerate((0.12, 0.21)):
        r = size * reach
        ox = cx + size * 0.06
        draw.arc([ox - r, cy - r, ox + r, cy + r], start=-45, end=45, fill=white, width=int(size * (0.07 - i * 0.012)))


_DRAW_GLYPHS = {
    "spark": _draw_spark,
    "record": _draw_record,
    "download": _draw_download,
    "progress": _draw_progress,
    "speaker": _draw_speaker,
}


def create_icon_image(status: str = "idle") -> Image.Image:
    style = STATUSES.get(status, STATUSES["idle"])
    size = ICON_SIZE
    image = Image.new("RGBA", (size, size), color=(255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=size * 23 // 100, fill=style.color + (255,))
    _DRAW_GLYPHS[style.glyph](draw, size)
    return image
