"""Line-art props for the "lineart" reel style (agent/render/reel2.py).

Original drawings made for this page (no third-party artwork): simple white strokes drawn on
screen with a stroke animation, plus a few strokes in the scene's accent colour. Each prop is
drawn in its own coordinates: origin at the bottom centre, y going up as negative numbers,
about 300 px tall at scale 1. A part is (svg path d, "line" | "accent").

    python3 agent/render/lineart.py catalog OUT.html   -> a page showing every prop (for checks)
"""
import math

# ---------------------------------------------------------------- path helpers


def circle(cx, cy, r):
    return f"M{cx - r},{cy} a{r},{r} 0 1,0 {2 * r},0 a{r},{r} 0 1,0 {-2 * r},0"


def ellipse(cx, cy, rx, ry):
    return f"M{cx - rx},{cy} a{rx},{ry} 0 1,0 {2 * rx},0 a{rx},{ry} 0 1,0 {-2 * rx},0"


def rrect(x0, y0, x1, y1, r):
    return (f"M{x0 + r},{y0} L{x1 - r},{y0} Q{x1},{y0} {x1},{y0 + r} L{x1},{y1 - r} Q{x1},{y1} {x1 - r},{y1} "
            f"L{x0 + r},{y1} Q{x0},{y1} {x0},{y1 - r} L{x0},{y0 + r} Q{x0},{y0} {x0 + r},{y0} Z")


def poly(points, close=True):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return d + (" Z" if close else "")


def star(cx, cy, r1, r2, n=5):
    pts = []
    for k in range(2 * n):
        r = r1 if k % 2 == 0 else r2
        a = -math.pi / 2 + k * math.pi / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return poly(pts)


def rays(cx, cy, r0, r1, n, start=0.0):
    out = []
    for k in range(n):
        a = start + 2 * math.pi * k / n
        out.append(f"M{cx + r0 * math.cos(a):.1f},{cy + r0 * math.sin(a):.1f} "
                   f"L{cx + r1 * math.cos(a):.1f},{cy + r1 * math.sin(a):.1f}")
    return " ".join(out)


L, A, F = "line", "accent", "fill"   # F: a filled shape (shirt colour), fades in after the strokes

# ---------------------------------------------------------------- stick figures
HEAD = circle(0, -318, 34)
BODY = "M0,-284 L0,-150"
LEGS = "M0,-150 L-36,0 M0,-150 L36,0"


def person(arms, legs=LEGS, extra=()):
    return [(HEAD, L), (BODY, L), (arms, L), (legs, L), *extra]


# footballer: the same stick figure in a plain shirt (colour from the art item's "kit", number written on it
# by reel2.py); no crest, no sponsor, no real kit design
SHIRT = ("M-24,-286 Q0,-274 24,-286 L62,-262 L50,-222 L34,-230 L34,-158 L-34,-158 L-34,-230 L-50,-222 "
         "L-62,-262 Z")
PLAYER_LEGS = "M-14,-158 L-34,0 M14,-158 L34,0"
SHIRT_NUM_Y = -196      # baseline of the number on the shirt


def player(arms, legs=PLAYER_LEGS):
    return [(SHIRT, F), (HEAD, L), (SHIRT, L), (arms, L), (legs, L)]


PROPS = {
    "person": person("M0,-250 L-42,-168 M0,-250 L42,-168"),
    "person-walk": person("M0,-250 L-46,-182 M0,-250 L38,-186", "M0,-150 L-44,0 M0,-150 L22,-72 L50,-8"),
    "person-run": person("M0,-250 L-50,-206 L-30,-164 M0,-250 L56,-282", "M0,-150 L-54,-32 L-82,-42 M0,-150 L40,-62 L72,0"),
    "person-cheer": person("M0,-250 L-54,-332 M0,-250 L54,-332"),
    "person-point": person("M0,-250 L-42,-168 M0,-250 L96,-264", extra=[("M112,-276 L132,-288 M114,-258 L136,-258", A)]),
    "person-think": person("M0,-250 L-42,-168 M0,-250 L38,-206 L16,-284",
                           extra=[(circle(56, -356, 8), A), (circle(80, -386, 12), A)]),
    "person-phone": person("M0,-250 L-42,-168 M0,-250 L42,-210 L30,-282",
                           extra=[(rrect(16, -316, 46, -266, 6), A)]),
    "person-sad": person("M0,-250 L-20,-160 M0,-250 L20,-160", extra=[("M-12,-296 Q0,-306 12,-296", A)]),
    "person-sit": [(HEAD, L), ("M0,-284 L0,-150", L), ("M0,-250 L56,-196", L),
                   ("M0,-150 L74,-150 L74,0", L), ("M-24,-262 L-24,0 M-24,-150 L96,-150 M90,-150 L90,0", A)],
    "crowd": [(circle(-120, -250, 26), L), ("M-120,-224 L-120,-120 M-120,-200 L-160,-150 M-120,-200 L-80,-150", L),
              (circle(0, -280, 30), L), ("M0,-250 L0,-130 M0,-225 L-46,-300 M0,-225 L46,-300", L),
              (circle(120, -250, 26), L), ("M120,-224 L120,-120 M120,-200 L80,-150 M120,-200 L160,-150", L),
              ("M-150,-120 L150,-120", A)],
    "player": player("M-56,-246 L-84,-176 M56,-246 L84,-176"),
    "player-cheer": player("M-56,-246 L-92,-322 M56,-246 L92,-322"),
    "player-run": player("M-56,-246 L-88,-210 L-70,-170 M56,-246 L98,-282",
                         "M-14,-158 L-58,-42 L-86,-52 M14,-158 L50,-72 L80,-8"),
    # ------------------------------------------------------------ money, prices, fuel
    "gas-pump": [(rrect(-70, -280, 70, 0, 16), L), (rrect(-44, -246, 44, -186, 6), A),
                 ("M70,-206 C126,-206 126,-128 108,-96 L108,-44", L), (rrect(92, -46, 124, -10, 5), L),
                 ("M0,-152 C-20,-124 -20,-104 0,-98 C20,-104 20,-124 0,-152 Z", A), ("M-96,0 L96,0", L)],
    "car": [("M-155,-40 L-155,-82 Q-155,-96 -140,-99 L-92,-106 L-56,-150 Q-48,-158 -38,-158 L50,-158 "
             "Q62,-158 70,-150 L110,-106 L142,-100 Q157,-97 157,-82 L157,-40 Z", L),
            ("M-42,-146 L-64,-112 L18,-112 L18,-146 Z M34,-146 L34,-112 L96,-112 L66,-146 Z", L),
            (circle(-86, -40, 28), A), (circle(96, -40, 28), A)],
    "coin": [(circle(0, -60, 58), A), (circle(0, -60, 40), L), ("M0,-86 L0,-34", L)],
    "coins": [(ellipse(0, -30, 70, 22), A), ("M-70,-30 L-70,-60 M70,-30 L70,-60", A), (ellipse(0, -60, 70, 22), A),
              ("M-70,-60 L-70,-90 M70,-60 L70,-90", A), (ellipse(0, -90, 70, 22), A)],
    "wallet": [(rrect(-110, -170, 110, 0, 20), L), ("M110,-112 L42,-112 Q26,-112 26,-92 L26,-72 Q26,-52 42,-52 L110,-52", L),
               (circle(56, -82, 8), A), ("M-84,-170 L-62,-214 L72,-198 L62,-170", A)],
    "bill": [(rrect(-120, -130, 120, -10, 10), L), (circle(0, -70, 30), A),
             ("M-100,-110 L-80,-110 M80,-30 L100,-30", L)],
    "price-tag": [("M-110,-90 L-50,-150 L110,-150 L110,-30 L-50,-30 Z", L), (circle(-50, -90, 12), A),
                  ("M-10,-112 L70,-112 M-10,-68 L50,-68", A)],
    "shopping-bag": [("M-90,-180 L90,-180 L110,0 L-110,0 Z", L), ("M-40,-180 Q-40,-246 0,-246 Q40,-246 40,-180", A)],
    "arrow-down": [("M0,-280 L0,-24 M-62,-86 L0,-24 L62,-86", A)],
    "arrow-up": [("M0,-24 L0,-280 M-62,-218 L0,-280 L62,-218", A)],
    "chart-down": [("M-130,-270 L-130,0 L150,0", L), ("M-110,-230 L-50,-166 L0,-186 L60,-96 L124,-40", A),
                   ("M96,-40 L124,-40 L120,-70", A)],
    "chart-up": [("M-130,-270 L-130,0 L150,0", L), ("M-110,-40 L-50,-104 L0,-84 L60,-174 L124,-230", A),
                 ("M96,-230 L124,-230 L120,-200", A)],
    # ------------------------------------------------------------ time, info
    "calendar": [(rrect(-110, -200, 110, 0, 14), L), ("M-110,-150 L110,-150", L), ("M-56,-226 L-56,-178 M56,-226 L56,-178", L),
                 ("M-80,-110 L-44,-110 M-14,-110 L22,-110 M-80,-60 L-44,-60 M-14,-60 L22,-60", L),
                 (rrect(50, -122, 90, -48, 8), A)],
    "clock": [(circle(0, -120, 110), L), ("M0,-120 L0,-192 M0,-120 L52,-120", A),
              ("M0,-226 L0,-210 M0,-30 L0,-14 M-106,-120 L-90,-120 M90,-120 L106,-120", L)],
    "phone": [(rrect(-66, -270, 66, 0, 20), L), ("M-20,-248 L20,-248", L), (circle(0, -24, 8), L),
              ("M-40,-206 L40,-206 M-40,-170 L22,-170 M-40,-134 L32,-134", A)],
    "laptop": [(rrect(-112, -226, 112, -66, 12), L), ("M-152,-48 L152,-48 L130,-16 L-130,-16 Z", L),
               ("M-70,-180 L40,-180 M-70,-146 L70,-146 M-70,-112 L10,-112", A)],
    "tv": [(rrect(-132, -236, 132, -56, 14), L), ("M-44,0 L0,-56 L44,0", L), ("M-22,-178 L-22,-114 L32,-146 Z", A)],
    "megaphone": [("M-92,-152 L-40,-152 L82,-214 L82,-30 L-40,-92 L-92,-92 Z", L), ("M-62,-92 L-50,-30", L),
                  ("M106,-152 Q128,-122 106,-92 M128,-174 Q160,-122 128,-70", A)],
    "bubble": [("M-120,-224 L120,-224 Q142,-224 142,-202 L142,-104 Q142,-82 120,-82 L-18,-82 L-62,-30 L-52,-82 "
                "L-120,-82 Q-142,-82 -142,-104 L-142,-202 Q-142,-224 -120,-224 Z", L),
               ("M-60,-153 L-58,-153 M0,-153 L2,-153 M60,-153 L62,-153", A)],
    "newspaper": [(rrect(-130, -220, 130, 0, 10), L), ("M-104,-186 L104,-186", A),
                  ("M-104,-146 L-10,-146 M-104,-116 L-10,-116 M-104,-86 L-10,-86 M-104,-56 L104,-56 M-104,-28 L60,-28", L),
                  (rrect(14, -150, 104, -80, 6), L)],
    "question": [("M-54,-206 Q-54,-266 0,-266 Q58,-266 58,-208 Q58,-170 16,-150 Q0,-140 0,-108 M0,-50 L0,-48", A)],
    "exclaim": [("M0,-266 L0,-110 M0,-50 L0,-48", A)],
    "check": [("M-74,-124 L-22,-72 L84,-196", A)],
    "cross": [("M-64,-186 L64,-58 M64,-186 L-64,-58", A)],
    "bulb": [("M0,-262 C-72,-262 -88,-170 -42,-130 L-36,-90 L36,-90 L42,-130 C88,-170 72,-262 0,-262 Z", L),
             ("M-30,-68 L30,-68 M-22,-46 L22,-46", L), (rays(0, -190, 104, 132, 7, -math.pi), A)],
    "heart": [("M0,-30 C-120,-112 -82,-232 0,-172 C82,-232 120,-112 0,-30 Z", A)],
    "star": [(star(0, -120, 110, 46), A)],
    "pin": [("M0,0 C-20,-60 -76,-100 -76,-160 A76,76 0 1,1 76,-160 C76,-100 20,-60 0,0 Z", L), (circle(0, -160, 26), A)],
    "globe": [(circle(0, -130, 120), L), (ellipse(0, -130, 52, 120), L), ("M-120,-130 L120,-130 M-100,-196 L100,-196 M-100,-64 L100,-64", A)],
    "warning": [("M0,-260 L140,-20 L-140,-20 Z", L), ("M0,-180 L0,-100 M0,-62 L0,-60", A)],
    # ------------------------------------------------------------ sport, culture, life
    "ball": [(circle(0, -92, 92), L), (poly([(30 * math.cos(-math.pi / 2 + k * 2 * math.pi / 5),
                                             -92 + 30 * math.sin(-math.pi / 2 + k * 2 * math.pi / 5)) for k in range(5)]), A),
             (rays(0, -92, 30, 92, 5, -math.pi / 2), L)],
    "trophy": [("M-70,-262 L70,-262 L60,-172 Q50,-122 0,-112 Q-50,-122 -60,-172 Z", L),
               ("M-68,-242 Q-116,-242 -110,-196 Q-104,-166 -62,-172 M68,-242 Q116,-242 110,-196 Q104,-166 62,-172", L),
               ("M0,-112 L0,-62", L), ("M-50,-62 L50,-62 L60,0 L-60,0 Z", L), (star(0, -200, 26, 11), A)],
    "goal": [("M-160,0 L-160,-170 L160,-170 L160,0", L),
             ("M-100,-170 L-110,0 M-40,-170 L-44,0 M40,-170 L44,0 M100,-170 L110,0 M-160,-110 L160,-110 M-160,-55 L160,-55", A)],
    "stadium": [("M-180,-40 Q0,-8 180,-40 L196,-150 Q0,-108 -196,-150 Z", L), ("M-196,-150 L-206,-236 M196,-150 L206,-236", L),
                (circle(-206, -248, 12), A), (circle(206, -248, 12), A), ("M-120,-80 Q0,-60 120,-80", A)],
    "medal": [("M-40,-260 L0,-170 L40,-260", L), (circle(0, -110, 62), A), (star(0, -110, 30, 13), L)],
    "clapper": [(rrect(-112, -152, 112, 0, 8), L), ("M-112,-152 L-100,-212 L112,-192 L112,-152", L),
                ("M-70,-208 L-52,-152 M-10,-202 L8,-152 M50,-196 L68,-152", A)],
    "music": [(circle(-30, -42, 30), L), (circle(52, -72, 30), L), ("M0,-42 L0,-222 L82,-252 L82,-72", L),
              ("M0,-182 L82,-212", A)],
    "grad-cap": [("M-142,-162 L0,-222 L142,-162 L0,-102 Z", L), ("M-82,-136 L-82,-70 Q0,-30 82,-70 L82,-136", L),
                 ("M142,-162 L142,-90", A), (circle(142, -80, 10), A)],
    "book": [("M0,-40 Q-60,-70 -130,-50 L-130,-220 Q-60,-240 0,-210 Q60,-240 130,-220 L130,-50 Q60,-70 0,-40 Z", L),
             ("M0,-210 L0,-40", A)],
    "house": [("M-100,0 L-100,-142 L100,-142 L100,0 Z", L), ("M-126,-130 L0,-242 L126,-130", L),
              ("M-26,0 L-26,-82 L26,-82 L26,0", A), (rrect(46, -118, 82, -82, 4), L)],
    "building": [(rrect(-90, -300, 90, 0, 6), L),
                 (" ".join(f"M{x},{y} L{x + 26},{y}" for y in range(-262, -40, 44) for x in (-60, -12, 36)), A),
                 ("M-20,0 L-20,-40 L20,-40 L20,0", L)],
    "plane": [("M-142,-62 L112,-62 Q152,-62 152,-46 Q152,-30 112,-30 L-120,-30 L-150,-72 Z", L),
              ("M-6,-46 L-60,30 L-28,30 L44,-46", L), ("M-120,-30 L-146,-112 L-116,-112 L-80,-62", A)],
    "bus": [(rrect(-172, -204, 172, -42, 22), L), ("M-140,-176 L-60,-176 L-60,-118 L-140,-118 Z M-36,-176 L44,-176 L44,-118 "
                                                     "L-36,-118 Z M68,-176 L144,-176 L144,-118 L68,-118 Z", L),
            (circle(-96, -42, 26), A), (circle(100, -42, 26), A)],
    "sun": [(circle(0, -140, 62), A), (rays(0, -140, 86, 118, 8), A)],
    "cloud-rain": [("M-102,-122 Q-112,-182 -52,-182 Q-30,-232 30,-212 Q92,-222 92,-162 Q132,-152 112,-122 Z", L),
                   ("M-60,-92 L-76,-40 M-10,-92 L-26,-40 M40,-92 L24,-40", A)],
    "snowflake": [(rays(0, -130, 0, 110, 6, math.pi / 2), L), (rays(0, -130, 50, 62, 6, math.pi / 2), A)],
    "thermometer": [("M-16,-262 L-16,-84 A36,36 0 1,0 16,-84 L16,-262 Q16,-282 0,-282 Q-16,-282 -16,-262 Z", L),
                    ("M0,-210 L0,-60", A)],
    "gift": [(rrect(-110, -150, 110, 0, 8), L), ("M-126,-150 L126,-150 L126,-196 L-126,-196 Z", L), ("M0,-196 L0,0", A),
             ("M0,-196 Q-60,-270 -70,-210 Q-60,-196 0,-196 Q60,-270 70,-210 Q60,-196 0,-196", A)],
    "rocket": [("M0,-300 Q60,-240 50,-110 L-50,-110 Q-60,-240 0,-300 Z", L), (circle(0, -210, 20), A),
               ("M-50,-160 L-90,-90 L-50,-110 M50,-160 L90,-90 L50,-110", L), ("M-24,-90 L0,-30 L24,-90", A)],
    "battery": [(rrect(-130, -140, 110, -30, 14), L), ("M110,-104 L128,-104 L128,-66 L110,-66", L),
                ("M-110,-120 L-110,-50 M-80,-120 L-80,-50 M-50,-120 L-50,-50", A)],
    # ------------------------------------------------------------ more props (13/12/2026)
    "search": [(circle(-24, -176, 74), L), ("M30,-122 L112,-40", L), ("M-74,-196 Q-66,-232 -30,-240", A)],
    "bolt": [(poly([(36, -300), (-62, -140), (0, -140), (-36, 0), (78, -176), (14, -176), (64, -300)]), A)],
    "fire": [("M0,0 C-92,-8 -104,-118 -44,-188 C-36,-130 -14,-118 -2,-122 C-14,-182 18,-252 62,-292 "
              "C60,-220 112,-170 102,-90 C96,-30 60,0 0,0 Z", L),
             ("M2,-22 C-40,-30 -42,-84 -10,-112 C0,-82 32,-72 32,-42 C32,-28 22,-22 2,-22 Z", A)],
    "crown": [("M-124,-40 L-136,-206 L-62,-128 L0,-236 L62,-128 L136,-206 L124,-40 Z", L), ("M-124,-74 L124,-74", L),
              (circle(0, -150, 14), A), (circle(-136, -218, 10), A), (circle(136, -218, 10), A)],
    "gamepad": [("M-96,-176 L96,-176 Q156,-176 160,-110 Q164,-30 112,-34 Q84,-36 66,-78 L-66,-78 Q-84,-36 -112,-34 "
                 "Q-164,-30 -160,-110 Q-156,-176 -96,-176 Z", L), ("M-112,-128 L-64,-128 M-88,-152 L-88,-104", L),
                (circle(70, -140, 11), A), (circle(104, -116, 11), A)],
    "ticket": [("M-150,-190 L150,-190 L150,-150 Q126,-128 150,-106 L150,-66 L-150,-66 L-150,-106 Q-126,-128 -150,-150 Z", L),
               ("M-70,-178 L-70,-160 M-70,-138 L-70,-120 M-70,-98 L-70,-80", A), (star(42, -128, 34, 15), A)],
    "camera": [(rrect(-134, -196, 134, -30, 20), L), ("M-62,-196 L-42,-234 L42,-234 L62,-196", L),
               (circle(0, -112, 54), L), (circle(0, -112, 26), A), (circle(96, -166, 8), A)],
    "headphones": [("M-104,-60 L-104,-150 A104,104 0 0,1 104,-150 L104,-60", L), (rrect(-128, -132, -76, -30, 16), A),
                   (rrect(76, -132, 128, -30, 16), A)],
    "speech": [("M-150,-250 L60,-250 Q80,-250 80,-230 L80,-140 Q80,-120 60,-120 L-60,-120 L-100,-80 L-94,-120 "
                "L-150,-120 Q-170,-120 -170,-140 L-170,-230 Q-170,-250 -150,-250 Z", L),
               ("M-20,-196 L150,-196 Q170,-196 170,-176 L170,-86 Q170,-66 150,-66 L110,-66 L120,-28 L76,-66 "
                "L-20,-66 Q-40,-66 -40,-86", A)],
}

# a second pose for a 2-step walk cycle when the item has "move": {part index: other path}
GAIT = {
    "person-walk": {2: "M0,-250 L-38,-186 M0,-250 L46,-182", 3: "M0,-150 L-22,-74 L-44,-8 M0,-150 L42,0"},
    "person-run": {2: "M0,-250 L50,-212 L32,-170 M0,-250 L-48,-276", 3: "M0,-150 L-4,0 M0,-150 L40,-82 L20,-24"},
    "player-run": {4: "M-14,-158 L-10,0 M14,-158 L54,-88 L32,-28"},
}
GAIT_STEP = {"person-walk": 0.2, "person-run": 0.13, "player-run": 0.13}


def top_y(name: str) -> float:
    """Top of a prop (for the name tag above it): the head of the figures, else from its height."""
    if name.startswith(("person", "player")) and name != "person-sit":
        return -352
    return 2 * CENTER_Y.get(name, -150) if name in CENTER_Y else -300

# vertical centre of each prop (for spins and pulses), from its drawing height
CENTER_Y = {name: -150 for name in PROPS}
CENTER_Y.update({"coin": -60, "clock": -120, "ball": -92, "sun": -140, "snowflake": -130, "globe": -130,
                 "star": -120, "medal": -110, "ground": 0, "heart": -110, "check": -130, "cross": -122,
                 "search": -150, "crown": -130, "gamepad": -110, "ticket": -128, "camera": -120, "headphones": -110})


def prop_svg(name: str, line: str, accent: str, uid: str, fill: str = None) -> str:
    """The prop's strokes, each normalised to pathLength 1 for the draw-on animation."""
    parts = PROPS.get(name)
    if parts is None:
        raise KeyError(name)
    out = []
    alt = GAIT.get(name, {})
    for k, (d, kind) in enumerate(parts):
        if kind == F:
            out.append(f"<path class='fl' d='{d}' fill='{fill or accent}' stroke='none' opacity='0'/>")
            continue
        col = accent if kind == A else line
        extra = f" data-d='{d}' data-alt='{alt[k]}'" if k in alt else ""
        out.append(f"<path class='ln' d='{d}'{extra} pathLength='1' fill='none' stroke='{col}' stroke-width='7' "
                   f"stroke-linecap='round' stroke-linejoin='round' stroke-dasharray='1 1' stroke-dashoffset='1'/>")
    return "".join(out)


def catalog_html() -> str:
    cells = []
    for name in PROPS:
        inner = "".join(
            f"<path d='{d}' fill='#C8102E' stroke='none'/>" if k == F else
            f"<path d='{d}' fill='none' stroke='{'#F07D1A' if k == A else '#EEF0F6'}' stroke-width='7' "
            f"stroke-linecap='round' stroke-linejoin='round'/>" for d, k in PROPS[name])
        cells.append(f"<div class='c'><svg viewBox='-260 -380 520 420' width='260' height='210'>{inner}</svg>"
                     f"<div class='n'>{name}</div></div>")
    return ("<!doctype html><html><head><meta charset='utf-8'><style>body{margin:0;background:#11131C;"
            "font:16px sans-serif;color:#ccc;display:flex;flex-wrap:wrap;width:1600px}.c{width:266px;text-align:center;"
            "padding:6px 0}.n{margin-top:2px}</style></head><body>" + "".join(cells) + "</body></html>")


if __name__ == "__main__":
    import pathlib
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "catalog":
        pathlib.Path(sys.argv[2]).write_text(catalog_html(), "utf-8")
        print(f"{len(PROPS)} props -> {sys.argv[2]}")
    else:
        sys.exit(__doc__)
