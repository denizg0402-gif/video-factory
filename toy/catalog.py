"""Test pictures of the toy studio: blender -b --python toy/catalog.py -- things|people|sets|poses out/"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import actor as A  # noqa: E402
import sets as S  # noqa: E402
import things as O  # noqa: E402
import toy as T  # noqa: E402

what, out = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(out, exist_ok=True)
O.load(json.load(open(os.path.join(HERE, "vocab.json"), encoding="utf-8")))
LOOKS = [dict(gender="male", hat="fedora", hair="short", mustache=True, suit="#2f5fb3", tie="#e9b44c", hat_color="#4f6b3a", skin="#f6d0b2", hair_color="#34261e"),
         dict(gender="male", hat="none", hair="spiky", beard=True, suit="#3b3b48", tie="#d64045", skin="#e2b088", hair_color="#6e4628"),
         dict(gender="male", hat="none", hair="none", glasses=True, suit="#7a2e3a", tie="#ffffff", skin="#b07a56", hair_color="#1c181a"),
         dict(gender="male", hat="top", hair="short", mustache=True, suit="#1f4e5f", tie="#e9b44c", hat_color="#2b2b2b", skin="#ffe4ce", hair_color="#96969b"),
         dict(gender="male", hat="cap", hair="short", suit="#2d6a4f", tie="#ffffff", hat_color="#8c2f2f", skin="#785038", hair_color="#1c181a"),
         dict(gender="male", hat="hardhat", hair="short", suit="#b5651d", tie="#ffffff", hat_color="#f2c430", skin="#e2b088", hair_color="#34261e"),
         dict(gender="male", hat="beanie", hair="short", beard=True, suit="#5b3f8c", tie="#e9b44c", hat_color="#3d5a80", skin="#f6d0b2", hair_color="#c49650"),
         dict(gender="female", hat="none", hair="long", suit="#b5304a", skin="#f6d0b2", hair_color="#6e4628", lips="#c43c50", blouse="#faf4ec", skirt=True),
         dict(gender="female", hat="none", hair="bob", glasses=True, suit="#2f5fb3", skin="#e2b088", hair_color="#1c181a", lips="#aa4646", blouse="#f6d6d0"),
         dict(gender="female", hat="none", hair="bun", suit="#2d6a4f", skin="#785038", hair_color="#1c181a", lips="#c43c50", blouse="#f3e3b0", skirt=True),
         dict(gender="female", hat="none", hair="ponytail", suit="#5b3f8c", skin="#ffe4ce", hair_color="#c49650", lips="#d6606e", tie="#f2b134", blouse="#d8e6f5"),
         dict(gender="male", hat="none", hair="side", glasses=True, mustache=True, suit="#2f5aa8", tie="#e9b23c", skin="#e9b591", hair_color="#5a3520")]


def shoot(name, w, h, s=8):
    T.engine("CYCLES", w, h, s)
    t = time.time()
    bpy.context.scene.render.filepath = os.path.join(os.path.abspath(out), name + ".png")
    bpy.ops.render.render(write_still=True)
    print(f"TIME {name} {time.time() - t:.1f}s", flush=True)


if what == "things":
    names = sorted(set(list(O.SHAPES) + list(O.MODELS)))
    print("NAMES", " ".join(names), flush=True)
    for part in range(0, len(names), 40):
        T.fresh()
        S.build("studio", "day", 1, ("#bfe0f5", "#ffffff"))
        for k, n in enumerate(names[part:part + 40]):
            O.thing(n, 0.8, loc=(-4.05 + (k % 10) * 0.9, -0.6, 3.15 - (k // 10) * 1.02))
        T.camera((0.6, -13, 2.2), (0, -0.6, 2.0), 50, vertical=False)
        bpy.context.scene.camera.data.dof.use_dof = False
        bpy.context.scene.camera.data.lens = 47
        shoot(f"things_{part // 40}", 1700, 800)
elif what == "people":
    T.fresh()
    S.build("studio", "day", 1, ("#ffd9a8", "#ffffff"))
    emos = list(A.MOODS)
    for k, l in enumerate(LOOKS):
        a = A.Actor(l, f"p{k}", k, voice=[0.7 if k % 3 == 0 else 0.0] * 48)
        a.mark(0, pose="down", emo=emos[k % len(emos)], x=-3.3 + (k % 6) * 1.32, y=-0.6 + 1.5 * (k // 6), z=1.55 * (k // 6))
        a.update(1.0)
    T.block((9, 1.6, 1.55), T.mat("#f2b98a", 0.8), loc=(0, 1.3, 0.775), bevel=0.03)
    T.camera((0, -12, 2.5), (0, 0, 1.75), 50, vertical=False)
    bpy.context.scene.camera.data.dof.use_dof = False
    shoot("people", 1700, 960)
elif what == "poses":
    T.fresh()
    S.build("studio", "day", 1, ("#c9e8c4", "#ffffff"))
    for k, n in enumerate(A.POSES):
        a = A.Actor(LOOKS[(k * 5) % 12], f"p{k}", k)
        a.mark(-5, pose=n, emo=list(A.MOODS)[k % 10], x=-4.6 + (k % 7) * 1.53, y=-0.6 + 1.2 * (k // 7), z=1.9 * (2 - k // 7) if k // 7 < 3 else 0)
        a.update(1.0)
        T.block((1.2, 0.8, 0.05), T.mat("#8fbf8a", 0.8), loc=(-4.6 + (k % 7) * 1.53, -0.6 + 1.2 * (k // 7), 1.9 * (2 - k // 7) - 0.02), bevel=0.01)
    T.camera((0, -19, 3.4), (0, 0, 2.75), 50, vertical=False)
    bpy.context.scene.camera.data.dof.use_dof = False
    shoot("poses", 1700, 960)
elif what == "brand":           # the channel's own pictures: profile and banner (YouTube shows 1546x423 in the middle everywhere)
    import acts
    boss = json.load(open(os.path.join(HERE, "boss.json"), encoding="utf-8"))
    T.fresh()
    S.build("studio", "day", 1, ("#f2b134", "#ffd23e"))
    a = A.Actor(boss, "boss", 3)
    a.blinks = []
    a.mark(-3, pose="down", emo="happy", turn=(-9, -2, -4), gaze=(0.15, 0.1))
    a.update(1.0)
    T.camera((0.0, -2.05, 1.62), (0, 0, 1.46), 50)
    bpy.context.scene.camera.data.dof.use_dof = False
    shoot("profile", 1000, 1000, 48)
    T.fresh()
    S.build("city", "warm", 4, ("#3b5fb8", "#ffd23e"))
    who = [(boss, -2.10, -0.75, 1.0, "presenting", "happy", 10)] + [(LOOKS[k], x, y, 0.98, pose, emo, turn) for k, x, y, pose, emo, turn in (
        (3, -3.10, 0.10, "hands_on_hips", "smug", 12), (7, -3.95, -0.25, "wave", "happy", 14), (5, -4.85, 0.15, "thumbs_up", "excited", 16), (8, 3.32, -0.10, "wave", "happy", -12),
        (0, 4.22, 0.15, "arms_up", "excited", -14), (10, 5.08, -0.15, "thumbs_up", "happy", -16), (2, 5.9, 0.2, "flex", "excited", -18), (4, -5.75, -0.1, "arms_up", "happy", 18))]
    for k, (l, x, y, size, pose, emo, turn) in enumerate(who):
        m = A.Actor(l, f"b{k}", k)
        m.blinks = []
        m.mark(-3, pose=pose, emo=emo, x=x, y=y, size=size, turn=(turn, 0, 0), face=turn)
        m.update(1.0)
    T.block((4.15, 0.10, 1.42), T.mat("#1b2440", 0.5, coat=0.3), loc=(0.62, -0.42, 1.45), bevel=0.05)
    acts.sign("BOARDROOM TALES", 0.86, "#ffc21a", loc=(0.62, -0.6, 1.68), deep=0.07)
    acts.sign("TRUE BUSINESS STORIES, EVERY DAY", 0.36, "#ffffff", loc=(0.62, -0.6, 1.06), deep=0.05)
    T.camera((0, -13.2, 1.75), (0, 0, 1.43), 50, vertical=False)
    bpy.context.scene.camera.data.dof.use_dof = False
    shoot("banner", 2560, 1440, 32)
elif what == "flow":            # are the computed pictures between two drawn ones as good as drawn ones?
    import acts
    import numpy as np
    import flow as F
    plan = json.load(open(os.path.join(os.path.dirname(HERE), "tests", "toy_peek_0.json"), encoding="utf-8"))
    base = dict(plan["shots"][0], fps=60, main=plan["main"], rival=plan["rival"], crowd=plan["crowd"], n=150, sec=2.5, at=0.6, festive=False, zoom=None)
    base["voice"] = [0.5 + 0.5 * math.sin(k * 0.35) for k in range(200)]
    print("FLOW helper", bool(F.lib()), flush=True)
    for name, over, t0 in (("run", dict(act="run", chase=True, place="street"), 1.0), ("drop", dict(act="thing", way="drop", name="car", place="garage"), 0.45), ("fight", dict(act="two", how="fight", place="office"), 0.55),
                           ("wave", dict(act="talk", frame="medium", move="orbit", says=[[0.5, "arms_up"]], place="store"), 0.50), ("rain", dict(act="rain", place="money"), 1.0), ("trend", dict(act="trend", up=True, place="studio"), 0.9), ("walk", dict(act="walk", place="street"), 0.7)):
        for gap in (0.05, 0.0667):
            def studio(times, w=720, h=1280, n=6):
                T.fresh()
                move = acts.build(dict(base, **over), True)
                T.engine("CYCLES", w, h, n)
                return F.Flow(move, times, os.path.join(os.path.abspath(out), "tmp"), w, h)  # noqa: B023
            mid = studio([t0, t0 + gap / 2, t0 + gap]).draw(1).rgb
            fl = studio([max(0.0, t0 - gap), t0, t0 + gap, t0 + 2 * gap])
            t3 = time.time()
            a = fl.draw(1)
            t4 = time.time()
            b = fl.draw(2)
            t5 = time.time()
            got = F.mix(a, b, 0.5)
            t6 = time.time()
            err = lambda x: float(abs(x.astype(int) - mid.astype(int)).mean())  # noqa: E731
            straight = -1.0
            if a.to_next is not None:
                an, bp = a.to_next.copy(), b.to_prev.copy()
                a.to_next[:, :, 2:4] = b.to_prev[:, :, 2:4] = 0
                straight = err(F.mix(a, b, 0.5))
                a.to_next, b.to_prev = an, bp
            print(f"FLOW {name} gap {gap}: computed {err(got):.2f}, on straight ways {straight:.2f}, repeated {err(a.rgb):.2f}, crossfade {err(((a.rgb.astype(int) + b.rgb) // 2).astype('uint8')):.2f}; draw {t4 - t3:.1f}s {t5 - t4:.1f}s mix {t6 - t5:.2f}s", flush=True)
            F.save(np.concatenate([got, mid, a.rgb], 1), os.path.join(os.path.abspath(out), f"flow_{name}_{int(gap * 1000)}.jpg"), 92)
    for w_, h_, n in ((1440, 2560, 2), (1440, 2560, 3), (1440, 2560, 4), (1920, 1080, 2), (1920, 1080, 3), (1920, 1080, 4)):     # speed and noise at the size of the film
        T.fresh()
        move = acts.build(dict(base, act="talk", place="store", extras=3), h_ > w_)
        T.engine("CYCLES", w_, h_, n)
        fl = F.Flow(move, [0.4, 0.45, 0.5, 0.55], os.path.join(os.path.abspath(out), "tmp"), w_, h_)
        a = fl.draw(1)
        t1 = time.time()
        b = fl.draw(2, os.path.join(os.path.abspath(out), f"flow_size_{w_}_{n}.jpg"))
        t2 = time.time()
        F.mix(a, b, 0.5)
        print(f"FLOW size {w_}x{h_} samples {n}: {t2 - t1:.1f}s a picture, {time.time() - t2:.2f}s between", flush=True)
elif what == "bench":           # where do the seconds go?
    import acts
    plan = json.load(open(os.path.join(os.path.dirname(HERE), "tests", "toy_peek_1.json"), encoding="utf-8"))
    d = dict(plan["shots"][0], fps=24, main=plan["main"], rival=plan["rival"], crowd=plan["crowd"], act="group", place="store", crowd_emo="excited", n=48)
    T.fresh()
    move = acts.build(d, True)
    sc = bpy.context.scene
    tests = [("full", {}), ("4 samples", {"samples": 4}), ("6 samples", {"samples": 6}), ("1 sample, no denoiser", {"samples": 1, "use_denoising": False}), ("8 samples, no denoiser", {"use_denoising": False}),
             ("denoiser fast", {"denoising_quality": "FAST"}), ("denoiser balanced", {"denoising_quality": "BALANCED"}), ("no adaptive", {"use_adaptive_sampling": False}),
             ("1 glossy", {"glossy_bounces": 1, "max_bounces": 2}), ("light tree", {"use_light_tree": True}), ("spatial splits off, compact", {"debug_use_compact_bvh": True})]
    k = 0
    for name, over in tests:
        T.engine("CYCLES", 864, 1536, 8)
        for a, b in over.items():
            setattr(sc.cycles, a, b)
        times = []
        for q in range(4):
            k += 1
            move(0.02 * k)
            t0 = time.time()
            sc.render.filepath = os.path.join(os.path.abspath(out), f"bench_{tests.index((name, over)):02d}.png")
            bpy.ops.render.render(write_still=True)
            times.append(time.time() - t0)
        print(f"BENCH {name}: first {times[0]:.1f}s, then {sum(times[1:]) / 3:.1f}s", flush=True)
elif what.startswith("acts"):     # acts0..acts3: a quarter of the plays each, upright and wide, with the real drawing engine
    import acts
    import flow as F
    plan = json.load(open(os.path.join(os.path.dirname(HERE), "tests", "toy_peek_0.json"), encoding="utf-8"))
    part = int(what[4:] or 0)
    more = {"thing": dict(name="burger"), "hero": dict(name="car"), "number": dict(value=250, label="STORES", people=True), "money": dict(value=800, prefix="$", label="A MONTH"), "share": dict(value=73, label="OF THE MARKET"),
            "year": dict(value=1974, **{"from": 1970}), "words": dict(words=[["HE", 0.1], ["SAID", 0.4], ["NO", 0.8]]), "two": dict(how="fight"), "desk": dict(name="laptop"), "news": dict(headline="KFC IS SOLD OUT"),
            "bars": dict(points=[["1990", 3.0], ["2000", 9.0], ["2010", 5.0]], title="SALES"), "stamp": dict(word="REJECTED"), "trend": dict(up=False), "make": dict(name="car"), "give": dict(name="contract"), "travel": dict(name="car"),
            "think": dict(name="trophy"), "smash": dict(name="phone"), "eat": dict(name="burger"), "versus": dict(name="burger", name2="pizza"), "trash": dict(name="contract"), "card": dict(title="The Beginning", number=2), "ask": dict(text="Would you have said yes?"),
            "reveal": dict(name="console"), "scales": dict(name="cash", name2="heart"), "empty": dict(name="burger"), "belt": dict(name="sneaker"), "search": dict(name="ring"), "bubble": dict(word="PRICE"), "tv": dict(name="soda"), "climb": dict(name="crown"),
            "loop": dict(name="burger"), "open": dict(name="burger"), "cover": dict(name="burger"), "alone": dict(name="lightbulb"), "door": dict()}
    hats = ["chef", "police", "crown", "cowboy", "hardhat", "top"]
    for k, n in enumerate(sorted(acts.ACTS)):
        if k % 4 != part:
            continue
        for wide in (False, True):
            try:
                T.fresh()
                sec, c = 2.6, S.PASTEL[k % 8]
                d = dict(plan["shots"][0], act=n, fps=60, n=int(sec * 60), sec=sec, at=0.7, seed=k + 3, emo="happy", emo2="amazed", place="studio", set_seed=k, colors=[c, S.PASTEL[(k + 3) % 8]], accent="#ffd23e", mood="day", festive=False,
                         main=dict(LOOKS[k % 12], hat=hats[k % 6]) if k % 2 else plan["main"], rival=plan["rival"], crowd=plan["crowd"], voice=[0.5 + 0.5 * math.sin(q * 0.35) for q in range(int(sec * 60))], **more.get(n, {}))
                for x in ("move", "frame", "gag", "says", "ending", "way", "zoom") + (() if "name" in more.get(n, {}) else ("name",)):
                    d.pop(x, None)
                move = acts.build(d, not wide)
                w, h = (640, 360) if wide else (432, 768)
                T.engine("CYCLES", w, h, 6)
                fl = F.Flow(move, [0.3, 0.35, 1.0, 1.05, 1.1, 1.9, 1.95, 2.0], os.path.join(os.path.abspath(out), "tmp"), w, h)
                pics = [fl.draw(1).rgb, F.mix(fl.draw(3), fl.draw(4), 0.5), fl.draw(6).rgb]
                import numpy as np
                F.save(np.concatenate(pics, 1), os.path.join(os.path.abspath(out), f"act{part}_{n}{'_w' if wide else ''}.jpg"), 90)
                print("ACT", n, "wide" if wide else "tall", len(bpy.data.objects), "objects", flush=True)
            except Exception:  # noqa: BLE001
                import traceback
                print("ACT FAILED", n, wide, traceback.format_exc().replace("\n", " | ")[-700:], flush=True)
elif what.startswith("covers"):   # covers0..covers2: new covers for videos that are out already (tests/covers.json), wide in full size, upright as a small test
    import acts
    plan = json.load(open(os.path.join(os.path.dirname(HERE), "tests", "toy_peek_0.json"), encoding="utf-8"))
    for k, c in enumerate(json.load(open(os.path.join(os.path.dirname(HERE), "tests", "covers.json"), encoding="utf-8"))):
        if k % 3 != int(what[6:] or 0):
            continue
        for wide in ((False,) if c.get("tall") else (True, False)):       # tall: a Short, only upright and in full size
            try:
                T.fresh()
                d = dict(plan["shots"][0], act="cover", fps=60, n=1, sec=1.0, at=0.0, seed=k + 5, emo=c["emo"], place=c["place"], set_seed=k + 2, colors=[S.PASTEL[(3 * k) % 8], S.PASTEL[(3 * k + 3) % 8]], accent="#ffd23e",
                         mood="day" if c["place"] == "studio" else ("day", "warm", "gold")[k % 3], festive=False, name=c["obj"], layout=c["layout"], side=c["side"], main=dict(LOOKS[c["look"]], **({"hat": "none"} if c["layout"] == "hold" else {})), rival=LOOKS[(c["look"] + 5) % 12],
                         crowd=[LOOKS[(c["look"] + q) % 12] for q in (1, 2, 3, 4, 6)], voice=None)
                for x in ("move", "frame", "gag", "says", "ending", "way", "zoom", "pose"):
                    d.pop(x, None)
                acts.build(d, not wide)(0.5)
                shoot(f"cover_{c['id']}{'' if wide or c.get('tall') else '_tall'}", *((1920, 1080, 32) if wide else (1080, 1920, 32) if c.get("tall") else (432, 768, 12)))
            except Exception:  # noqa: BLE001
                import traceback
                print("COVER FAILED", c["id"], wide, traceback.format_exc().replace("\n", " | ")[-700:], flush=True)
elif what == "opens":              # every staging of the first shot, upright and wide
    import acts
    import numpy as np
    import flow as F
    plan = json.load(open(os.path.join(os.path.dirname(HERE), "tests", "toy_peek_0.json"), encoding="utf-8"))
    for k, n in enumerate(("stand", "round", "near", "crowd", "giant", "fall")):
        for wide in (False, True):
            try:
                T.fresh()
                d = dict(plan["shots"][0], act="open" if wide else "loop", scene=n, fps=60, n=132, sec=2.2, at=0.9, seed=k + 3, emo="happy", emo2="amazed", place=("store", "garage", "city", "mall", "studio", "street")[k], set_seed=k, name="burger",
                         colors=[S.PASTEL[k], S.PASTEL[(k + 3) % 8]], accent="#ffd23e", mood="day", festive=False, main=LOOKS[(k * 5) % 12], crowd=LOOKS[:6], voice=[0.5 + 0.5 * math.sin(q * 0.35) for q in range(132)])
                for x in ("move", "frame", "gag", "says", "ending", "way", "zoom"):
                    d.pop(x, None)
                w, h = (640, 360) if wide else (432, 768)
                move = acts.build(d, not wide)
                T.engine("CYCLES", w, h, 6)
                fl = F.Flow(move, [0.0, 0.05, 0.45, 0.5, 1.2, 1.25, 2.0, 2.05], os.path.join(os.path.abspath(out), "tmp"), w, h)
                pics = [fl.draw(q).rgb for q in (0, 2, 4, 6)]
                if not wide:                    # the last shot must end where the first one begins
                    T.fresh()
                    move = acts.build(dict(d, ending=True), True)
                    T.engine("CYCLES", w, h, 6)
                    pics.append(F.Flow(move, [2.1, 2.15, 2.2], os.path.join(os.path.abspath(out), "tmp"), w, h).draw(2).rgb)
                    print("SEAM", n, round(float(np.abs(pics[0].astype(int) - pics[-1]).mean()), 2), flush=True)
                F.save(np.concatenate(pics, 1), os.path.join(os.path.abspath(out), f"open_{n}{'_w' if wide else ''}.jpg"), 90)
            except Exception:  # noqa: BLE001
                import traceback
                print("OPENING FAILED", n, wide, traceback.format_exc().replace("\n", " | ")[-700:], flush=True)
else:                           # sets0..sets3: a quarter of the places each, upright and wide; sets9: the backdrops of the studio
    import places
    moods, part = ["day", "warm", "day", "gold", "day", "night"], int(what[4:] or 0)
    names = [("studio", k) for k in range(8)] if part == 9 else [(n, 3 + k) for k, n in enumerate(list(S.PLACES) + list(places.PLACES2)) if k % 4 == part]
    for k, (n, seed) in enumerate(names):
        for wide in (False, True):
            try:
                T.fresh()
                up = S.build(n, moods[(k + part) % 6] if n not in ("studio", "store") else "day", seed, (S.PASTEL[(k + part) % 8], S.PASTEL[(k + part + 3) % 8]))
                a = A.Actor(LOOKS[(k + 3 * part) % 12], "p", k, voice=[0.6] * 48)
                a.mark(-3, pose=list(A.POSES)[(k * 3) % 17], emo=list(A.MOODS)[k % 10], turn=(8, 0, 0))
                a.update(1.0)
                if up:
                    up(1.0)
                T.camera((0.25, -4.9 if not wide else -4.2, 1.55), (0, 0, 1.45 if not wide else 1.25), 50, vertical=not wide)
                shoot(f"set{part}_{k:02d}_{n}{'_w' if wide else ''}", *((640, 360) if wide else (432, 768)), 8)
            except Exception as e:  # noqa: BLE001
                import traceback
                print("PLACE FAILED", n, traceback.format_exc().replace("\n", " | ")[-600:], flush=True)
