"""Permanent, optional milestones; IDs and starter membership are stable."""
from dataclasses import dataclass

STARTER_IDS = frozenset({'ilk-adim-01', 'demo-elmas-01', 'kalp-10-01'})


@dataclass(frozen=True, slots=True)
class Mission:
    id: str
    title: str
    target: int
    kind: str
    badge: str


MISSIONS = (
    Mission('first', 'İlk bulmacanı tamamla', 1, 'total', 'İlk Adım'),
    Mission('three', '3 farklı bulmaca tamamla', 3, 'total', 'Desen Kaşifi'),
    Mission('color', 'Bir renkli bulmaca tamamla', 1, 'color', 'Renk Ustası'),
    Mission('starter', 'Başlangıç üçlüsünü tamamla', 3, 'starter', 'Koleksiyoncu'),
    Mission('ten', '10 farklı bulmaca tamamla', 10, 'total', 'Mozaik Ustası'),
    Mission('color10', '10 renkli bulmaca tamamla', 10, 'color', 'Palet Ustası'),
    Mission('twentyfive', '25 farklı bulmaca tamamla', 25, 'total', 'Piksel Avcısı'),
    Mission('fifty', '50 farklı bulmaca tamamla', 50, 'total', 'Tuval Ustası'),
    Mission('color50', '50 renkli bulmaca tamamla', 50, 'color', 'Gökkuşağı'),
    Mission('hundred', '100 farklı bulmaca tamamla', 100, 'total', 'Galeri Sahibi'),
    Mission('color200', '200 renkli bulmaca tamamla', 200, 'color', 'Renk Efsanesi'),
    Mission('twofifty', '250 farklı bulmaca tamamla', 250, 'total', 'Mozaik Bilgesi'),
    Mission('fivehundred', '500 farklı bulmaca tamamla', 500, 'total', 'Nonogram Ustası'),
    Mission('thousand', '1000 farklı bulmaca tamamla', 1000, 'total', 'Efsane Koleksiyoncu'),
    # Album missions: targets are the packaged album sizes (checked by tests).
    Mission('album_starter', 'İlk Adımlar albümünü tamamla', 5, 'album:starter', 'Çırak'),
    Mission('album_classics', 'Klasikler albümünü tamamla', 79, 'album:classics', 'Klasik Ressam'),
    Mission('album_animals', 'Hayvanlar albümünü tamamla', 161, 'album:animals', 'Hayvansever'),
    Mission('album_sea', 'Deniz albümünü tamamla', 84, 'album:sea', 'Denizci'),
    Mission('album_nature', 'Doğa albümünü tamamla', 93, 'album:nature', 'Doğa Gezgini'),
    Mission('album_food', 'Yiyecekler albümünü tamamla', 126, 'album:food', 'Usta Aşçı'),
    Mission('album_home', 'Ev Eşyaları albümünü tamamla', 137, 'album:home', 'Ev Ressamı'),
    Mission('album_vehicles', 'Taşıtlar albümünü tamamla', 85, 'album:vehicles', 'Sürücü'),
    Mission('album_sky', 'Gökyüzü albümünü tamamla', 67, 'album:sky', 'Gökbilimci'),
    Mission('album_buildings', 'Yapılar albümünü tamamla', 83, 'album:buildings', 'Mimar'),
    Mission('album_play', 'Oyun ve Müzik albümünü tamamla', 80, 'album:play', 'Oyun Ustası'),
)

# Album id -> ids of its puzzles; filled by the puzzle library at start-up.
ALBUM_MEMBERS: dict[str, frozenset[str]] = {}


def register_album_members(members: dict[str, frozenset[str]]) -> None:
    ALBUM_MEMBERS.clear()
    ALBUM_MEMBERS.update(members)


def mission_count(mission: Mission, completions: dict[str, bool]) -> int:
    if mission.kind == 'color':
        count = sum(completions.values())
    elif mission.kind == 'starter':
        count = len(STARTER_IDS.intersection(completions))
    elif mission.kind.startswith('album:'):
        count = len(ALBUM_MEMBERS.get(mission.kind[6:], frozenset()).intersection(completions))
    else:
        count = len(completions)
    return min(count, mission.target)


# Each completed mission grants its pack once, in addition to the profile badge.
MISSION_REWARDS = {
    "first": (("logic_hint", 2),),
    "three": (("logic_hint", 3), ("error_check", 1)),
    "color": (("analysis_lens", 2), ("row_scanner", 2)),
    "starter": (("logic_hint", 4), ("analysis_lens", 2)),
    "ten": (("logic_hint", 5), ("row_scanner", 2), ("analysis_lens", 2), ("second_look", 1)),
    "color10": (("analysis_lens", 3), ("row_scanner", 2)),
    "twentyfive": (("logic_hint", 5), ("error_check", 2), ("row_scanner", 2)),
    "fifty": (("logic_hint", 6), ("error_check", 3), ("second_look", 1)),
    "color50": (("analysis_lens", 5), ("second_look", 2)),
    "hundred": (("logic_hint", 8), ("error_check", 4), ("second_look", 2)),
    "color200": (("analysis_lens", 8), ("second_look", 3)),
    "twofifty": (("logic_hint", 10), ("error_check", 5), ("second_look", 3)),
    "fivehundred": (("logic_hint", 12), ("error_check", 6), ("second_look", 4)),
    "thousand": (("logic_hint", 20), ("error_check", 10), ("second_look", 5)),
    "album_starter": (("logic_hint", 2), ("row_scanner", 1)),
    "album_classics": (("logic_hint", 6), ("analysis_lens", 3), ("second_look", 2)),
    **{
        f"album_{name}": (("logic_hint", 6), ("error_check", 3), ("second_look", 2))
        for name in ("animals", "sea", "nature", "food", "home", "vehicles", "sky", "buildings",
                     "play")
    },
}
