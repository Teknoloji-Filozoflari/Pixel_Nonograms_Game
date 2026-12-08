"""Permanent, optional milestones; IDs and starter membership are stable."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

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
    # Skill missions: difficulty, daily habit and speed.
    Mission('easy25', '25 kolay bulmaca tamamla', 25, 'difficulty:easy', 'Isınma Turu'),
    Mission('medium25', '25 orta bulmaca tamamla', 25, 'difficulty:medium', 'Dengeli Çizer'),
    Mission('hard10', '10 zor bulmaca tamamla', 10, 'difficulty:hard', 'Sabırlı Ressam'),
    Mission('expert1', 'İlk uzman bulmacanı tamamla', 1, 'difficulty:expert', 'Cesur Adım'),
    Mission('expert25', '25 uzman bulmaca tamamla', 25, 'difficulty:expert', 'Usta Mantıkçı'),
    Mission('streak3', '3 gün üst üste bulmaca tamamla', 3, 'streak', 'Alışkanlık'),
    Mission('streak7', '7 gün üst üste bulmaca tamamla', 7, 'streak', 'Haftanın Yıldızı'),
    Mission('streak30', '30 gün üst üste bulmaca tamamla', 30, 'streak', 'Sadık Oyuncu'),
    Mission('fast10', '10×10 bir bulmacayı 1 dakikada bitir', 1, 'speed:1:10:60', 'Hızlı Fırça'),
    Mission('fast20', '20×20 bir bulmacayı 5 dakikada bitir', 1, 'speed:11:20:300', 'Seri Ressam'),
    Mission('fast30', '25×25 veya büyük bir bulmacayı 15 dakikada bitir', 1, 'speed:21:99:900',
            'Yıldırım'),
)

# Album id -> ids of its puzzles; filled by the puzzle library at start-up.
ALBUM_MEMBERS: dict[str, frozenset[str]] = {}


def register_album_members(members: dict[str, frozenset[str]]) -> None:
    ALBUM_MEMBERS.clear()
    ALBUM_MEMBERS.update(members)


# Puzzle id -> (difficulty value, board width); filled by the puzzle library at start-up.
PUZZLE_FACTS: dict[str, tuple[str, int]] = {}


def register_puzzle_facts(facts: dict[str, tuple[str, int]]) -> None:
    PUZZLE_FACTS.clear()
    PUZZLE_FACTS.update(facts)


@dataclass(frozen=True)
class PlayStats:
    """Progress beyond the set of completed puzzles."""

    best_streak: int = 0
    best_times_ms: dict[str, int] = field(default_factory=dict)


def best_streak(completed_at) -> int:
    """Longest run of consecutive local days that each have at least one completion."""
    days = set()
    for stamp in completed_at:
        try:
            moment = datetime.fromisoformat(stamp)
        except (TypeError, ValueError):
            continue
        days.add(moment.astimezone().date() if moment.tzinfo else moment.date())
    best = 0
    for day in days:
        if day - timedelta(days=1) in days:
            continue
        length, current = 0, day
        while current in days:
            length += 1
            current += timedelta(days=1)
        best = max(best, length)
    return best


def _speed_count(kind: str, stats: PlayStats) -> int:
    _, low, high, seconds = kind.split(':')
    count = 0
    for puzzle_id, elapsed in stats.best_times_ms.items():
        width = PUZZLE_FACTS.get(puzzle_id, ('', 0))[1]
        # Under a second is not a real solve (imported or restored timings).
        if int(low) <= width <= int(high) and 1000 <= elapsed <= int(seconds) * 1000:
            count += 1
    return count


def mission_count(
    mission: Mission, completions: dict[str, bool], stats: PlayStats | None = None
) -> int:
    stats = stats or PlayStats()
    if mission.kind == 'color':
        count = sum(completions.values())
    elif mission.kind == 'starter':
        count = len(STARTER_IDS.intersection(completions))
    elif mission.kind.startswith('album:'):
        count = len(ALBUM_MEMBERS.get(mission.kind[6:], frozenset()).intersection(completions))
    elif mission.kind.startswith('difficulty:'):
        wanted = mission.kind.split(':', 1)[1]
        count = sum(1 for pid in completions if PUZZLE_FACTS.get(pid, ('',))[0] == wanted)
    elif mission.kind == 'streak':
        count = stats.best_streak
    elif mission.kind.startswith('speed:'):
        count = _speed_count(mission.kind, stats)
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
    "easy25": (("logic_hint", 4), ("row_scanner", 2)),
    "medium25": (("logic_hint", 5), ("error_check", 2)),
    "hard10": (("analysis_lens", 3), ("second_look", 1)),
    "expert1": (("logic_hint", 4), ("analysis_lens", 2)),
    "expert25": (("logic_hint", 10), ("error_check", 5), ("second_look", 3)),
    "streak3": (("logic_hint", 3),),
    "streak7": (("logic_hint", 5), ("error_check", 2)),
    "streak30": (("logic_hint", 12), ("error_check", 6), ("second_look", 4)),
    "fast10": (("row_scanner", 2),),
    "fast20": (("analysis_lens", 2), ("row_scanner", 2)),
    "fast30": (("analysis_lens", 4), ("second_look", 2)),
    **{
        f"album_{name}": (("logic_hint", 6), ("error_check", 3), ("second_look", 2))
        for name in ("animals", "sea", "nature", "food", "home", "vehicles", "sky", "buildings",
                     "play")
    },
}
