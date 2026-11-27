#!/usr/bin/env python3
"""Generate deterministic W1/W2 input vectors for unified SAIF power measurement."""

from __future__ import annotations

import argparse
from pathlib import Path
import random

DEFAULT_SEEDS: dict[str, int] = {
    "W1": 0x5A170001,
    "W2": 0x5A170002,
}


def gen(workload: str, n: int, seed: int | None = None) -> list[tuple[int, int, int, int]]:
    """Generate `n` deterministic (a, b, c, cfg_n) tuples for workload W1 or W2."""
    wl = workload.upper()
    if wl not in DEFAULT_SEEDS:
        raise ValueError(f"Unsupported workload '{workload}'; expected W1 or W2")
    if n <= 0:
        raise ValueError(f"n must be positive, got {n}")
    actual_seed = DEFAULT_SEEDS[wl] if seed is None else seed
    rng = random.Random(actual_seed)

    rows: list[tuple[int, int, int, int]] = []
    for _ in range(n):
        a = rng.getrandbits(32)
        b = rng.getrandbits(32)
        c = rng.getrandbits(32)
        cfg_n = 12 if wl == "W1" else rng.randrange(13)
        rows.append((a, b, c, cfg_n))
    return rows


def write_vectors_hex(vectors: list[tuple[int, int, int, int]], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        for a, b, c, cfg_n in vectors:
            fh.write(f"{a:08x} {b:08x} {c:08x} {cfg_n:x}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workload", required=True, choices=["W1", "W2"])
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--seed", type=lambda x: int(x, 0), default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    vecs = gen(args.workload, args.n, args.seed)
    write_vectors_hex(vecs, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
