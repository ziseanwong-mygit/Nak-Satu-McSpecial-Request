"""Voice the dialogue with edge-tts (Microsoft neural voices) into assets/vo/*.mp3.

    pip install edge-tts                 (needs internet while it runs)
    python tools/make_vo.py --audition   1) one sample per character in every candidate voice
                                            -> assets/vo/_audition/<character>/<voice>.mp3
    (type the voice you like for each character into VO_CAST in part3/config.py)
    python tools/make_vo.py              2) voice every character line (about 3 minutes)
    python tools/make_vo.py --list       show what would be voiced, make nothing

Each clip is named by speaker + a hash of the exact text (part3/core/vo.py), so the game finds it
automatically, and re-running only makes clips for new or edited lines. The Narrator stays text
only (VO_SKIP_SPEAKERS). Clips that no longer match any line are deleted with --prune.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from part3 import config as C                      # noqa: E402
from part3.core.vo import vo_id, is_voiced         # noqa: E402

PARALLEL = 4                                       # clips generated at the same time


def dialogue_lines():
    """Every {"s": speaker, "t": text} in dialogue.json that should be voiced, without duplicates."""
    data = json.loads(C.DIALOGUE_JSON.read_text(encoding="utf-8"))
    seen, out = set(), []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("s"), str) and isinstance(node.get("t"), str):
                key = (node["s"], node["t"].strip())
                if is_voiced(*key) and key not in seen:
                    seen.add(key)
                    out.append(key)
                return
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(data)
    for key, spk in C.VO_EXTRA_KEYS.items():     # keys whose lines are plain strings (e.g. the S3 shouts)
        node = data.get(key, [])
        for text in ([node] if isinstance(node, str) else node):
            k = (spk, text.strip())
            if is_voiced(*k) and k not in seen:
                seen.add(k)
                out.append(k)
    return out


async def speak(text, voice, style, path):
    import edge_tts
    path.parent.mkdir(parents=True, exist_ok=True)
    tts = edge_tts.Communicate(text, voice, rate=style.get("rate", "+0%"), pitch=style.get("pitch", "+0Hz"))
    await tts.save(str(path))


async def run_jobs(jobs):
    sem = asyncio.Semaphore(PARALLEL)
    done = 0

    async def one(job):
        nonlocal done
        text, voice, style, path = job
        async with sem:
            for attempt in range(3):
                try:
                    await speak(text, voice, style, path)
                    break
                except Exception as e:                  # flaky network: retry, then report and go on
                    if attempt == 2:
                        print(f"  FAILED {path.name}: {e}")
        done += 1
        print(f"  [{done}/{len(jobs)}] {path.name}")
    await asyncio.gather(*(one(j) for j in jobs))


def audition(lines):
    first = {}
    for spk, text in lines:
        first.setdefault(spk, text)
    jobs = [(text, voice, C.VO_STYLE.get(spk, {}), C.VO_DIR / "_audition" / spk.replace(" ", "_") / f"{voice}.mp3")
            for spk, text in first.items() for voice in C.VO_CANDIDATES]
    print(f"Audition: {len(first)} characters x {len(C.VO_CANDIDATES)} voices")
    asyncio.run(run_jobs(jobs))
    print(f"\nListen in {C.VO_DIR / '_audition'}, then fill VO_CAST in part3/config.py and run this script again.")


def generate(lines, prune):
    jobs, skipped, wanted = [], set(), set()
    for spk, text in lines:
        voice = C.VO_CAST.get(spk, "")
        if not voice:
            skipped.add(spk)
            continue
        name = vo_id(spk, text)
        wanted.add(name)
        path = C.VO_DIR / f"{name}.mp3"
        if not path.exists():
            jobs.append((text, voice, C.VO_STYLE.get(spk, {}), path))
    if skipped:
        print("No voice chosen yet (keeps blips):", ", ".join(sorted(skipped)))
    print(f"{len(jobs)} new clips to make, {len(wanted) - len(jobs)} already up to date")
    if jobs:
        asyncio.run(run_jobs(jobs))
    if prune:
        for p in C.VO_DIR.glob("vo_*.mp3"):
            if p.stem not in wanted:
                p.unlink()
                print("  pruned", p.name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audition", action="store_true", help="sample every candidate voice per character")
    ap.add_argument("--list", action="store_true", help="print the lines that would be voiced")
    ap.add_argument("--prune", action="store_true", help="delete clips of lines that no longer exist")
    a = ap.parse_args()
    lines = dialogue_lines()
    if a.list:
        for spk, text in lines:
            print(f"{vo_id(spk, text)}  {spk}: {text}")
        print(len(lines), "lines")
    elif a.audition:
        audition(lines)
    else:
        generate(lines, a.prune)


if __name__ == "__main__":
    main()
