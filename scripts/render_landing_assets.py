"""Render AgNobet's original landing-page hero artwork (Phase 4A, ADR-009).

A procedural "network planet": a ray-cast sphere with fBm terrain, a faint
graticule, sparse network node lights, limb lighting and atmospheric
scattering in the brand blues, over a sparse star field. Everything is
generated here from a fixed seed -- no photographs, textures or third-party
assets -- so the output is original, reproducible and licensed with the repo.

    uv run --with pillow python scripts/render_landing_assets.py

Writes WebP files to apps/web/public/landing/ (overwrites).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

try:
    from PIL import Image
except ImportError:  # pragma: no cover - tool dependency
    sys.exit("Pillow is required: uv run --with pillow python scripts/render_landing_assets.py")

OUT = Path(__file__).resolve().parents[1] / "apps" / "web" / "public" / "landing"
SEED = 20261116

# Brand palette (linear-ish 0..1)
DEEP = np.array([0.020, 0.032, 0.078])  # night surface
SURF = np.array([0.085, 0.125, 0.265])  # lit terrain
RIM = np.array([0.36, 0.55, 1.00])  # #5B78FF-ish limb
CORE = np.array([0.72, 0.86, 1.00])  # hot rim core
ATMO = np.array([0.23, 0.61, 1.00])  # #3A9BFF scattering
VIOLET = np.array([0.61, 0.33, 1.00])  # #9B54FF outer haze
NODE = np.array([0.62, 0.80, 1.00])


def _hash(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray, seed: int) -> np.ndarray:
    h = (ix * 374761393 + iy * 668265263 + iz * 1274126177 + seed * 2654435761) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float64) / 65535.0


def value_noise3(p: np.ndarray, seed: int) -> np.ndarray:
    """Trilinear value noise; p: (N, 3)."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (
                    (f[:, 0] if dx else 1 - f[:, 0])
                    * (f[:, 1] if dy else 1 - f[:, 1])
                    * (f[:, 2] if dz else 1 - f[:, 2])
                )
                out += w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


def fbm(p: np.ndarray, octaves: int, seed: int) -> np.ndarray:
    total, amp, norm = np.zeros(len(p)), 0.5, 0.0
    for o in range(octaves):
        total += amp * value_noise3(p * (2.0**o), seed + o * 101)
        norm += amp
        amp *= 0.52
    return total / norm


def render(w: int, h: int, *, cx: float, cy: float, r: float, stars: int) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    u = (xs - cx) / r
    v = (ys - cy) / r
    d = np.sqrt(u * u + v * v)
    img = np.zeros((h, w, 3))

    # Light from upper right, slightly behind the planet -> a lit limb arc.
    light = np.array([0.55, -0.62, -0.56])
    light /= np.linalg.norm(light)
    l2 = light[:2] / np.linalg.norm(light[:2])

    # ---- stars (masked by the planet later)
    sx = rng.integers(0, w, stars)
    sy = rng.integers(0, h, stars)
    mag = rng.power(6, stars) * 0.9
    tint = np.where(rng.random(stars)[:, None] < 0.2, ATMO, np.array([0.85, 0.9, 1.0]))
    for k in range(stars):
        img[sy[k], sx[k]] += tint[k] * (0.15 + mag[k] * 0.85) * 0.8
        if mag[k] > 0.8:  # a few soft bright ones
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = sy[k] + oy, sx[k] + ox
                if 0 <= yy < h and 0 <= xx < w:
                    img[yy, xx] += tint[k] * 0.18
    # faint deep-space gradient
    gy = ys / h
    img += np.stack([0.006 + 0.01 * gy, 0.009 + 0.014 * gy, 0.025 + 0.03 * gy], axis=-1)

    inside = d < 1.0
    # ---- atmosphere outside the limb
    out_mask = ~inside
    ang = np.zeros_like(d)
    nz = d > 1e-9
    ang[nz] = (u[nz] * l2[0] + v[nz] * l2[1]) / d[nz]  # alignment with light in the image plane
    lit_side = np.clip(0.5 + 0.5 * ang, 0, 1) ** 1.6
    dd = np.clip(d - 1.0, 0, None) * r  # pixels beyond the limb
    near = np.exp(-dd / (0.010 * r)) * (0.25 + 1.6 * lit_side)
    far = np.exp(-dd / (0.065 * r)) * (0.04 + 0.30 * lit_side)
    haze = np.exp(-dd / (0.22 * r)) * 0.05 * lit_side
    atmo = (
        near[..., None] * ATMO
        + far[..., None] * (0.7 * ATMO + 0.3 * VIOLET)
        + haze[..., None] * VIOLET
    )
    img[out_mask] += atmo[out_mask]

    # ---- planet surface
    iu, iv = u[inside], v[inside]
    iz = np.sqrt(np.clip(1 - iu * iu - iv * iv, 0, 1))
    n = np.stack([iu, iv, iz], axis=-1)  # view space, y down, z toward viewer
    # rotate for texture lookup (tilted planet)
    a, b = 0.42, -0.35
    ra = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    rb = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    p = n @ (rb @ ra).T
    terrain = fbm(p * 3.2, 6, SEED)
    detail = fbm(p * 46.0, 4, SEED + 7)
    craters = np.clip((fbm(p * 18.0, 3, SEED + 13) - 0.55) * 7, 0, 1)

    ndl = n @ light
    diffuse = np.clip(ndl, 0, None)
    # wrap lighting so the terminator is soft; night side stays readable but dark
    wrap = np.clip((ndl + 0.35) / 1.35, 0, 1) ** 2.2
    albedo = (
        np.clip(0.30 + 1.25 * (terrain - 0.5) + 0.95 * (detail - 0.5) - 0.45 * craters, 0.02, None)
        + 0.35
    )
    surf = DEEP[None, :] * (0.6 + 0.6 * albedo[:, None]) + (SURF[None, :] * albedo[:, None]) * (
        0.06 + 0.95 * wrap[:, None]
    )
    surf += SURF[None, :] * albedo[:, None] * diffuse[:, None] * 0.45

    # limb glow on the lit side (fresnel-like)
    fres = (1 - iz) ** 4.5
    side = np.clip(
        0.5 + 0.5 * ((iu * l2[0] + iv * l2[1]) / np.maximum(np.sqrt(iu**2 + iv**2), 1e-9)), 0, 1
    )
    limb = fres * side**1.8
    surf += limb[:, None] * (1.15 * RIM) + (fres**6 * side**2.5)[:, None] * 1.2 * CORE

    # graticule (network grid) -- faint, strongest near the lit limb
    lat = np.arcsin(np.clip(p[:, 1], -1, 1))
    lon = np.arctan2(p[:, 0], p[:, 2])
    grid = np.maximum(
        np.exp(-((np.sin(lat * 9) / 0.035) ** 2)), np.exp(-((np.sin(lon * 12) / 0.035) ** 2))
    )
    surf += grid[:, None] * (0.020 + 0.10 * wrap[:, None]) * ATMO * (0.4 + 0.6 * iz[:, None])

    # network node lights: sparse clusters on the darker hemisphere
    nodes_dir = rng.normal(size=(1600, 3))
    nodes_dir /= np.linalg.norm(nodes_dir, axis=1, keepdims=True)
    cluster = fbm(p * 2.2, 3, SEED + 29)
    lights = np.zeros(len(p))
    for nd in nodes_dir:
        cosd = p @ nd
        lights += np.exp(-((1 - cosd) / 0.0000016)) * rng.uniform(0.35, 1.0)
    lights *= np.clip((cluster - 0.45) * 4, 0, 1) * np.clip(1.35 - wrap * 1.2, 0, 1) * iz**0.5
    surf += np.clip(lights, 0, 1.2)[:, None] * NODE * 1.6

    img[inside] = surf

    # ---- tone map, vignette, grain
    vig = 1 - 0.35 * (((xs - w / 2) / w) ** 2 + ((ys - h / 2) / h) ** 2)
    img *= vig[..., None]
    img = 1 - np.exp(-img * 1.35)  # soft filmic shoulder
    img = np.clip(img, 0, 1) ** (1 / 1.08)
    grain = rng.normal(0, 0.012, (h, w, 1))
    img = np.clip(img + grain, 0, 1)
    return (img * 255 + rng.random((h, w, 3))).clip(0, 255).astype(np.uint8)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = {
        # Desktop: horizon rising from lower left to upper right.
        "hero-planet-2400.webp": dict(
            w=2400, h=1350, cx=2400 * 0.98, cy=1350 * 0.40 + 2600, r=2600, stars=1400
        ),
        # Mobile (portrait): a broader curve across the lower half.
        "hero-planet-mobile-1080.webp": dict(
            w=1080, h=1920, cx=1080 * 0.78, cy=1920 * 0.47 + 1500, r=1500, stars=700
        ),
    }
    for name, kw in jobs.items():
        arr = render(kw["w"], kw["h"], cx=kw["cx"], cy=kw["cy"], r=kw["r"], stars=kw["stars"])
        im = Image.fromarray(arr, "RGB")
        im.save(OUT / name, "WEBP", quality=80, method=6)
        # Smaller responsive variants (srcset in components/landing/planet-stage.tsx).
        variants = {
            "hero-planet-2400.webp": [
                (1800, "hero-planet-1800.webp"),
                (1200, "hero-planet-1200.webp"),
            ],
            "hero-planet-mobile-1080.webp": [(540, "hero-planet-mobile-540.webp")],
        }[name]
        for width, vname in variants:
            v = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            v.save(OUT / vname, "WEBP", quality=79, method=6)
        print(name, (OUT / name).stat().st_size // 1024, "KiB")


if __name__ == "__main__":
    main()
