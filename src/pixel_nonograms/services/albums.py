"""Picture albums: themed groups of puzzles shown on the gallery home screen.

Album membership is derived from stable puzzle identifiers, so saves and IDs never change.
"""

from dataclasses import dataclass

from pixel_nonograms.core import Puzzle
from pixel_nonograms.core.progression import STARTER_IDS


@dataclass(frozen=True, slots=True)
class Album:
    id: str
    title: str


ALBUMS = (
    Album("starter", "İlk Adımlar"),
    Album("classics", "Klasikler"),
    Album("animals", "Hayvanlar"),
    Album("sea", "Deniz"),
    Album("nature", "Doğa"),
    Album("food", "Yiyecekler"),
    Album("home", "Ev Eşyaları"),
    Album("vehicles", "Taşıtlar"),
    Album("sky", "Gökyüzü"),
    Album("buildings", "Yapılar"),
    Album("play", "Oyun ve Müzik"),
    Album("mine", "Kendi Bulmacalarım"),
)
ALBUM_IDS = frozenset(album.id for album in ALBUMS)
_TAG = "album:"


def album_for(puzzle: Puzzle) -> str:
    """Return the album id for a puzzle; unknown puzzles belong to the player's album."""
    if puzzle.id in STARTER_IDS or "başlangıç" in puzzle.tags:
        return "starter"
    for tag in puzzle.tags:
        if tag.startswith(_TAG) and tag[len(_TAG):] in ALBUM_IDS:
            return tag[len(_TAG):]
    if "packaged-grid" in puzzle.tags:
        return "classics"
    return "mine"


def album_title(album_id: str) -> str:
    return next(album.title for album in ALBUMS if album.id == album_id)
