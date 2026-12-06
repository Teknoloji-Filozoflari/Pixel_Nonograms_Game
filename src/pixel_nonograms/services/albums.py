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
    Album("houses", "Sokak Evleri"),
    Album("towers", "Kuleler"),
    Album("forest", "Orman Silüeti"),
    Album("flowers", "Çiçek Saksısı"),
    Album("boats", "Yelkenli Tekne"),
    Album("wings", "Kanat Deseni"),
    Album("garden", "Geometrik Bahçe"),
    Album("gallery", "Piksel Galerisi"),
    Album("mine", "Kendi Bulmacalarım"),
)
ALBUM_IDS = frozenset(album.id for album in ALBUMS)
_FAMILY_ALBUMS = {album.title: album.id for album in ALBUMS[2:-1]}


def album_for(puzzle: Puzzle) -> str:
    """Return the album id for a puzzle; unknown puzzles belong to the player's album."""
    if puzzle.id in STARTER_IDS or "başlangıç" in puzzle.tags:
        return "starter"
    if puzzle.id.startswith("extended-"):
        family = puzzle.title.split(" · ", 1)[0]
        return _FAMILY_ALBUMS.get(family, "classics")
    if "packaged-grid" in puzzle.tags:
        return "classics"
    return "mine"


def album_title(album_id: str) -> str:
    return next(album.title for album in ALBUMS if album.id == album_id)
