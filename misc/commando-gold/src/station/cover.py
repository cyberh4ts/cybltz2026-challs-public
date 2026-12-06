"""Is something covering the camera?

A hand over the lens is far too close to be in focus, so the picture turns into smooth
colour: dark, or a glow where light gets through the fingers. Laptop privacy screens (a
ThinkPad shows flat grey with a camera icon when the camera is switched off) are smooth
too, apart from the icon. A real scene, even a plain wall, has edges somewhere: the floor,
a door, a person.

So the picture is split into a grid of patches, and it counts as covered when most patches
have almost no detail. The station also needs the picture not to be washed out (see
--cover-brightness in station.py), since an overexposed scene loses its detail too.
"""

import numpy as np

GRID = (6, 8)  # rows, columns of patches
# Width, height the grey picture is shrunk to first, which also evens out sensor noise.
SIZE = (160, 90)


def flat_share(gray: np.ndarray, max_detail: float) -> float:
    """Fraction of patches whose brightness varies by less than `max_detail` (std dev).

    `gray` is a single-channel picture already shrunk to SIZE.
    """
    rows, cols = GRID
    h, w = gray.shape
    patches = gray[: h - h % rows, : w - w % cols].astype(np.float32)
    patches = patches.reshape(rows, h // rows, cols, w // cols)
    return float((patches.std(axis=(1, 3)) < max_detail).mean())
