"""Lightweight visual regression diff for PKBN.
Compares two rendered PNG/JPG images and reports changed pixel ratio and mean
error so AI agents can verify lighting/geometry edits without loading both images
into context. Optionally writes a highlighted diff PNG heatmap.
"""
from __future__ import annotations

from pathlib import Path


def diff_images(
    old_path: str | Path,
    new_path: str | Path,
    threshold: float = 0.02,
    pixel_tolerance: int = 12,
    out_path: str | Path | None = None,
) -> dict:
    """Compare two images and return compact visual diff metrics."""
    try:
        from PIL import Image, ImageChops
    except ImportError as exc:
        raise RuntimeError("pkbn diff requires Pillow (`pip install pillow`).") from exc

    p_old = Path(old_path).resolve()
    p_new = Path(new_path).resolve()
    if not p_old.is_file():
        raise FileNotFoundError(f"Old image not found: {p_old}")
    if not p_new.is_file():
        raise FileNotFoundError(f"New image not found: {p_new}")

    with Image.open(p_old) as im_a, Image.open(p_new) as im_b:
        rgb_a = im_a.convert("RGB")
        rgb_b = im_b.convert("RGB")
        same_size = rgb_a.size == rgb_b.size
        size_a, size_b = rgb_a.size, rgb_b.size
        if not same_size:
            rgb_b = rgb_b.resize(rgb_a.size, Image.Resampling.BILINEAR)

        diff_im = ImageChops.difference(rgb_a, rgb_b)
        raw = diff_im.tobytes()
        total_pixels = rgb_a.width * rgb_a.height
        changed = 0
        sum_err = 0
        max_err = 0
        for i in range(0, len(raw), 3):
            dr, dg, db = raw[i], raw[i + 1], raw[i + 2]
            m = dr if dr >= dg else dg
            if db > m:
                m = db
            if m > max_err:
                max_err = m
            if m > pixel_tolerance:
                changed += 1
            sum_err += dr + dg + db

        changed_ratio = (changed / total_pixels) if total_pixels else 0.0
        mean_abs_diff = (sum_err / (len(raw) * 255.0)) if raw else 0.0

        saved_out: str | None = None
        if out_path is not None:
            out_p = Path(out_path).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            # Amplify differences for easy human inspection
            boosted = diff_im.point(lambda c: min(255, c * 4))
            boosted.save(out_p)
            saved_out = str(out_p)

    return {
        "old": str(p_old),
        "new": str(p_new),
        "same_size": same_size,
        "old_size": list(size_a),
        "new_size": list(size_b),
        "total_pixels": total_pixels,
        "changed_pixels": changed,
        "changed_ratio": round(changed_ratio, 5),
        "mean_abs_diff": round(mean_abs_diff, 5),
        "max_diff_u8": max_err,
        "threshold": threshold,
        "pixel_tolerance": pixel_tolerance,
        "passed": changed_ratio <= threshold,
        "diff_image": saved_out,
    }
