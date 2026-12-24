"""Çeşitlilik defteri - no two videos from the same mould.

YouTube pays less attention (and in the end no money) to channels whose videos are one template with other words ("inauthentic
content"), and viewers get tired of the same face in the same corner. Every video notes in produced.json how it looked ("style":
cover layout, face, opening, place, colours, backdrop); pick() takes what has not been seen for the longest time; report() tells
the studio when a video would be too similar to the last ones."""
import learn

FIELDS = ("cover", "face", "opening", "place", "palette")
REST = 4            # a cover layout, a face, an opening rests for so many videos of its kind


def history(kind=None, items=None):
    items = learn.load() if items is None else items
    return [x.get("style") or {} for x in items if (kind is None or x.get("kind") == kind) and isinstance(x, dict)]


def pick(options, field, kind=None, seed=0, items=None, skip=()):
    """The option that was used least recently (never used first; seed breaks ties)."""
    options = [o for o in options if o not in skip] or list(options)
    past = [s.get(field) for s in history(kind, items)]

    def last(o):
        return max((k for k, v in enumerate(past) if v == o or (isinstance(v, (list, tuple)) and o in v)), default=-1)
    return min(enumerate(options), key=lambda x: (last(x[1]), (x[0] + seed) % len(options)))[1]


def note(style, path=None):
    """Writes the look of the newest video into the log."""
    items = learn.load(path)
    if items:
        items[-1]["style"] = {**(items[-1].get("style") or {}), **style}
        learn.save(items, path)


def report(style, kind=None, items=None):
    """What this video has in common with each of the last ones of its kind: warnings for the studio."""
    items = learn.load() if items is None else items
    past = [x.get("style") for x in items if x.get("kind") == kind and x.get("style")][-(REST + 1):-1]
    out = []
    for s in reversed(past):
        same = [f for f in FIELDS if style.get(f) and style.get(f) == s.get(f)]
        if len(same) >= 4:
            out.append("son videolardan birine çok benziyor (" + ", ".join(same) + ")")
            break
    return out
