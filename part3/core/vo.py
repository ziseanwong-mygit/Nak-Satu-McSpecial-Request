"""Voice-over lookup: which recorded clip belongs to a dialogue line.

A clip's name comes from the speaker plus a short hash of the chosen voice and the exact line text, e.g.
"vo_xue_xian_3f2a9c1e04". tools/make_vo.py writes the clips with the same rule into assets/vo,
so the dialogue engine finds them automatically: no scene code names a clip, and editing a
line in dialogue.json simply means that line has no clip until make_vo.py is run again.
"""
import hashlib
import re
from .. import config as C


def vo_id(speaker: str, text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", speaker.lower()).strip("_")
    voice = C.VO_CAST.get(speaker, "")           # the voice is part of the name: a new voice = new clips
    digest = hashlib.md5(f"{voice}|{text.strip()}".encode("utf-8")).hexdigest()[: C.VO_HASH_LEN]
    return f"vo_{slug}_{digest}"


def is_voiced(speaker: str, text: str) -> bool:
    """Voiced only if the character has a voice in VO_CAST (empty it to switch them back to blips).
    Narrator stays text-only (Sean's decision, 13 Nov); lines without letters ("...") are never voiced."""
    return (speaker not in C.VO_SKIP_SPEAKERS and bool(C.VO_CAST.get(speaker))
            and any(ch.isalpha() for ch in text))


def find_clip(speaker: str, text: str) -> str | None:
    """Clip id if a recorded file exists for this line, else None (then talk blips are used)."""
    if not C.VO_ENABLED or not is_voiced(speaker, text):
        return None
    name = vo_id(speaker, text)
    for ext in (".mp3", ".wav", ".ogg"):
        if (C.VO_DIR / f"{name}{ext}").exists():
            return name
    return None
