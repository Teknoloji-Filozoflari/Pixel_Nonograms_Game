"""The packaged pictures are named subjects grouped into themed albums."""
from collections import Counter

from pixel_nonograms.i18n import set_language, tr
from pixel_nonograms.services import built_in_puzzles
from pixel_nonograms.services.albums import ALBUMS, album_for

THEMED = {"animals", "sea", "nature", "food", "home", "vehicles", "sky", "buildings", "play"}


def test_every_generated_picture_belongs_to_a_themed_album():
    extended = [p for p in built_in_puzzles() if p.id.startswith("extended-")]
    assert len(extended) == 916
    albums = Counter(album_for(p) for p in extended)
    assert set(albums) == THEMED
    assert THEMED <= {album.id for album in ALBUMS}
    assert min(albums.values()) >= 50


def test_picture_titles_are_names_and_translated():
    extended = [p for p in built_in_puzzles() if p.id.startswith("extended-")]
    names = {p.title.split(" · ")[0] for p in extended}
    assert not any(name.replace(" ", "").isdigit() for name in names)
    try:
        set_language("en")
        assert all(tr(name) != name for name in names - {"Simit", "Scooter"})
        assert tr("Kedi · 3") == "Cat · 3"
    finally:
        set_language("tr")
