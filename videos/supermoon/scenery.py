"""Cinematic assets for the Supermoon reel, made in code and cached as PNG/NPZ under tmp/supermoon/assets.

  python3 videos/supermoon/scenery.py          # build every asset (and a preview sheet)

- moon_lum(): the full Moon face-on, as luminance + alpha. The maria sit at their real selenographic positions
  (so the familiar "face" reads), with fractal texture, small craters and the Tycho / Copernicus / Kepler /
  Aristarchus ray systems, and the gentle limb falloff of a full Moon.
- earth_frame(): a shaded Earth from Natural Earth land (public domain, no country borders drawn), with oceans,
  clouds, a day/night terminator, city lights from Natural Earth populated places, and a blue atmosphere rim.
- pea_sprite() / pebble_sprite(): small shaded spheres for the trick, rim-lit by the Moon.
- states(): Telangana and Andhra Pradesh outlines (Natural Earth admin-1), for the closing map.
"""
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = REPO / "tmp" / "supermoon" / "assets"
NE = REPO / "tmp" / "supermoon" / "ne"                       # Natural Earth downloads (see notes.md)
DATA = HERE / "assets"                                       # small extracts kept in git


def rng(seed):
    return np.random.default_rng(seed)


def fbm(shape, seed, octaves=6, base=4, gain=0.55):
    """Fractal value noise in [-1, 1] (sum of smoothly upsampled random grids)."""
    h, w = shape
    r = rng(seed)
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = base * 2 ** o
        grid = r.standard_normal((n + 3, int(n * w / h) + 3)).astype(np.float32)
        up = ndimage.zoom(grid, (h / n, h / n), order=3)[:h, :w]
        if up.shape != shape:
            up = np.pad(up, ((0, h - up.shape[0]), (0, w - up.shape[1])), mode="edge")
        out += amp * up
        tot += amp
        amp *= gain
    out /= tot
    return np.clip(out / (np.std(out) * 2.5 + 1e-6), -1, 1)


def smoothstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


# ------------------------------------------------------------------------------------------------------ moon ---
# major maria: selenographic lon, lat (deg), radius (deg), darkness (0..1), stretch (lon / lat axis ratio)
MARIA = [
    (-57, 18, 27, 0.80, 0.7),   # Oceanus Procellarum (west)
    (-48, 0, 16, 0.70, 0.8),
    (-16, 33, 17, 0.95, 1.2),   # Imbrium
    (17, 27, 9.5, 0.95, 1.0),   # Serenitatis
    (31, 8, 11, 0.95, 1.1),     # Tranquillitatis
    (59, 17, 6.5, 0.95, 1.3),   # Crisium
    (51, -8, 9, 0.85, 0.8),     # Fecunditatis
    (35, -15, 5, 0.85, 1.0),    # Nectaris
    (-17, -21, 9, 0.75, 1.0),   # Nubium
    (-39, -24, 5.5, 0.85, 1.0), # Humorum
    (-23, -10, 6, 0.65, 1.0),   # Cognitum
    (4, 13, 4, 0.80, 1.2),      # Vaporum
    (-10, 0, 3.5, 0.6, 1.0),    # Sinus Medii / Aestuum
    (-30, 9, 7, 0.55, 1.0),     # Insularum
]
FRIGORIS = (56, -40, 45, 4.5)   # lat, lon from, lon to, half-width
RAYS = [(-11, -43, 1.0, 85), (-20, 10, 0.75, 35), (-38, 8, 0.55, 22), (-47, 24, 0.6, 16), (-75, -2, 0.35, 14),
        (62, 21, 0.3, 10), (41, -23, 0.25, 8)]   # crater lon, lat, strength, reach (deg)
CRATERS_BRIGHT = [(-11, -43, 2.2), (-20, 10, 2.6), (-38, 8, 1.5), (-47, 24, 1.1), (-75, -2, 1.2)]


def gc_dist(lon1, lat1, lon2, lat2):
    """Great-circle distance in degrees (arrays ok)."""
    l1, p1, l2, p2 = map(np.radians, (lon1, lat1, lon2, lat2))
    c = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(l1 - l2)
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def bearing(lon1, lat1, lon2, lat2):
    l1, p1, l2, p2 = map(np.radians, (lon1, lat1, lon2, lat2))
    y = np.sin(l2 - l1) * np.cos(p2)
    x = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(l2 - l1)
    return np.arctan2(y, x)


def moon_lum(size=2048):
    """(L, alpha) float32 arrays, the full Moon filling the square (radius size/2 - 2)."""
    p = CACHE / f"moon_{size}.npz"
    if p.exists():
        d = np.load(p)
        return d["L"], d["A"]
    CACHE.mkdir(parents=True, exist_ok=True)
    R = size / 2 - 2
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (xx - size / 2 + 0.5) / R, -(yy - size / 2 + 0.5) / R
    r2 = x * x + y * y
    A = np.clip((1 - np.sqrt(r2)) * R / 1.2, 0, 1)          # anti-aliased edge
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    lat = np.degrees(np.arcsin(np.clip(y, -1, 1)))
    lon = np.degrees(np.arctan2(x, np.maximum(z, 1e-4)))
    warp1 = fbm((size, size), 3, 5, 3) * 6 + fbm((size, size), 13, 4, 14) * 2.2
    warp2 = fbm((size, size), 4, 5, 3) * 6 + fbm((size, size), 14, 4, 14) * 2.2
    wl, wp = lon + warp1, lat + warp2
    mare = np.zeros_like(x)
    for mlon, mlat, rad, dark, st in MARIA:
        d = gc_dist(mlon + (wl - mlon) / st, wp, mlon, mlat)
        mare = np.maximum(mare, dark * smoothstep(rad * 1.25, rad * 0.35, d))
    flat, f0, f1, hw = FRIGORIS
    band = smoothstep(hw * 1.3, hw * 0.2, np.abs(wp - flat)) * smoothstep(f0 - 8, f0 + 6, wl) * \
        smoothstep(f1 + 8, f1 - 6, wl)
    mare = np.maximum(mare, 0.6 * band)
    inner = fbm((size, size), 15, 6, 8, 0.6)
    mare = np.clip(mare * (0.85 + 0.2 * inner), 0, 1)
    tex = fbm((size, size), 7, 7, 4, 0.6)
    fine = fbm((size, size), 8, 4, 48, 0.55)
    south = smoothstep(-10, -60, lat) * 0.05
    L = 0.80 + 0.06 * tex + 0.025 * fine + south
    L = L * (1 - 0.44 * mare) + 0.03 * mare * inner
    # small craters: soft bright rims and slightly darker floors (full-Moon light shows little relief)
    r = rng(21)
    n = 1800
    cx, cy = r.uniform(0, size, n), r.uniform(0, size, n)
    cr = (r.pareto(2.6, n) + 1) * size * 0.0016
    crat = np.zeros_like(x)
    for i in range(n):
        x0, y0, rr = cx[i], cy[i], min(cr[i], size * 0.018)
        k = int(rr * 2.0) + 2
        xa, xb, ya, yb = int(max(0, x0 - k)), int(min(size, x0 + k)), int(max(0, y0 - k)), int(min(size, y0 + k))
        if xa >= xb or ya >= yb:
            continue
        sx, sy = xx[ya:yb, xa:xb] - x0, yy[ya:yb, xa:xb] - y0
        d = np.sqrt(sx * sx + sy * sy) / rr
        ring = np.exp(-((d - 1.0) / 0.35) ** 2) * 0.035 - np.exp(-(d / 0.75) ** 2) * 0.02
        crat[ya:yb, xa:xb] += ring * (0.5 + r.random())
    L += ndimage.gaussian_filter(crat, 0.9)
    # ray systems: faint, streaky
    for rlon, rlat, s_, reach in RAYS:
        d = gc_dist(lon, lat, rlon, rlat)
        b_ = bearing(rlon, rlat, lon, lat)
        streak = np.zeros_like(x)
        rr = rng(int(abs(rlon * 7 + rlat)))
        for _ in range(int(16 + 30 * s_)):
            ang = rr.uniform(-math.pi, math.pi)
            w = rr.uniform(0.02, 0.05)
            ln = reach * rr.uniform(0.3, 1.0)
            da = np.angle(np.exp(1j * (b_ - ang)))
            streak = np.maximum(streak, np.exp(-(da / w) ** 2) * smoothstep(ln, ln * 0.1, d) * rr.uniform(0.4, 1))
        streak *= 0.55 + 0.45 * fbm((size, size), int(abs(rlon) + 40), 4, 24)
        halo = np.exp(-(d / (reach * 0.05)) ** 2)
        L += s_ * (0.10 * streak + 0.10 * halo)
    for blon, blat, rad in CRATERS_BRIGHT:
        d = gc_dist(lon, lat, blon, blat)
        L += 0.16 * np.exp(-(d / (rad * 0.45)) ** 2) - 0.05 * np.exp(-((d - rad * 1.1) / (rad * 0.5)) ** 2)
    limb = 0.78 + 0.22 * np.power(z, 0.45)
    L = np.clip(L * limb, 0, 1.25).astype(np.float32)
    A = A.astype(np.float32)
    np.savez_compressed(p, L=L, A=A)
    return L, A


def tint(L, A, warm=0.0, gain=1.0, gamma=1.0):
    """RGBA uint8 Moon: warm=0 silver-white, 1 = deep gold-orange (low on the horizon).

    The bright highlands run toward white-gold and the maria keep the colour, as on a photo of a rising Moon."""
    silver = np.array([232, 236, 245], np.float32) / 255
    gold = np.array([255, 204, 128], np.float32) / 255
    orange = np.array([255, 158, 78], np.float32) / 255
    col = silver * (1 - min(1, warm * 2)) + gold * min(1, warm * 2) if warm <= 0.5 else \
        gold * (2 - warm * 2) + orange * (warm * 2 - 1)
    v = np.power(np.clip(L * gain, 0, 1.4), gamma)
    lift = smoothstep(0.45, 1.05, v)[..., None] * (0.55 - 0.25 * warm)
    c = col[None, None, :] * (1 - lift) + np.array([1.0, 0.97, 0.90], np.float32) * lift
    rgb = np.clip(v[..., None] * c * 1.06, 0, 1)
    out = np.dstack([rgb, A[..., None]])
    return (out * 255 + 0.5).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------ earth ---
def land_mask(w=2048, h=1024):
    p = CACHE / f"land_{w}.png"
    if p.exists():
        return np.asarray(Image.open(p), np.float32) / 255
    import shapefile
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for shp in shapefile.Reader(str(NE / "ne_50m_land" / "ne_50m_land")).shapes():
        pts = shp.points
        parts = list(shp.parts) + [len(pts)]
        for a, b in zip(parts[:-1], parts[1:]):
            ring = [((lo + 180) / 360 * w, (90 - la) / 180 * h) for lo, la in pts[a:b]]
            if len(ring) > 2:
                d.polygon(ring, fill=255)
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    CACHE.mkdir(parents=True, exist_ok=True)
    im.save(p)
    return np.asarray(im, np.float32) / 255


def city_lights(w=2048, h=1024):
    p = CACHE / f"lights_{w}.png"
    if p.exists():
        return np.asarray(Image.open(p), np.float32) / 255
    import shapefile
    r = shapefile.Reader(str(NE / "ne_10m_populated_places_simple" / "ne_10m_populated_places_simple"))
    f = [x[0] for x in r.fields[1:]]
    il, ia, ip = f.index("longitude"), f.index("latitude"), f.index("pop_max")
    acc = np.zeros((h, w), np.float32)
    rr = rng(5)
    for rec in r.records():
        lo, la, pop = rec[il], rec[ia], max(rec[ip], 1)
        x, y = (lo + 180) / 360 * w, (90 - la) / 180 * h
        k = math.log10(pop)
        n = int(max(1, (k - 3.5) * 6))
        for _ in range(n):           # a few scattered points per town reads like urban sprawl
            dx, dy = rr.normal(0, 0.6 + 0.25 * max(0, k - 5), 2)
            xi, yi = int(x + dx) % w, int(min(h - 1, max(0, y + dy)))
            acc[yi, xi] += 0.12 * max(0.2, k - 3.5)
    acc = ndimage.gaussian_filter(acc, 0.6) * 2.2 + ndimage.gaussian_filter(acc, 2.0) * 1.6
    acc = np.clip(acc, 0, 1)
    Image.fromarray((acc * 255).astype(np.uint8)).save(p)
    return acc


DESERTS = [(-12, 32, 16, 31), (35, 56, 16, 30), (53, 63, 27, 35), (69, 74, 24, 29), (78, 112, 37, 46),
           (118, 140, -31, -19), (16, 26, -27, -19), (-116, -104, 29, 37), (-71, -68, -27, -18), (54, 66, 37, 45)]
DESERT_K = [1.0, 1.0, 0.7, 0.55, 0.8, 0.9, 0.6, 0.6, 0.6, 0.6]


@lru_cache(maxsize=None)
def earth_maps():
    w, h = 2048, 1024
    land = land_mask(w, h)
    lights = city_lights(w, h) * land
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    lat = 90 - yy / h * 180
    n1 = fbm((h, w), 31, 6, 4)
    ocean = np.dstack([0.02 + 0.02 * n1, 0.07 + 0.03 * n1, 0.20 + 0.05 * n1])
    green = np.array([0.11, 0.20, 0.08])
    brown = np.array([0.46, 0.37, 0.24])
    lon = xx / w * 360 - 180
    dry = np.zeros((h, w), np.float32)
    wl = lon + 9 * (fbm((h, w), 36, 5, 6) - 0.5) * 2          # warp the deserts' outlines (no round blobs)
    wa = lat + 6 * (fbm((h, w), 37, 5, 6) - 0.5) * 2
    for (lo0, lo1, la0, la1), k in zip(DESERTS, DESERT_K):
        cx_, cy_, rx, ry = (lo0 + lo1) / 2, (la0 + la1) / 2, (lo1 - lo0) / 2, (la1 - la0) / 2
        dry = np.maximum(dry, k * np.exp(-(((wl - cx_) / rx) ** 2 + ((wa - cy_) / ry) ** 2) * 0.55))
    nd = fbm((h, w), 32, 6, 8)
    desert = smoothstep(0.10, 0.55, dry * (0.7 + 0.6 * nd)) * 0.92
    landc = green * (1 - desert[..., None]) + brown * desert[..., None]
    sn = fbm((h, w), 35, 5, 10) * 6
    snow = np.maximum(smoothstep(50, 62, lat + sn), smoothstep(-64, -70, lat))[..., None] * 0.8
    landc = landc * (1 - snow) + 0.88 * snow
    albedo = ocean * (1 - land[..., None]) + landc * land[..., None]
    cl = fbm((h, w), 33, 7, 5, 0.6)
    cl2 = fbm((h, w), 34, 5, 24, 0.6)
    clouds = smoothstep(0.2, 0.75, cl + 0.35 * cl2 + 0.2 * np.cos(np.radians(lat) * 3)) * 0.7
    clouds *= 1 - 0.85 * (desert * land)
    return albedo.astype(np.float32), clouds.astype(np.float32), lights.astype(np.float32)


def earth_frame(size, lon0, lat0=12.0, sun_lon=None, sun_lat=-23.0, light_dir=(-0.75, 0.25, 0.6)):
    """RGBA uint8 of the Earth (diameter `size`) centred on lon0/lat0; lit from light_dir (screen space)."""
    albedo, clouds, lights = earth_maps()
    h, w = clouds.shape
    R = size / 2 - 1
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (xx - size / 2 + 0.5) / R, -(yy - size / 2 + 0.5) / R
    r2 = x * x + y * y
    inside = r2 <= 1
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    p0 = math.radians(lat0)
    # rotate view vector to geographic coordinates
    yg = y * math.cos(p0) + z * math.sin(p0)
    zg = -y * math.sin(p0) + z * math.cos(p0)
    lat = np.degrees(np.arcsin(np.clip(yg, -1, 1)))
    lon = (np.degrees(np.arctan2(x, zg)) + lon0 + 180) % 360 - 180
    u = ((lon + 180) / 360 * w).astype(np.int32) % w
    v = np.clip(((90 - lat) / 180 * h).astype(np.int32), 0, h - 1)
    a = albedo[v, u]
    c = clouds[v, u][..., None]
    li = lights[v, u][..., None]
    L = np.array(light_dir, np.float32)
    L /= np.linalg.norm(L)
    ndl = (x * L[0] + y * L[1] + z * L[2])
    day = smoothstep(-0.08, 0.25, ndl)[..., None]
    diff = np.clip(ndl, 0, 1)[..., None]
    surf = a * (1 - c) + 0.95 * c
    col = surf * (0.05 + 1.25 * diff) * day
    night = (1 - day) * (li * np.array([1.0, 0.74, 0.40]) * 0.95 * (1 - 0.6 * c))
    spec = (np.clip(ndl, 0, 1) ** 40 * 0.35)[..., None] * (1 - c) * (a[..., 2:3] > 0.15)
    rim = (np.power(1 - z, 3.0)[..., None] * np.array([0.25, 0.5, 1.0]) * (0.25 + 0.9 * day))
    rgb = np.clip(col + night + spec + rim, 0, 1)
    alpha = np.clip((1 - np.sqrt(r2)) * R / 1.2, 0, 1)
    out = np.dstack([rgb, alpha[..., None]])
    out[~inside] = 0
    return (out * 255 + 0.5).astype(np.uint8)


# ------------------------------------------------------------------------------------------------- pea, pebble ---
def sphere_sprite(size, base, rim=(255, 210, 140), rim_dir=(0.2, 0.9), bumps=0.0, seed=1, squash=1.0, spec=0.25):
    R = size / 2 - 2
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (xx - size / 2 + 0.5) / R, -(yy - size / 2 + 0.5) / R / squash
    if bumps:
        n = fbm((size, size), seed, 4, 3)
        rr = np.sqrt(x * x + y * y) * (1 + bumps * 0.08 * n)
    else:
        rr = np.sqrt(x * x + y * y)
    inside = rr <= 1
    z = np.sqrt(np.clip(1 - rr * rr, 0, 1))
    Ld = np.array([-0.4, 0.5, 0.75]); Ld /= np.linalg.norm(Ld)
    nx, ny = x / np.maximum(rr, 1e-3) * np.sqrt(np.clip(1 - z * z, 0, 1)), y / np.maximum(rr, 1e-3) * np.sqrt(
        np.clip(1 - z * z, 0, 1))
    ndl = np.clip(nx * Ld[0] + ny * Ld[1] + z * Ld[2], 0, 1)
    col = np.array(base, np.float32) / 255
    tex = 1 + (0.12 * fbm((size, size), seed + 5, 5, 6) if bumps else 0.04 * fbm((size, size), seed + 5, 4, 4))
    rgb = col * (0.12 + 0.95 * ndl)[..., None] * tex[..., None]
    rd = np.array(rim_dir, np.float32); rd /= np.linalg.norm(rd)
    rimk = np.power(1 - z, 2.2) * np.clip(nx * rd[0] + ny * rd[1], 0, 1)
    rgb += (np.array(rim, np.float32) / 255) * rimk[..., None] * 0.9
    sp = np.power(ndl, 30) * spec
    rgb += sp[..., None]
    alpha = np.clip((1 - rr) * R / 1.5, 0, 1)
    out = np.dstack([np.clip(rgb, 0, 1), alpha[..., None]])
    out[~inside] = 0
    return (out * 255 + 0.5).astype(np.uint8)


def pea_sprite(size=600, seed=11):
    """A garden pea close up: waxy, slightly uneven, soft dimples, light passing through the skin (green, not
    black, in the shadow), a pale hilum scar, and the Moon's gold rim light from behind."""
    R = size / 2 * 0.94
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (xx - size / 2 + 0.5) / R, -(yy - size / 2 + 0.5) / R
    ang = np.arctan2(y, x)
    wob = 1 + 0.009 * np.sin(2 * ang + 0.7) + 0.008 * np.sin(3 * ang + 2.1) + 0.004 * np.sin(5 * ang)
    rr = np.sqrt(x * x / 1.0 + y * y / 0.94) / wob
    inside = rr <= 1
    z = np.sqrt(np.clip(1 - rr * rr, 0, 1))
    nx, ny = x / wob, y / wob / 0.94
    hgt = ndimage.gaussian_filter(fbm((size, size), seed, 3, 4, 0.5), size * 0.02)
    gy_, gx_ = np.gradient(hgt)
    nx = nx - gx_ * size * 0.010
    ny = ny + gy_ * size * 0.010
    nz = z
    nl = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / nl, ny / nl, nz / nl
    Ld = np.array([-0.45, 0.55, 0.70]); Ld /= np.linalg.norm(Ld)
    ndl = nx * Ld[0] + ny * Ld[1] + nz * Ld[2]
    wrap = np.clip((ndl + 0.22) / 1.22, 0, 1)
    lit = np.array([136, 196, 78], np.float32) / 255
    mid = np.array([70, 140, 44], np.float32) / 255
    deep = np.array([14, 46, 14], np.float32) / 255
    k = wrap[..., None]
    rgb = np.where(k > 0.5, mid + (lit - mid) * (k - 0.5) * 2, deep + (mid - deep) * k * 2)
    mott = ndimage.gaussian_filter(fbm((size, size), seed + 5, 4, 6, 0.55), size * 0.01)
    rgb = rgb * (0.95 + 0.08 * mott)[..., None]
    # hilum: a pale little scar, low right
    hx, hy = 0.40, -0.48
    e = ((x - hx) * math.cos(0.6) + (y - hy) * math.sin(0.6)) ** 2 / 0.012 + \
        (-(x - hx) * math.sin(0.6) + (y - hy) * math.cos(0.6)) ** 2 / 0.0022
    scar = np.exp(-e * 1.6)
    ring = np.exp(-(np.sqrt(e) - 1.0) ** 2 / 0.06)
    rgb = rgb * (1 - 0.12 * ring[..., None]) + np.array([0.70, 0.74, 0.46]) * (scar * 0.45)[..., None] * wrap[..., None]
    # waxy sheen: a broad soft highlight and a small sharp one
    hv = Ld + np.array([0, 0, 1.0]); hv /= np.linalg.norm(hv)
    ndh = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0, 1)
    rgb += (np.power(ndh, 10) * 0.14 + np.power(ndh, 90) * 0.45)[..., None] * np.array([1.0, 1.0, 0.92])
    # the Moon behind it: gold rim light
    rd = np.array([0.15, 0.9]); rd /= np.linalg.norm(rd)
    rimk = np.power(1 - z, 2.6) * (0.35 + 0.65 * np.clip(nx * rd[0] + ny * rd[1], 0, 1))
    rgb += np.array([255, 212, 140], np.float32) / 255 * rimk[..., None] * 0.85
    alpha = np.clip((1 - rr) * R / 1.5, 0, 1)
    out = np.dstack([np.clip(rgb, 0, 1), alpha[..., None]])
    out[~inside] = 0
    return (out * 255 + 0.5).astype(np.uint8)


def pebble_sprite(size=600):
    return sphere_sprite(size, (150, 140, 128), seed=12, bumps=1.0, squash=0.82, spec=0.08)


# ------------------------------------------------------------------------------------------------- states map ---
def states():
    """{'Telangana': [ring, ...], 'Andhra Pradesh': [...]}: lon/lat rings, from Natural Earth admin-1 (cached)."""
    p = DATA / "telugu_states.json"
    if p.exists():
        return json.loads(p.read_text())
    import shapefile
    r = shapefile.Reader(str(NE / "ne_10m_admin_1_states_provinces" / "ne_10m_admin_1_states_provinces"))
    f = [x[0] for x in r.fields[1:]]
    ia, iname = f.index("admin"), f.index("name")
    out = {}
    for sr in r.iterShapeRecords():
        rec = sr.record
        if rec[ia] == "India" and rec[iname] in ("Telangana", "Andhra Pradesh"):
            pts = sr.shape.points
            parts = list(sr.shape.parts) + [len(pts)]
            rings = []
            for a, b in zip(parts[:-1], parts[1:]):
                ring = [(round(lo, 3), round(la, 3)) for lo, la in pts[a:b]]
                if len(ring) > 20:
                    rings.append(ring[::2] + [ring[0]])
            out[rec[iname]] = rings
    DATA.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, separators=(",", ":")))
    return out


if __name__ == "__main__":
    import time
    t = time.time()
    L, A = moon_lum()
    print(f"moon {time.time() - t:.1f}s")
    prev = CACHE / "preview.png"
    sheet = Image.new("RGB", (2400, 1300), (4, 6, 14))
    sheet.paste(Image.fromarray(tint(L, A, 0.0)).resize((600, 600)), (20, 20), Image.fromarray(tint(L, A, 0.0)).resize((600, 600)))
    for k, warm in enumerate((0.45, 0.9)):
        im = Image.fromarray(tint(L, A, warm)).resize((600, 600))
        sheet.paste(im, (640 + k * 620, 20), im)
    t = time.time()
    e = Image.fromarray(earth_frame(600, 78, 18, light_dir=(-0.95, 0.15, 0.1)))
    print(f"earth {time.time() - t:.1f}s")
    sheet.paste(e, (20, 660), e)
    e2 = Image.fromarray(earth_frame(600, 0, 10, light_dir=(0.3, 0.2, 0.9)))
    sheet.paste(e2, (640, 660), e2)
    pe = Image.fromarray(pea_sprite(300))
    sheet.paste(pe, (1300, 700), pe)
    pb = Image.fromarray(pebble_sprite(300))
    sheet.paste(pb, (1650, 700), pb)
    s = states()
    print({k: len(v) for k, v in s.items()})
    sheet.save(prev)
    print(prev)
