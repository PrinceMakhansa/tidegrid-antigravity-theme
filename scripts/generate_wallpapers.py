"""
Tidegrid v2.1 — Realistic Hydrodynamic ASCII Fish Physics Engine
- Distinct real fish species colors:
    * Goldfish (luminous tangerine-orange + sunlit pale-gold fins)
    * Kohaku Koi (pearl-white + bold vermilion-crimson patches)
    * Regal Blue Tang (rich royal cobalt blue + bright canary-yellow caudal tail)
    * Tropical Turquoise-Coral Fish (vivid reef teal-emerald + warm coral fin tips)
    * Calico Sanke Koi (warm cream-gold + tangerine & charcoal sumi markings)
- Realistic unhurried swimming physics:
    * Calm 12-second seamless loop (144 frames @ 12 fps, ~1.2 cells/frame)
    * Kick-and-glide speed modulation synced to lazy tail strokes (~0.4 Hz)
    * 18-node distance-constrained flexible spine + travelling lateral wave
    * Relaxed Reynolds Boid schooling minnows with big-fish avoidance
    * 2D Laplacian-diffusing aqua water wakes + gentle underwater caustics
- 100% grid-locked 8x8 squared ASCII rasterization with CascadiaMono glyphs
"""
import math
import os
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(REPO_ROOT, "assets")
SCRATCH_DIR = SCRIPT_DIR
os.makedirs(OUT_DIR, exist_ok=True)

CELL = 8  # Crisp 8x8 squared ASCII grid cells
FONT_CANDIDATES = [
    # Windows
    r"C:\Windows\Fonts\CascadiaMono.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    # macOS
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/SFNSMono.ttf",
    "/Library/Fonts/Courier New Bold.ttf",
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-B.ttf",
]


def load_glyph_sprites(cell_size=CELL):
    font_path = next((p for p in FONT_CANDIDATES if os.path.isfile(p)), None)
    font = ImageFont.truetype(font_path, 7) if font_path else ImageFont.load_default()
    chars = list(".'`,:;t%SX8#@o-~·°")
    sprites = {}
    for ch in chars:
        im = Image.new("L", (cell_size, cell_size), 0)
        dr = ImageDraw.Draw(im)
        bbox = dr.textbbox((0, 0), ch, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        ox = (cell_size - tw) / 2.0 - bbox[0] + 0.5
        oy = (cell_size - th) / 2.0 - bbox[1] + 0.5
        dr.text((ox, oy), ch, fill=255, font=font)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        sprites[ch] = np.clip(arr * 1.25, 0.0, 1.0)
    return sprites


def cell_hash_grid(cols, rows, seed=0):
    xs = np.arange(cols, dtype=np.uint32)[None, :]
    ys = np.arange(rows, dtype=np.uint32)[:, None]
    n = (xs * np.uint32(374761393) + ys * np.uint32(668265263) + np.uint32((seed * 1442695041) & 0xFFFFFFFF))
    n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
    n = (n ^ (n >> np.uint32(16))) & np.uint32(0xFFFF)
    return n.astype(np.float32) / 65535.0


class RealFish:
    """
    Realistic normal fish with 18-node elastic spine, calm kick-and-glide speed
    rhythm, lazy sinusoidal tail beats, and authentic multi-tone species coloration.
    """
    def __init__(self, cfg, cols, rows, total_frames):
        self.cols = cols
        self.rows = rows
        self.total_frames = total_frames
        self.length = cfg["length"]
        self.width_scale = cfg["width"]
        self.species = cfg["species"]
        self.palette = cfg["palette"]  # dict of rgb arrays: body, accent, fin, spot
        self.seed = cfg["seed"]
        self.path_cfg = cfg["path"]
        self.tail_cycles = cfg["tail_cycles"]
        self.wave_amp = cfg.get("wave_amp", 0.12)
        self.n_nodes = 18
        self.seg_len = self.length / (self.n_nodes - 1)
        self.spine = np.zeros((self.n_nodes, 2), dtype=np.float32)
        self._init_spine()

    def target_head(self, phase):
        """Smooth C^inf closed trajectory with gentle kick-and-glide burst-coast modulation."""
        p = self.path_cfg
        # Subtle organic kick-and-glide speed modulation synced to tail beat (stays 2pi-periodic!)
        glide_phase = phase + 0.035 * math.sin(self.tail_cycles * phase + self.seed)
        ph = glide_phase + p["phase0"]
        cx, cy = p["cx"] * self.cols, p["cy"] * self.rows
        rx, ry = p["rx"] * self.cols, p["ry"] * self.rows
        fx, fy = p["fx"], p["fy"]
        x = cx + rx * math.cos(fx * ph) + p.get("rx2", 0.0) * self.cols * math.sin((fx + 1) * ph + 0.6)
        y = cy + ry * math.sin(fy * ph + p.get("py", 0.0)) + p.get("ry2", 0.0) * self.rows * math.cos((fy + 1) * ph)
        return x, y

    def _init_spine(self):
        x0, y0 = self.target_head(0.0)
        x1, y1 = self.target_head(-0.025)
        dx, dy = x1 - x0, y1 - y0
        d = math.hypot(dx, dy) + 1e-6
        dx, dy = dx / d, dy / d
        for i in range(self.n_nodes):
            self.spine[i] = [x0 + dx * i * self.seg_len, y0 + dy * i * self.seg_len]

    def step(self, frame_idx):
        phase = 2.0 * math.pi * (frame_idx / float(self.total_frames))
        hx, hy = self.target_head(phase)
        self.spine[0] = [hx, hy]

        for i in range(1, self.n_nodes):
            px, py = self.spine[i - 1]
            cx, cy = self.spine[i]
            dx, dy = cx - px, cy - py
            dist = math.hypot(dx, dy) + 1e-6
            ux, uy = dx / dist, dy / dist

            if i >= 2:
                p2x, p2y = self.spine[i - 2]
                pdx, pdy = px - p2x, py - p2y
                pd = math.hypot(pdx, pdy) + 1e-6
                pux, puy = pdx / pd, pdy / pd
                stiff = 0.38 if i < 11 else 0.24
                ux = ux * (1.0 - stiff) + pux * stiff
                uy = uy * (1.0 - stiff) + puy * stiff
                nd = math.hypot(ux, uy) + 1e-6
                ux, uy = ux / nd, uy / nd

            self.spine[i] = [px + ux * self.seg_len, py + uy * self.seg_len]

        # Lazy, natural travelling wave down the spine
        swim_omega = 2.0 * math.pi * self.tail_cycles * (frame_idx / float(self.total_frames)) + self.seed
        disp = self.spine.copy()
        for i in range(self.n_nodes):
            if i == 0:
                tx, ty = self.spine[0] - self.spine[1]
            elif i == self.n_nodes - 1:
                tx, ty = self.spine[i - 1] - self.spine[i]
            else:
                tx, ty = self.spine[i - 1] - self.spine[i + 1]
            tl = math.hypot(tx, ty) + 1e-6
            nx, ny = -ty / tl, tx / tl
            u = i / float(self.n_nodes - 1)
            amp = self.length * self.wave_amp * (0.015 + 0.985 * (u ** 1.9))
            off = amp * math.sin(u * 4.0 - swim_omega)
            disp[i, 0] += nx * off
            disp[i, 1] += ny * off

        return disp, swim_omega


def colorize_species(fish, u, lat_norm, is_fin, H, W):
    """Computes authentic per-cell RGB coloration for each real fish species!"""
    pal = fish.palette
    body = pal["body"]
    accent = pal["accent"]
    fin = pal["fin"]
    spot = pal.get("spot", accent)

    rgb = np.broadcast_to(body[None, None, :], (H, W, 3)).copy()

    if fish.species == "goldfish":
        # Rich tangerine-orange torso fading to luminous pale-gold on tail & pectoral fins!
        tail_grad = np.clip((u - 0.68) / 0.26, 0.0, 1.0)[:, :, None]
        dorsal_rich = np.exp(-((lat_norm / 0.45) ** 2))[:, :, None] * 0.45
        rgb = body[None, None, :] * (1.0 - dorsal_rich) + accent[None, None, :] * dorsal_rich
        rgb = rgb * (1.0 - tail_grad) + fin[None, None, :] * tail_grad
        rgb = np.where(is_fin[:, :, None], fin[None, None, :], rgb)

    elif fish.species == "kohaku":
        # Classic pearl-white Kohaku Koi with bold vermilion-crimson red saddles!
        p1 = np.exp(-(((u - 0.14) / 0.10) ** 2 + ((lat_norm - 0.04) / 0.72) ** 2))
        p2 = np.exp(-(((u - 0.46) / 0.15) ** 2 + ((lat_norm + 0.10) / 0.68) ** 2))
        p3 = np.exp(-(((u - 0.72) / 0.09) ** 2 + ((lat_norm - 0.18) / 0.55) ** 2))
        red_mask = np.clip((p1 + p2 + p3 - 0.38) * 3.0, 0.0, 1.0)[:, :, None]
        rgb = body[None, None, :] * (1.0 - red_mask) + accent[None, None, :] * red_mask
        rgb = np.where(is_fin[:, :, None], fin[None, None, :], rgb)

    elif fish.species == "bluetang":
        # Regal Blue Tang: vivid royal blue torso + bold deep-navy dorsal stripe + bright yellow caudal tail!
        stripe = np.exp(-(((u - 0.46) / 0.28) ** 2 + ((np.abs(lat_norm) - 0.28) / 0.22) ** 2))
        s_mask = np.clip((stripe - 0.42) * 2.5, 0.0, 1.0)[:, :, None]
        rgb = body[None, None, :] * (1.0 - s_mask) + spot[None, None, :] * s_mask
        # Iconic canary-yellow wedge tail fin (u >= 0.74)!
        yellow_tail = np.clip((u - 0.73) / 0.08, 0.0, 1.0)[:, :, None]
        rgb = rgb * (1.0 - yellow_tail) + accent[None, None, :] * yellow_tail
        rgb = np.where(is_fin[:, :, None], fin[None, None, :], rgb)

    elif fish.species == "calico":
        # Sanke / Calico Koi: warm cream-gold + tangerine patches + charcoal sumi ink spots!
        p_or = np.exp(-(((u - 0.24) / 0.13) ** 2 + ((lat_norm + 0.12) / 0.65) ** 2)) + \
               np.exp(-(((u - 0.60) / 0.13) ** 2 + ((lat_norm - 0.10) / 0.60) ** 2))
        or_m = np.clip((p_or - 0.36) * 2.8, 0.0, 1.0)[:, :, None]
        rgb = body[None, None, :] * (1.0 - or_m) + accent[None, None, :] * or_m
        p_ink = np.exp(-(((u - 0.38) / 0.07) ** 2 + ((lat_norm - 0.24) / 0.35) ** 2)) + \
                np.exp(-(((u - 0.54) / 0.06) ** 2 + ((lat_norm + 0.26) / 0.32) ** 2))
        ink_m = np.clip((p_ink - 0.45) * 3.0, 0.0, 1.0)[:, :, None]
        rgb = rgb * (1.0 - ink_m) + spot[None, None, :] * ink_m
        rgb = np.where(is_fin[:, :, None], fin[None, None, :], rgb)

    elif fish.species == "reef":
        # Tropical Turquoise-Emerald Reef Fish with warm coral-pink fin tips & golden dorsal!
        back = np.exp(-(((u - 0.42) / 0.26) ** 2 + (lat_norm / 0.45) ** 2))[:, :, None] * 0.55
        rgb = body[None, None, :] * (1.0 - back) + accent[None, None, :] * back
        tail_tip = np.clip((u - 0.78) / 0.16, 0.0, 1.0)[:, :, None]
        rgb = rgb * (1.0 - tail_tip) + fin[None, None, :] * tail_tip
        rgb = np.where(is_fin[:, :, None], fin[None, None, :], rgb)

    return rgb


def rasterize_fish_onto_buffers(fish, disp, swim_omega, cov_buf, tag_buf, col_buf, cols, rows):
    pad = int(math.ceil(fish.length * 0.42)) + 2
    min_x = max(0, int(np.floor(disp[:, 0].min())) - pad)
    max_x = min(cols - 1, int(np.ceil(disp[:, 0].max())) + pad)
    min_y = max(0, int(np.floor(disp[:, 1].min())) - pad)
    max_y = min(rows - 1, int(np.ceil(disp[:, 1].max())) + pad)
    if min_x > max_x or min_y > max_y:
        return

    gx = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :]
    gy = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None]
    H, W = gy.shape[0], gx.shape[1]

    A = disp[:-1]
    B = disp[1:]
    AB = B - A
    AB2 = np.sum(AB * AB, axis=1) + 1e-6
    S = A.shape[0]

    best_d2 = np.full((H, W), 1e9, dtype=np.float32)
    best_u = np.zeros((H, W), dtype=np.float32)
    best_signed = np.zeros((H, W), dtype=np.float32)

    for s in range(S):
        ax, ay = A[s, 0], A[s, 1]
        abx, aby = AB[s, 0], AB[s, 1]
        apx = gx - ax
        apy = gy - ay
        t = np.clip((apx * abx + apy * aby) / AB2[s], 0.0, 1.0)
        cx = ax + t * abx
        cy = ay + t * aby
        dx = gx - cx
        dy = gy - cy
        d2 = dx * dx + dy * dy
        closer = d2 < best_d2
        if np.any(closer):
            best_d2 = np.where(closer, d2, best_d2)
            best_u = np.where(closer, (s + t) / float(S), best_u)
            cross = abx * dy - aby * dx
            best_signed = np.where(closer, np.where(cross >= 0.0, 1.0, -1.0), best_signed)

    dist = np.sqrt(best_d2)
    u = best_u

    w = np.zeros_like(u)
    m1 = (u >= 0.0) & (u < 0.26)
    m2 = (u >= 0.26) & (u < 0.78)
    m3 = (u >= 0.78) & (u <= 1.0)
    w[m1] = np.power(np.sin((u[m1] / 0.26) * (math.pi * 0.5)), 0.78)
    w[m2] = 1.0 - 0.84 * np.power((u[m2] - 0.26) / 0.52, 1.18)
    t_tail = (u[m3] - 0.78) / 0.22
    w[m3] = 0.16 + 0.88 * np.power(t_tail, 0.72) * (1.0 - 0.22 * np.power(t_tail, 3.0))
    half_w = w * (fish.length * 0.125 * fish.width_scale)

    v_cut_w = np.clip((u - 0.85) / 0.15, 0.0, 1.0) * half_w * 0.72
    tail_fork_cut = np.where((u > 0.85) & (dist < v_cut_w), 0.0, 1.0)

    body_cov = np.clip(1.0 - np.power(dist / (half_w + 0.55), 1.75), 0.0, 1.0) * tail_fork_cut
    body_cov *= np.where(u <= 0.02, np.clip(1.0 - dist / (half_w + 0.6), 0.0, 1.0), 1.0)
    body_cov = np.where(u >= 0.78, body_cov * 0.84, body_cov)

    # Flowing pectoral fins with slow, gentle rowing flutter
    fin_cov = np.zeros_like(body_cov)
    flutter = 0.09 * math.sin(swim_omega * 0.5 + fish.seed)
    p_base = disp[4]
    p_fwd = disp[3] - disp[5]
    fl = math.hypot(p_fwd[0], p_fwd[1]) + 1e-6
    fx_u, fy_u = p_fwd[0] / fl, p_fwd[1] / fl
    fnx, fny = -fy_u, fx_u
    fin_len = fish.length * (0.28 * fish.width_scale)
    for side in (-1.0, 1.0):
        sx = p_base[0] + side * fnx * (fish.length * 0.085 * fish.width_scale)
        sy = p_base[1] + side * fny * (fish.length * 0.085 * fish.width_scale)
        ex = sx + (-0.65 + flutter * side) * fx_u * fin_len + side * 0.76 * fnx * fin_len
        ey = sy + (-0.65 + flutter * side) * fy_u * fin_len + side * 0.76 * fny * fin_len
        abx, aby = ex - sx, ey - sy
        ab2 = abx * abx + aby * aby + 1e-6
        t = np.clip(((gx - sx) * abx + (gy - sy) * aby) / ab2, 0.0, 1.0)
        d = np.hypot(gx - (sx + t * abx), gy - (sy + t * aby))
        fw = (fish.length * 0.065 * fish.width_scale) * (1.0 - 0.65 * t) * (0.7 + 0.4 * np.sin(t * math.pi))
        fc = np.clip(1.0 - d / (fw + 0.52), 0.0, 1.0) * 0.74
        fin_cov = np.maximum(fin_cov, fc)

    # Pelvic fins near node 9
    pv_base = disp[9]
    pv_fwd = disp[8] - disp[10]
    pvl = math.hypot(pv_fwd[0], pv_fwd[1]) + 1e-6
    pvx, pvy = pv_fwd[0] / pvl, pv_fwd[1] / pvl
    pvnx, pvny = -pvy, pvx
    pv_len = fish.length * 0.14 * fish.width_scale
    for side in (-1.0, 1.0):
        sx = pv_base[0] + side * pvnx * (fish.length * 0.052 * fish.width_scale)
        sy = pv_base[1] + side * pvny * (fish.length * 0.052 * fish.width_scale)
        ex = sx - 0.7 * pvx * pv_len + side * 0.72 * pvnx * pv_len
        ey = sy - 0.7 * pvy * pv_len + side * 0.72 * pvny * pv_len
        abx, aby = ex - sx, ey - sy
        ab2 = abx * abx + aby * aby + 1e-6
        t = np.clip(((gx - sx) * abx + (gy - sy) * aby) / ab2, 0.0, 1.0)
        d = np.hypot(gx - (sx + t * abx), gy - (sy + t * aby))
        fw = (fish.length * 0.04 * fish.width_scale) * (1.0 - 0.65 * t)
        fc = np.clip(1.0 - d / (fw + 0.45), 0.0, 1.0) * 0.60
        fin_cov = np.maximum(fin_cov, fc)

    total_cov = np.maximum(body_cov, fin_cov)
    is_fin = fin_cov > body_cov

    tag = np.zeros((H, W), dtype=np.uint8)
    tag = np.where(is_fin, 2, np.where(body_cov > 0.12, 1, 0))
    tag = np.where((body_cov > 0.14) & (u >= 0.78), 2, tag)
    dorsal = (u >= 0.34) & (u <= 0.68) & (dist < 1.15) & (body_cov > 0.55)
    tag = np.where(dorsal, 3, tag)

    # Single crisp eye cell per side
    e_base = disp[2]
    e_fwd = disp[1] - disp[3]
    el = math.hypot(e_fwd[0], e_fwd[1]) + 1e-6
    enx, eny = -e_fwd[1] / el, e_fwd[0] / el
    eye_off = max(1.0, fish.length * 0.068 * fish.width_scale)
    for side in (-1.0, 1.0):
        ex = int(round(e_base[0] + side * enx * eye_off)) - min_x
        ey = int(round(e_base[1] + side * eny * eye_off)) - min_y
        if 0 <= ey < H and 0 <= ex < W:
            tag[ey, ex] = 4
            total_cov[ey, ex] = 1.0

    lat_norm = best_signed * dist / (half_w + 0.8)
    rgb = colorize_species(fish, u, lat_norm, is_fin, H, W)

    sub_cov = cov_buf[min_y:max_y + 1, min_x:max_x + 1]
    mask = (total_cov > 0.14) & (total_cov > sub_cov)
    if not np.any(mask):
        return

    sub_cov[mask] = total_cov[mask]
    tag_buf[min_y:max_y + 1, min_x:max_x + 1][mask] = tag[mask]
    col_buf[min_y:max_y + 1, min_x:max_x + 1][mask] = rgb[mask]


class BoidSchool:
    """Calm, unhurried Reynolds Boids schooling minnows with gentle big-fish avoidance."""
    def __init__(self, count, cols, rows, seed=42):
        rng = np.random.default_rng(seed)
        self.n = count
        self.cols = cols
        self.rows = rows
        self.pos = np.column_stack([
            rng.uniform(0, cols, count),
            rng.uniform(0, rows, count),
        ]).astype(np.float32)
        ang = rng.uniform(0, 2 * math.pi, count)
        spd = rng.uniform(0.18, 0.36, count)
        self.vel = np.column_stack([np.cos(ang) * spd, np.sin(ang) * spd]).astype(np.float32)
        self.tier = rng.integers(0, 5, size=count)

    def step(self, fish_heads, t_norm):
        dx = self.pos[None, :, 0] - self.pos[:, None, 0]
        dy = self.pos[None, :, 1] - self.pos[:, None, 1]
        dx -= self.cols * np.round(dx / self.cols)
        dy -= self.rows * np.round(dy / self.rows)
        d2 = dx * dx + dy * dy + 1e-4

        sep_m = (d2 < 14.5) & (d2 > 1e-3)
        nbr_m = (d2 < 210.0) & (d2 > 1e-3)

        sep_x = -np.sum(np.where(sep_m, dx / d2, 0.0), axis=1)
        sep_y = -np.sum(np.where(sep_m, dy / d2, 0.0), axis=1)

        nbr_cnt = np.maximum(np.sum(nbr_m, axis=1), 1.0)
        ali_x = np.sum(np.where(nbr_m, self.vel[None, :, 0], 0.0), axis=1) / nbr_cnt - self.vel[:, 0]
        ali_y = np.sum(np.where(nbr_m, self.vel[None, :, 1], 0.0), axis=1) / nbr_cnt - self.vel[:, 1]
        coh_x = np.sum(np.where(nbr_m, dx, 0.0), axis=1) / nbr_cnt
        coh_y = np.sum(np.where(nbr_m, dy, 0.0), axis=1) / nbr_cnt

        cur_ang = np.sin(self.pos[:, 0] * 0.035 + t_norm * 2 * math.pi) + np.cos(self.pos[:, 1] * 0.045 - t_norm * 2 * math.pi)
        cur_x = np.cos(cur_ang) * 0.014
        cur_y = np.sin(cur_ang) * 0.014

        flee_x = np.zeros(self.n, dtype=np.float32)
        flee_y = np.zeros(self.n, dtype=np.float32)
        for hx, hy in fish_heads:
            fx = self.pos[:, 0] - hx
            fy = self.pos[:, 1] - hy
            fd2 = fx * fx + fy * fy + 1e-3
            near = fd2 < 240.0
            flee_x += np.where(near, fx / (fd2 ** 0.88) * 0.9, 0.0)
            flee_y += np.where(near, fy / (fd2 ** 0.88) * 0.9, 0.0)

        self.vel[:, 0] += sep_x * 0.075 + ali_x * 0.04 + coh_x * 0.004 + cur_x + flee_x
        self.vel[:, 1] += sep_y * 0.075 + ali_y * 0.04 + coh_y * 0.004 + cur_y + flee_y

        spd = np.hypot(self.vel[:, 0], self.vel[:, 1]) + 1e-6
        clamped = np.clip(spd, 0.16, 0.44)
        self.vel[:, 0] = self.vel[:, 0] / spd * clamped
        self.vel[:, 1] = self.vel[:, 1] / spd * clamped

        self.pos[:, 0] = (self.pos[:, 0] + self.vel[:, 0]) % self.cols
        self.pos[:, 1] = (self.pos[:, 1] + self.vel[:, 1]) % self.rows


def species_palettes(mode):
    """Authentic, vivid real-fish species color sets tuned for both Dark & Light water."""
    if mode == "dark":
        return {
            "goldfish": dict(
                body=np.array([255, 146, 46], dtype=np.float32),    # bright tangerine-gold
                accent=np.array([245, 92, 36], dtype=np.float32),   # rich goldfish dorsal orange
                fin=np.array([255, 214, 118], dtype=np.float32),    # sunlit pale-gold flowing fins
            ),
            "kohaku": dict(
                body=np.array([236, 244, 248], dtype=np.float32),   # luminous pearl-white koi
                accent=np.array([238, 66, 52], dtype=np.float32),   # iconic crimson-vermilion patches
                fin=np.array([202, 224, 236], dtype=np.float32),    # translucent pearl fins
            ),
            "bluetang": dict(
                body=np.array([58, 142, 255], dtype=np.float32),    # vibrant royal cobalt blue
                accent=np.array([252, 214, 62], dtype=np.float32),  # bright canary-yellow tail!
                fin=np.array([104, 178, 255], dtype=np.float32),    # azure pectoral fins
                spot=np.array([26, 68, 178], dtype=np.float32),     # deep sapphire back marking
            ),
            "reef": dict(
                body=np.array([54, 216, 174], dtype=np.float32),    # tropical turquoise-emerald
                accent=np.array([250, 198, 86], dtype=np.float32),  # golden dorsal sheen
                fin=np.array([246, 126, 134], dtype=np.float32),    # soft reef-coral fin tips
            ),
            "calico": dict(
                body=np.array([246, 226, 178], dtype=np.float32),   # warm cream-gold koi
                accent=np.array([242, 118, 48], dtype=np.float32),  # burnt tangerine patches
                fin=np.array([238, 212, 154], dtype=np.float32),    # soft ivory-gold fins
                spot=np.array([62, 74, 88], dtype=np.float32),      # sumi ink spots
            ),
        }
    else:
        return {
            "goldfish": dict(
                body=np.array([224, 108, 18], dtype=np.float32),    # crisp vivid goldfish orange
                accent=np.array([196, 68, 16], dtype=np.float32),   # deep tangerine dorsal
                fin=np.array([232, 158, 38], dtype=np.float32),     # warm golden fins
            ),
            "kohaku": dict(
                body=np.array([92, 118, 132], dtype=np.float32),    # silvery pearl-slate (reads cleanly on light water!)
                accent=np.array([212, 46, 36], dtype=np.float32),   # bold vermilion-red koi patches
                fin=np.array([116, 146, 160], dtype=np.float32),    # delicate silver fins
            ),
            "bluetang": dict(
                body=np.array([24, 92, 206], dtype=np.float32),     # deep regal cobalt blue
                accent=np.array([214, 162, 14], dtype=np.float32),  # sunlit golden-yellow tail!
                fin=np.array([48, 116, 214], dtype=np.float32),     # royal pectoral fins
                spot=np.array([16, 46, 124], dtype=np.float32),     # navy dorsal stripe
            ),
            "reef": dict(
                body=np.array([16, 148, 124], dtype=np.float32),    # rich lagoon emerald-teal
                accent=np.array([198, 140, 24], dtype=np.float32),  # warm golden dorsal sheen
                fin=np.array([204, 82, 92], dtype=np.float32),      # reef coral fin tips
            ),
            "calico": dict(
                body=np.array([154, 126, 78], dtype=np.float32),    # warm bronze-cream koi
                accent=np.array([216, 86, 28], dtype=np.float32),   # tangerine patches
                fin=np.array([172, 138, 76], dtype=np.float32),     # golden-sand fins
                spot=np.array([34, 46, 58], dtype=np.float32),      # crisp sumi ink spots
            ),
        }


def precompute_water_base(width, height, mode):
    """Sumi Pond monochrome Zen ink (Dark) & Japanese washi paper (Light) water base."""
    if mode == "dark":
        top = np.array([18, 20, 25], dtype=np.float32)       # deep sumi charcoal-ink
        bot = np.array([13, 15, 19], dtype=np.float32)       # obsidian pond depth
        grid_rgb = np.array([224, 232, 245], dtype=np.float32)
        grid_alpha = 0.075
        caustic_rgb = np.array([180, 192, 210], dtype=np.float32)
        caustic_strength = 0.0
    else:
        top = np.array([242, 244, 247], dtype=np.float32)    # crisp washi-paper surface
        bot = np.array([247, 248, 250], dtype=np.float32)    # clean bright linen water
        grid_rgb = np.array([25, 28, 33], dtype=np.float32)
        grid_alpha = 0.072
        caustic_rgb = np.array([160, 170, 185], dtype=np.float32)
        caustic_strength = 0.0

    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    base = top[None, None, :] * (1.0 - ys) + bot[None, None, :] * ys
    base = np.broadcast_to(base, (height, width, 3)).copy()

    grid_mask = np.zeros((height, width), dtype=bool)
    grid_mask[::CELL, :] = True
    grid_mask[:, ::CELL] = True

    return base, grid_mask, grid_rgb, grid_alpha, caustic_rgb, caustic_strength


def build_animated_ocean(filename, width, height, mode, variant, n_frames=144, fps=12):
    """
    144 frames @ 12 fps = 12.0 full seconds per calm, serene, seamless loop!
    Each fish glides lazily (~15-20 cells/sec) with natural tail beats (~0.4 Hz).
    """
    t0 = time.time()
    cols = width // CELL
    rows = height // CELL
    sprites = load_glyph_sprites(CELL)
    h_grid = cell_hash_grid(cols, rows, seed=17 if mode == "dark" else 31)
    h_grid2 = cell_hash_grid(cols, rows, seed=91)

    base_img, grid_mask, grid_rgb, grid_alpha, caustic_rgb, caustic_strength = precompute_water_base(width, height, mode)
    cx_u = np.linspace(0, 2 * math.pi, cols, dtype=np.float32)[None, :]
    cy_v = np.linspace(0, 2 * math.pi, rows, dtype=np.float32)[:, None]

    sp_pals = species_palettes(mode)

    if mode == "dark":
        shimmer_cols = np.array([
            [244, 247, 252], [255, 196, 82], [248, 108, 88],
            [116, 178, 255], [148, 226, 176], [202, 166, 244]
        ], dtype=np.float32)
        fish_minnow_rgb = np.array([204, 212, 226], dtype=np.float32)
        wake_rgb = np.array([178, 192, 212], dtype=np.float32)
        eye_tile_rgb = np.array([248, 250, 252], dtype=np.float32)
        eye_glyph_rgb = np.array([14, 16, 19], dtype=np.float32)
    else:
        shimmer_cols = np.array([
            [42, 48, 58], [218, 134, 24], [216, 62, 50],
            [38, 104, 214], [46, 146, 98], [134, 76, 196]
        ], dtype=np.float32)
        fish_minnow_rgb = np.array([56, 64, 76], dtype=np.float32)
        wake_rgb = np.array([112, 124, 140], dtype=np.float32)
        eye_tile_rgb = np.array([25, 28, 33], dtype=np.float32)
        eye_glyph_rgb = np.array([246, 247, 249], dtype=np.float32)

    if variant == "home":
        # 4 distinct real fish gliding lazily through the upper 0..66% Home showcase zone
        # (gentle orbits ~170-220 cells over 12s => ~15-18 cells/sec, super zen & realistic!)
        specs = [
            dict(length=32.0, width=1.02, species="goldfish", seed=11, tail_cycles=5, wave_amp=0.115,
                 path=dict(cx=0.46, cy=0.33, rx=0.31, ry=0.16, fx=1, fy=2, phase0=0.4, rx2=0.025)),
            dict(length=31.0, width=1.00, species="kohaku",   seed=23, tail_cycles=5, wave_amp=0.115,
                 path=dict(cx=0.55, cy=0.30, rx=0.34, ry=0.16, fx=1, fy=1, phase0=3.4, py=0.4)),
            dict(length=26.0, width=0.96, species="bluetang", seed=37, tail_cycles=6, wave_amp=0.12,
                 path=dict(cx=0.34, cy=0.28, rx=0.23, ry=0.14, fx=1, fy=1, phase0=1.8, py=0.7)),
            dict(length=24.0, width=0.94, species="reef",     seed=51, tail_cycles=6, wave_amp=0.12,
                 path=dict(cx=0.68, cy=0.36, rx=0.22, ry=0.15, fx=1, fy=1, phase0=5.0, py=-0.5)),
        ]
        n_minnows = 90
    else:
        # 5 distinct real fish slowly cruising left/right margins + gentle wide arcs across center!
        specs = [
            dict(length=32.0, width=1.00, species="goldfish", seed=19, tail_cycles=5, wave_amp=0.115,
                 path=dict(cx=0.16, cy=0.50, rx=0.11, ry=0.32, fx=1, fy=1, phase0=0.3)),
            dict(length=31.0, width=1.00, species="kohaku",   seed=31, tail_cycles=5, wave_amp=0.115,
                 path=dict(cx=0.84, cy=0.50, rx=0.11, ry=0.32, fx=1, fy=1, phase0=3.4)),
            dict(length=28.0, width=0.96, species="bluetang", seed=43, tail_cycles=5, wave_amp=0.12,
                 path=dict(cx=0.50, cy=0.45, rx=0.36, ry=0.23, fx=1, fy=1, phase0=1.2, py=0.5)),
            dict(length=25.0, width=0.94, species="calico",   seed=59, tail_cycles=6, wave_amp=0.12,
                 path=dict(cx=0.50, cy=0.58, rx=0.34, ry=0.22, fx=1, fy=2, phase0=4.5)),
            dict(length=23.0, width=0.92, species="reef",     seed=73, tail_cycles=6, wave_amp=0.12,
                 path=dict(cx=0.50, cy=0.26, rx=0.32, ry=0.14, fx=1, fy=1, phase0=2.3)),
        ]
        n_minnows = 105

    fishes = [RealFish(dict(sp, palette=sp_pals[sp["species"]]), cols, rows, n_frames) for sp in specs]
    boids = BoidSchool(n_minnows, cols, rows, seed=101 if variant == "home" else 202)
    wake = np.zeros((rows, cols), dtype=np.float32)

    # Warmup physics for 1 full 12s cycle so spines, boids, and wakes start in steady state
    for wf in range(n_frames):
        heads = []
        for f in fishes:
            disp, _ = f.step(wf)
            heads.append((disp[0, 0], disp[0, 1]))
            for ni, e in ((17, 0.85), (16, 0.55)):
                tx, ty = int(round(disp[ni, 0])), int(round(disp[ni, 1]))
                if 0 <= tx < cols and 0 <= ty < rows:
                    wake[ty, tx] = min(1.0, wake[ty, tx] + e)
        boids.step(heads, wf / float(n_frames))
        pad_w = np.pad(wake, 1, mode="edge")
        lap = (pad_w[:-2, 1:-1] + pad_w[2:, 1:-1] + pad_w[1:-1, :-2] + pad_w[1:-1, 2:]) * 0.25
        wake = wake * 0.86 + lap * 0.10

    init_boid_pos = boids.pos.copy()
    init_wake = wake.copy()

    body_ramp = ":;t%SX8#@"
    fin_ramp = ":;t%S"
    dorsal_ramp = "%8@"
    edge_ramp = ".'`,"
    minnow_tiers = [0.28, 0.42, 0.56, 0.70, 0.84]

    frames = []
    sample_frame = None

    for fi in range(n_frames):
        t_norm = fi / float(n_frames)
        t_rad = 2.0 * math.pi * t_norm

        cov_buf = np.zeros((rows, cols), dtype=np.float32)
        tag_buf = np.zeros((rows, cols), dtype=np.uint8)
        col_buf = np.zeros((rows, cols, 3), dtype=np.float32)

        heads = []
        for f in fishes:
            disp, swim_omega = f.step(fi)
            heads.append((disp[0, 0], disp[0, 1]))
            rasterize_fish_onto_buffers(f, disp, swim_omega, cov_buf, tag_buf, col_buf, cols, rows)
            for ni, energy in ((17, 0.88), (16, 0.64), (15, 0.38), (5, 0.22)):
                wx, wy = int(round(disp[ni, 0])), int(round(disp[ni, 1]))
                if 0 <= wx < cols and 0 <= wy < rows:
                    wake[wy, wx] = min(1.0, wake[wy, wx] + energy)

        boids.step(heads, t_norm)
        bx_i = np.clip(np.round(boids.pos[:, 0]).astype(int), 0, cols - 1)
        by_i = np.clip(np.round(boids.pos[:, 1]).astype(int), 0, rows - 1)
        wake[by_i, bx_i] = np.minimum(1.0, wake[by_i, bx_i] + 0.14)

        pad_w = np.pad(wake, 1, mode="edge")
        lap = (pad_w[:-2, 1:-1] + pad_w[2:, 1:-1] + pad_w[1:-1, :-2] + pad_w[1:-1, 2:]) * 0.25
        wake = wake * 0.86 + lap * 0.10

        render_wake = wake
        if fi >= n_frames - 18:
            ab = (fi - (n_frames - 18)) / 18.0
            render_wake = wake * (1.0 - ab) + init_wake * ab

        frame = base_img.copy()

        # Crisp 1px squared grid lines over clean watery gradient (no caustic glow clouds)
        frame[grid_mask] = frame[grid_mask] * (1.0 - grid_alpha) + grid_rgb * grid_alpha

        # 2D diffusing wake squares
        wy_idx, wx_idx = np.where((render_wake > 0.09) & (cov_buf < 0.15))
        for ry, rx in zip(wy_idx, wx_idx):
            wval = float(render_wake[ry, rx])
            step_a = min(1.0, math.ceil(wval * 6.0) / 6.0) * (0.70 if mode == "dark" else 0.56)
            sz = 4 if wval > 0.45 else 3
            off = (CELL - sz) // 2 + 1
            y0, x0 = ry * CELL + off, rx * CELL + off
            frame[y0:y0 + sz, x0:x0 + sz] = frame[y0:y0 + sz, x0:x0 + sz] * (1.0 - step_a) + wake_rgb * step_a

        # Schooling minnows with smooth loop crossfade
        fade_cur = 1.0
        if fi >= n_frames - 14:
            fade_cur = (n_frames - fi) / 14.0
        def draw_minnows(pos_arr, opacity_scale):
            if opacity_scale <= 0.02:
                return
            spr_dash = sprites["-"]
            spr_tilde = sprites["~"]
            for i in range(boids.n):
                rx = int(pos_arr[i, 0]) % cols
                ry = int(pos_arr[i, 1]) % rows
                if cov_buf[ry, rx] >= 0.15:
                    continue
                a = minnow_tiers[boids.tier[i]] * opacity_scale
                spr = spr_dash if (i % 7 != 0) else spr_tilde
                y0, x0 = ry * CELL, rx * CELL
                m = spr[:, :, None] * a
                frame[y0:y0 + CELL, x0:x0 + CELL] = frame[y0:y0 + CELL, x0:x0 + CELL] * (1.0 - m) + fish_minnow_rgb * m

        draw_minnows(boids.pos, fade_cur)
        if fade_cur < 1.0:
            draw_minnows(init_boid_pos, 1.0 - fade_cur)

        # Grid-locked real-color fish cells + bold monospace ASCII glyphs + subtle iridescent glints
        fy_idx, fx_idx = np.where(cov_buf > 0.14)
        for ry, rx in zip(fy_idx, fx_idx):
            cov = float(cov_buf[ry, rx])
            tag = int(tag_buf[ry, rx])
            h = float(h_grid[ry, rx])
            h2 = float(h_grid2[ry, rx])

            if tag == 4:
                glyph = "o"
                tile_rgb = eye_tile_rgb
                glyph_rgb = eye_glyph_rgb
                tile_a = 0.44
                glyph_a = 0.90
            else:
                if cov < 0.30:
                    glyph = edge_ramp[int(h * len(edge_ramp)) % len(edge_ramp)]
                elif cov < 0.44:
                    glyph = ":" if h < 0.5 else ";"
                elif tag == 3:
                    glyph = dorsal_ramp[min(len(dorsal_ramp) - 1, int(cov * len(dorsal_ramp)))]
                elif tag == 2:
                    glyph = fin_ramp[min(len(fin_ramp) - 1, int(cov * len(fin_ramp)))]
                else:
                    v = max(0.0, min(0.999, cov * 0.88 + (h - 0.5) * 0.16))
                    glyph = body_ramp[int(v * len(body_ramp))]

                # ~5.5% subtle chromatic scale glints (keeps each species' natural colors unmistakable!)
                if cov >= 0.48 and h2 > 0.945:
                    sc = shimmer_cols[int(h * len(shimmer_cols)) % len(shimmer_cols)]
                    tile_rgb = sc
                    glyph_rgb = sc
                    tile_a = 0.18 + 0.20 * cov
                    glyph_a = 0.82 + 0.15 * cov
                else:
                    base_c = col_buf[ry, rx]
                    shade = (0.82 + 0.24 * cov) if mode == "dark" else (1.10 - 0.20 * cov)
                    tile_rgb = np.clip(base_c * shade, 0.0, 255.0)
                    glyph_rgb = tile_rgb
                    tile_a = (0.12 + 0.28 * cov) if mode == "dark" else (0.10 + 0.24 * cov)
                    glyph_a = (0.38 + 0.58 * cov) if mode == "dark" else (0.36 + 0.56 * cov)

            y0, x0 = ry * CELL, rx * CELL
            frame[y0 + 1:y0 + CELL, x0 + 1:x0 + CELL] = (
                frame[y0 + 1:y0 + CELL, x0 + 1:x0 + CELL] * (1.0 - tile_a) + tile_rgb * tile_a
            )
            spr = sprites[glyph]
            m = spr[:, :, None] * glyph_a
            frame[y0:y0 + CELL, x0:x0 + CELL] = frame[y0:y0 + CELL, x0:x0 + CELL] * (1.0 - m) + glyph_rgb * m

        im = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), mode="RGB")
        frames.append(im)
        if fi == 36:
            sample_frame = im

    out_path = os.path.join(OUT_DIR, filename)
    duration_ms = int(round(1000.0 / fps))
    print(f"[{filename}] Rendered {n_frames} frames in {time.time()-t0:.1f}s, encoding WebP...", flush=True)
    t_enc = time.time()

    # Encode cleanly under 4 MiB cap
    for q in (76, 66, 56, 48):
        frames[0].save(
            out_path,
            format="WEBP",
            save_all=True,
            append_images=frames[1:],
            duration=duration_ms,
            loop=0,
            quality=q,
            method=1,
            minimize_size=False,
        )
        size_bytes = os.path.getsize(out_path)
        if size_bytes <= 3_900_000:
            break

    if sample_frame is not None:
        sample_png = os.path.join(SCRATCH_DIR, filename.replace(".webp", "_v21_sample.png"))
        sample_frame.save(sample_png)

    print(f"Saved {filename}: {size_bytes / 1024:.1f} KiB (q={q}, {n_frames}f @ {fps}fps = {n_frames/fps:.1f}s) enc={time.time()-t_enc:.1f}s", flush=True)


def _run_job(args):
    build_animated_ocean(*args)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    jobs = [
        ("tidegrid-dark-home.webp",  1280, 720, "dark",  "home", 144, 12),
        ("tidegrid-dark-chat.webp",  1280, 800, "dark",  "chat", 120, 10),
        ("tidegrid-light-home.webp", 1280, 720, "light", "home", 144, 12),
        ("tidegrid-light-chat.webp", 1280, 800, "light", "chat", 144, 12),
    ]
    with ProcessPoolExecutor(max_workers=4) as ex:
        list(ex.map(_run_job, jobs))
    print("ALL v2.1 REAL-COLOR SLOW ANIMATED WEBP OCEANS BUILT!", flush=True)
