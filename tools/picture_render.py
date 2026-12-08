"""Rasterize picture_subjects shapes into nonogram grids by supersampling."""

from PIL import Image, ImageDraw

SUPERSAMPLE = 8


def render(subject, size, scale=1.0, dx=0.0, dy=0.0, flip=False, cover=0.45,
           thicken=1.0):
    """Return rows of role numbers (0–3) for a size x size grid.

    scale shrinks the 0–100 box inside the grid; dx/dy shift it as a fraction of the grid;
    a cell takes the most common role when at least `cover` of it is painted.
    """
    k = SUPERSAMPLE
    big = Image.new('L', (size * k, size * k))
    draw = ImageDraw.Draw(big)
    span = size * k * scale
    left = (size * k - span) / 2 + dx * size * k
    top = (size * k - span) / 2 + dy * size * k

    def point(x, y):
        if flip:
            x = 100 - x
        return left + x / 100 * span, top + y / 100 * span

    def box(x0, y0, x1, y1):
        (ax, ay), (bx, by) = point(x0, y0), point(x1, y1)
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    for shape in subject.shapes:
        kind, role = shape[0], shape[1]
        if kind == 'e':
            draw.ellipse(box(*shape[2:6]), fill=role)
        elif kind == 'r':
            draw.rectangle(box(*shape[2:6]), fill=role)
        elif kind in 'av':
            start, end = (180, 360) if kind == 'a' else (0, 180)
            draw.pieslice(box(*shape[2:6]), start, end, fill=role)
        elif kind == 'p':
            draw.polygon([point(*xy) for xy in shape[2]], fill=role)
        elif kind == 'l':
            width = max(1, round(shape[3] / 100 * span * thicken))
            draw.line([point(*xy) for xy in shape[2]], fill=role, width=width, joint='curve')
        else:
            raise ValueError(f'Unknown shape {kind!r} in {subject.title}')
    pixels = big.load()
    rows = []
    threshold = cover * k * k
    for cy in range(size):
        row = []
        for cx in range(size):
            counts = [0, 0, 0, 0]
            for y in range(cy * k, cy * k + k):
                for x in range(cx * k, cx * k + k):
                    counts[pixels[x, y]] += 1
            painted = k * k - counts[0]
            row.append(0 if painted < threshold else max((1, 2, 3), key=counts.__getitem__))
        rows.append(row)
    return rows


def to_solution(rows, colored):
    """Colour puzzles keep roles 1–3 (renumbered to used colours); B&W drops details."""
    if not colored:
        return [[1 if role in (1, 2) else 0 for role in row] for row in rows], (0,)
    used = sorted({role for row in rows for role in row if role})
    mapping = {role: index for index, role in enumerate(used, 1)}
    return [[mapping.get(role, 0) for role in row] for row in rows], tuple(r - 1 for r in used)


def _luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def visible_on_board(color, limit=0.62):
    """Darken near-white colours so filled cells never look empty on the white board."""
    red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    step = 0
    while _luminance(f'#{red:02X}{green:02X}{blue:02X}') > limit and step < 40:
        red, green, blue = (round(c * 0.97) for c in (red, green, blue))
        step += 1
    return f'#{red:02X}{green:02X}{blue:02X}'
