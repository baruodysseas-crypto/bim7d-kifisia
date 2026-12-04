"""Surface detail maps for the 3D view (web/textures): a normal map (_n.jpg) for every colour texture, derived from its
brightness as a height field, and a tileable fine plaster (stucco) / concrete set for the walls and the frame.
Run once after adding a texture:  python tools/make_texture_maps.py"""
from pathlib import Path
import numpy as np
from PIL import Image

TEX = Path(__file__).resolve().parents[1] / "web" / "textures"
# how strong the relief reads, per texture (plaster and concrete fine, tiles show their joints, wood its grain)
STRENGTH = {"plaster": 2.2, "stucco": 3.0, "concrete": 3.0, "tile_light": 4.0, "tile_dark": 4.0, "stone_slab": 4.0, "marble_light": 1.5,
            "wood_floor": 2.5, "wood_planks": 3.5, "veneer_warm": 1.5, "veneer_dark": 1.5, "shingles": 5.0, "grass": 3.0, "soil": 4.0,
            "foliage": 3.0}


def _blur(a, r):
    if r <= 0:
        return a
    k = np.ones(2 * r + 1) / (2 * r + 1)
    a = np.apply_along_axis(lambda v: np.convolve(np.concatenate([v[-r:], v, v[:r]]), k, "valid"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.concatenate([v[-r:], v, v[:r]]), k, "valid"), 1, a)


def normal_map(h, strength):
    """Tileable normal map (wrap-around gradients) from a height field in 0..1."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def tile_noise(size, rng, octaves=((4, 0.5), (16, 0.3), (64, 0.15), (256, 0.05))):
    """Tileable value noise (sum of bilinear upsampled random grids)."""
    out = np.zeros((size, size))
    for cells, amp in octaves:
        g = rng.random((cells, cells))
        xs = np.arange(size) * cells / size
        i0 = np.floor(xs).astype(int); f = xs - i0; i1 = (i0 + 1) % cells
        f = f * f * (3 - 2 * f)
        row = g[:, i0] * (1 - f) + g[:, i1] * f
        out += amp * (row[i0, :] * (1 - f)[:, None] + row[i1, :] * f[:, None])
    return (out - out.min()) / (out.max() - out.min())


def main():
    rng = np.random.default_rng(7)
    # plaster: fine trowelled render, almost white (the element colour tints it)
    h = tile_noise(1024, rng)
    grain = _blur(rng.random((1024, 1024)), 1)
    hp = 0.75 * h + 0.25 * grain
    alb = 0.93 + 0.07 * (hp - 0.5)
    Image.fromarray((np.clip(alb, 0, 1) * 255).astype(np.uint8)).convert("RGB").save(TEX / "plaster.jpg", quality=88)
    normal_map(_blur(hp, 1), STRENGTH["plaster"]).save(TEX / "plaster_n.jpg", quality=90)
    for f in sorted(TEX.glob("*.jpg")):
        if f.stem.endswith("_n") or f.stem == "plaster":
            continue
        g = np.asarray(Image.open(f).convert("L"), dtype=float) / 255.0
        normal_map(_blur(g, 1), STRENGTH.get(f.stem, 3.0)).save(TEX / f"{f.stem}_n.jpg", quality=90)
        print(f.stem)


if __name__ == "__main__":
    main()
