"""Build the 916 packaged picture puzzles from the recognizable subjects in picture_subjects.

Ids, sizes and the count per difficulty and colour stay fixed, so saves keep their grid
shape. Every picture is checked for a unique solution and must differ from all others.
Run from the repository root with the project's Python environment:

    python tools/build_extended_catalog.py
"""

import json
import random
from collections import Counter
from pathlib import Path
from time import monotonic

from build_catalog_expansion import make_puzzle
from picture_render import render, to_solution, visible_on_board
from picture_subjects import ALBUM_BADGES, ALBUMS, NOT_SMALL_MONO, SUBJECTS

from pixel_nonograms.core import Difficulty
from pixel_nonograms.services import built_in_puzzles
from pixel_nonograms.solver import SolveStatus, validate_unique_solution

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'src/pixel_nonograms/catalog_extended.json'
TRANSLATIONS = ROOT / 'src/pixel_nonograms/translations.json'
TOTALS = {False: (275, 225, 175, 125), True: (100, 50, 25, 25)}
SIZES = (10, 20, 25, 30)
INK = '#29343B'


def variant(round_index, size, rng):
    """Drawing options for the n-th use of a subject within one group."""
    small = size <= 10
    base = 1.0 if small else 0.92
    fixed = (
        dict(scale=base, flip=False, details=True, frame=False),
        dict(scale=base, flip=True, details=False, frame=False),
        dict(scale=base * 0.88, flip=False, details=True, frame=not small, dy=0.04),
        dict(scale=base * 0.9, flip=True, details=True, frame=False, dx=0.04),
    )
    if round_index < len(fixed):
        options = dict(fixed[round_index])
    else:
        options = dict(scale=rng.uniform(0.75, base), flip=rng.random() < 0.5,
                       details=rng.random() < 0.6, frame=not small and rng.random() < 0.4,
                       dx=rng.uniform(-0.06, 0.06), dy=rng.uniform(-0.06, 0.06))
    if options['frame']:
        options['scale'] = min(options['scale'], 0.8)
    options.setdefault('dx', 0.0)
    options.setdefault('dy', 0.0)
    options['thicken'] = 1.4 if small else 1.0
    return options


def draw(subject, size, colored, options):
    rows = render(subject, size, scale=options['scale'], dx=options['dx'], dy=options['dy'],
                  flip=options['flip'], thicken=options['thicken'])
    if options['frame']:
        edge = 2 if colored else 1
        for y in range(size):
            for x in range(size):
                if x in (0, size - 1) or y in (0, size - 1):
                    rows[y][x] = edge
    if not colored and not options['details']:
        rows = [[1 if role else 0 for role in row] for row in rows]
    solution, used = to_solution(rows, colored)
    palette = [visible_on_board(subject.palette[index]) for index in used] if colored else [INK]
    return solution, palette


def acceptable(solution, palette, size, colored):
    cells = [cell for row in solution for cell in row]
    density = sum(1 for cell in cells if cell) / len(cells)
    if not 0.15 <= density <= 0.85:
        return False
    if colored and (len(palette) < 2 or len(set(palette)) != len(palette)):
        return False
    filled_rows = [y for y, row in enumerate(solution) if any(row)]
    filled_columns = [x for x in range(size) if any(row[x] for row in solution)]
    span = min(filled_rows[-1] - filled_rows[0], filled_columns[-1] - filled_columns[0]) + 1
    return span >= size * 0.6


def main():
    started = monotonic()
    originals = [p for p in built_in_puzzles() if not p.id.startswith('extended-')]
    counts = Counter((p.difficulty, p.is_colored) for p in originals)
    seen = {p.solution for p in originals}
    # Classic puzzles already use some of these names; continue their numbering.
    uses = Counter(p.title.split(' · ')[0] for p in originals)
    records = []
    for group, difficulty in enumerate(Difficulty):
        size = SIZES[group]
        for colored in (False, True):
            goal = TOTALS[colored][group]
            rng = random.Random(f'{difficulty.value}-{colored}')
            pool = [s for s in SUBJECTS
                    if colored or size > 10 or s.title not in NOT_SMALL_MONO]
            rng.shuffle(pool)
            round_index, attempts = 0, 0
            while counts[difficulty, colored] < goal:
                if round_index > 40:
                    raise RuntimeError(f'Not enough pictures for {difficulty.value} {colored}')
                for subject in pool:
                    if counts[difficulty, colored] >= goal:
                        break
                    attempts += 1
                    options = variant(round_index, size, rng)
                    solution, palette = draw(subject, size, colored, options)
                    key = tuple(map(tuple, solution))
                    if key in seen or not acceptable(solution, palette, size, colored):
                        continue
                    serial = counts[difficulty, colored] + 1
                    uses[subject.title] += 1
                    number = uses[subject.title]
                    record = dict(
                        id=f'extended-{difficulty.value}-{"color" if colored else "mono"}-'
                           f'{serial:03}',
                        title=subject.title if number == 1 else f'{subject.title} · {number}',
                        difficulty=difficulty.value, palette=palette,
                        rows=[''.join(str(cell) for cell in row) for row in solution],
                        tags=[f'album:{subject.album}'],
                    )
                    puzzle = make_puzzle(record)
                    result = validate_unique_solution(puzzle, timeout_seconds=1.0)
                    if result.status != SolveStatus.SOLVED or result.solution != puzzle.solution:
                        uses[subject.title] -= 1
                        continue
                    record['verification'] = 'unique'
                    records.append(record)
                    seen.add(key)
                    counts[difficulty, colored] += 1
                round_index += 1
            print(f'{difficulty.value} colored={colored}: {goal} after {attempts} attempts, '
                  f'{round_index} rounds; {monotonic() - started:.1f}s', flush=True)
    TARGET.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    translations = json.loads(TRANSLATIONS.read_text(encoding='utf-8'))
    for subject in SUBJECTS:
        translations[subject.title] = list(subject.translations)
    for album in ALBUMS:
        translations[album.title] = list(album.translations)
    for title, names in ALBUM_BADGES.values():
        translations[title] = list(names)
    TRANSLATIONS.write_text(json.dumps(translations, ensure_ascii=False, indent=2) + '\n',
                            encoding='utf-8')
    albums = Counter(record['tags'][0] for record in records)
    print(f'DONE: {len(records)} pictures; albums {dict(albums)}; {monotonic() - started:.1f}s')


if __name__ == '__main__':
    main()
