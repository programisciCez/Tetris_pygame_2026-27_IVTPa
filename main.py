import random, sys, pygame
import asyncio

pygame.init()
W, H, COLS, ROWS, CELL, BX, BY = 900, 720, 10, 20, 30, 70, 55
DAS, ARR = 0.17, 0.045
SCREEN = pygame.display.set_mode((W, H))
pygame.display.set_caption("NEON TETRIS")
CLOCK = pygame.time.Clock()

BG, PANEL, PANEL_L, GRID = (10, 13, 25), (19, 24, 42), (27, 34, 57), (36, 44, 68)
WHITE, MUTED, ACCENT, DANGER = (238, 243, 255), (137, 149, 178), (104, 232, 220), (255, 104, 135)

fnt = lambda s, b=0: next((pygame.font.SysFont(n, s, bold=bool(b)) for n in ("Avenir Next", "Segoe UI", "DejaVu Sans", "Arial") if pygame.font.SysFont(n, s, bold=bool(b))), pygame.font.Font(None, s))
#fnt = lambda s, b=0: pygame.font.SysFont("Arial", s, bold=bool(b))
FONT, SMALL, TINY, BIG, LOGO = fnt(20, 1), fnt(15), fnt(12), fnt(34, 1), fnt(27, 1)

SHAPES = [
    ([[1, 1, 1, 1]], (75, 220, 235)), ([[1, 1], [1, 1]], (245, 204, 82)),
    ([[0, 1, 0], [1, 1, 1]], (177, 115, 245)), ([[1, 0, 0], [1, 1, 1]], (83, 137, 245)),
    ([[0, 0, 1], [1, 1, 1]], (245, 151, 75)), ([[0, 1, 1], [1, 1, 0]], (93, 218, 145)),
    ([[1, 1, 0], [0, 1, 1]], (239, 100, 133)),
]


def txt(val, font, col, pos, center=False):
    img = font.render(str(val), True, col)
    rect = img.get_rect(**{"center" if center else "topleft": pos})
    SCREEN.blit(img, rect)
    return rect


def rrect(col, rect, r=12, border=None, w=1):
    pygame.draw.rect(SCREEN, col, rect, border_radius=r)
    if border:
        pygame.draw.rect(SCREEN, border, rect, w, border_radius=r)


def draw_arrows(x, y, col, s=11, g=5, cx=None):
    cx = (cx - (4 * s + 3 * g) // 2) if cx is not None else x
    h = max(3, s // 3)
    for i, d in enumerate(("left", "up", "right", "down")):
        ax, mx, my = cx + i * (s + g), cx + i * (s + g) + s // 2, y + s // 2
        pts = {
            "left": [[(ax + s - 1, my), (ax + 1, my)], [(ax + 1 + h, my - h), (ax + 1, my), (ax + 1 + h, my + h)]],
            "right": [[(ax + 1, my), (ax + s - 1, my)], [(ax + s - 1 - h, my - h), (ax + s - 1, my), (ax + s - 1 - h, my + h)]],
            "up": [[(mx, y + s - 1), (mx, y + 1)], [(mx - h, y + 1 + h), (mx, y + 1), (mx + h, y + 1 + h)]],
            "down": [[(mx, y + 1), (mx, y + s - 1)], [(mx - h, y + s - 1 - h), (mx, y + s - 1), (mx + h, y + s - 1 - h)]],
        }[d]
        for p in pts:
            pygame.draw.lines(SCREEN, col, False, p, 2)


def new_piece():
    sh, col = random.choice(SHAPES)
    return {"shape": [r[:] for r in sh], "color": col, "x": COLS // 2 - len(sh[0]) // 2, "y": -1}


def valid(board, p, dx=0, dy=0, shape=None):
    sh = shape if shape is not None else p["shape"]
    return all(
        not cell or (0 <= p["x"] + x + dx < COLS and p["y"] + y + dy < ROWS and not (p["y"] + y + dy >= 0 and board[p["y"] + y + dy][p["x"] + x + dx]))
        for y, row in enumerate(sh) for x, cell in enumerate(row)
    )


def try_rotate(board, p):
    rot = [list(r) for r in zip(*p["shape"][::-1])]
    for dx in (0, -1, 1, -2, 2):
        if valid(board, p, dx=dx, shape=rot):
            p["shape"], p["x"] = rot, p["x"] + dx
            return


def draw_block(x, y, col, s=CELL, ghost=False):
    inner = pygame.Rect(x, y, s, s).inflate(-max(2, s // 12) * 2, -max(2, s // 12) * 2)
    if ghost:
        pygame.draw.rect(SCREEN, col, inner, 2, border_radius=5)
        return
    pygame.draw.rect(SCREEN, tuple(max(0, c // 2) for c in col), inner.move(0, 2), border_radius=5)
    pygame.draw.rect(SCREEN, col, inner, border_radius=5)
    pygame.draw.line(SCREEN, tuple(min(255, c + 35) for c in col), (inner.left + 5, inner.top + 3), (inner.right - 5, inner.top + 3), 2)


def draw_shape(sh, col, ox, oy, s=CELL, ghost=False, check_y=False):
    for y, row in enumerate(sh):
        for x, cell in enumerate(row):
            if cell and (not check_y or (oy - BY) // s + y >= 0):
                draw_block(ox + x * s, oy + y * s, col, s, ghost)


new_state = lambda: {
    "board": [[None] * COLS for _ in range(ROWS)], "cur": new_piece(), "nxt": new_piece(),
    "score": 0, "lines": 0, "level": 1, "paused": False, "over": False,
    "fall": 0.0, "interval": 0.65, "rep": 0.0, "dir": None,
}

st, in_menu, start_btn = new_state(), True, pygame.Rect(335, 445, 230, 52)


def step_piece(hard_dist=0):
    st["score"] += hard_dist * 2
    for y, row in enumerate(st["cur"]["shape"]):
        for x, cell in enumerate(row):
            if cell:
                if st["cur"]["y"] + y < 0:
                    st["over"] = True
                    return
                st["board"][st["cur"]["y"] + y][st["cur"]["x"] + x] = st["cur"]["color"]
    kept = [r for r in st["board"] if any(c is None for c in r)]
    cleared = ROWS - len(kept)
    st["board"] = [[None] * COLS for _ in range(cleared)] + kept
    if cleared:
        st["score"] += {1: 100, 2: 300, 3: 500, 4: 800}.get(cleared, 0) * st["level"]
        st["lines"] += cleared
        st["level"] = st["lines"] // 10 + 1
        st["interval"] = max(0.09, 0.65 - (st["level"] - 1) * 0.05)
    st["cur"], st["nxt"], st["fall"] = st["nxt"], new_piece(), 0.0
    st["over"] = not valid(st["board"], st["cur"])


def draw_ui(gy):
    SCREEN.fill(BG)
    pygame.draw.circle(SCREEN, (17, 31, 48), (850, 35), 115)
    pygame.draw.circle(SCREEN, (15, 26, 42), (20, 690), 150)

    txt("PLAYFIELD", SMALL, MUTED, (BX, 25))
    rrect((13, 17, 31), pygame.Rect(BX, BY, COLS * CELL, ROWS * CELL), 12, GRID, 1)
    for x in range(COLS + 1):
        pygame.draw.line(SCREEN, GRID, (BX + x * CELL, BY), (BX + x * CELL, BY + ROWS * CELL), 1)
    for y in range(ROWS + 1):
        pygame.draw.line(SCREEN, GRID, (BX, BY + y * CELL), (BX + COLS * CELL, BY + y * CELL), 1)
    for y, row in enumerate(st["board"]):
        for x, col in enumerate(row):
            if col:
                draw_block(BX + x * CELL, BY + y * CELL, col)

    draw_shape(st["cur"]["shape"], st["cur"]["color"], BX + st["cur"]["x"] * CELL, BY + gy * CELL, ghost=True, check_y=True)
    draw_shape(st["cur"]["shape"], st["cur"]["color"], BX + st["cur"]["x"] * CELL, BY + st["cur"]["y"] * CELL, check_y=True)

    nrect = txt("NEON", LOGO, WHITE, (430, 52))
    txt("TETRIS", LOGO, ACCENT, (nrect.right + 10, 52))

    for i, (lbl, val) in enumerate([("SCORE", f"{st['score']:06d}"), ("LEVEL", st["level"]), ("LINES", st["lines"])]):
        y = 135 + i * 88
        rrect(PANEL, pygame.Rect(430, y, 390, 76), 12, (39, 48, 73), 1)
        txt(lbl, SMALL, MUTED, (450, y + 13))
        txt(val, BIG, WHITE, (450, y + 34))

    txt("NEXT PIECE", SMALL, MUTED, (430, 410))
    prev = pygame.Rect(430, 438, 180, 112)
    rrect(PANEL_L, prev, 12)
    sh = st["nxt"]["shape"]
    draw_shape(sh, st["nxt"]["color"], prev.centerx - len(sh[0]) * 23 // 2, prev.centery - len(sh) * 23 // 2 + 8, 23)

    txt("CONTROLS", SMALL, MUTED, (635, 410))
    draw_arrows(635, 440, ACCENT, 11, 5)
    txt("MOVE / ROTATE / DROP", TINY, WHITE, (635, 456))
    for i, (k, a) in enumerate([("SPACE", "HARD DROP"), ("P", "PAUSE"), ("R", "RESTART")]):
        txt(k, SMALL, ACCENT, (635, 480 + i * 24))
        txt(a, TINY, WHITE, (710, 483 + i * 24))

    if st["over"] or st["paused"]:
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((5, 8, 18, 185))
        SCREEN.blit(ov, (0, 0))
        rrect(PANEL, pygame.Rect(220, 260, 460, 190), 18, (65, 83, 125), 2)
        if st["over"]:
            txt("GAME OVER", BIG, DANGER, (450, 305), center=True)
            txt(f"FINAL SCORE: {st['score']}", FONT, WHITE, (450, 355), center=True)
            txt("Press R to play again", SMALL, ACCENT, (450, 391), center=True)
        else:
            txt("PAUSED", BIG, ACCENT, (450, 305), center=True)
            txt("Press P to continue", FONT, WHITE, (450, 355), center=True)

    if in_menu:
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((7, 10, 21, 215))
        SCREEN.blit(ov, (0, 0))
        rrect(PANEL, pygame.Rect(210, 165, 480, 390), 20, ACCENT, 2)
        mr = txt("NEON", BIG, WHITE, (356, 225))
        txt("TETRIS", BIG, ACCENT, (mr.right + 12, 225))
        txt("PRESS ENTER OR SPACE TO START", FONT, WHITE, (450, 305), center=True)
        draw_arrows(0, 362, ACCENT, 12, 6, 450)
        txt("Move / Rotate / Soft Drop", SMALL, MUTED, (450, 382), center=True)
        txt("SPACE Hard Drop  •  P Pause  •  R Restart", SMALL, MUTED, (450, 408), center=True)
        rrect(ACCENT, start_btn, 12)
        txt("START GAME", FONT, BG, start_btn.center, center=True)


async def main():
    global st
    global in_menu
    while True:
        #dt = CLOCK.tick(60) / 1000
        # Zapobiegnie dużym skokom czasu gry po chwilowym zawieszeniu karty przeglądarki
        dt = min(CLOCK.tick(60) / 1000, 0.05)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                return
            if in_menu:
                if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and start_btn.collidepoint(ev.pos)) or (
                    ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_SPACE)
                ):
                    st, in_menu = new_state(), False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_r:
                    st = new_state()
                elif not st["over"]:
                    if ev.key == pygame.K_p:
                        st["paused"] = not st["paused"]
                        st["dir"], st["rep"] = None, 0.0
                    elif not st["paused"]:
                        if ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
                            dx = -1 if ev.key == pygame.K_LEFT else 1
                            if valid(st["board"], st["cur"], dx=dx):
                                st["cur"]["x"] += dx
                            st["dir"], st["rep"] = dx, -DAS
                        elif ev.key == pygame.K_UP:
                            try_rotate(st["board"], st["cur"])
                        elif ev.key == pygame.K_SPACE:
                            d = 0
                            while valid(st["board"], st["cur"], dy=1):
                                st["cur"]["y"] += 1
                                d += 1
                            step_piece(d)
            elif ev.type == pygame.KEYUP:
                pr = pygame.key.get_pressed()
                if ev.key == pygame.K_LEFT and st["dir"] == -1:
                    st["dir"], st["rep"] = (1 if pr[pygame.K_RIGHT] else None), -DAS
                elif ev.key == pygame.K_RIGHT and st["dir"] == 1:
                    st["dir"], st["rep"] = (-1 if pr[pygame.K_LEFT] else None), -DAS

        if not in_menu and not st["paused"] and not st["over"]:
            pr = pygame.key.get_pressed()
            if st["dir"] is not None:
                st["rep"] += dt
                while st["rep"] >= ARR:
                    st["rep"] -= ARR
                    if valid(st["board"], st["cur"], dx=st["dir"]):
                        st["cur"]["x"] += st["dir"]
            st["fall"] += dt * (8 if pr[pygame.K_DOWN] else 1)
            if st["fall"] >= st["interval"]:
                st["fall"] = 0.0
                if valid(st["board"], st["cur"], dy=1):
                    st["cur"]["y"] += 1
                    if pr[pygame.K_DOWN]:
                        st["score"] += 1
                else:
                    step_piece()

        gy = st["cur"]["y"]
        while valid(st["board"], st["cur"], dy=gy - st["cur"]["y"] + 1):
            gy += 1

        draw_ui(gy)
        pygame.display.flip()
        await asyncio.sleep(0)

asyncio.run(main())