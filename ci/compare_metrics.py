"""Fail when a fresh run gives other numbers than the ones published in the repository.

Run:  python ci/compare_metrics.py published.json fresh.json
"""

import json
import math
import sys
from collections.abc import Iterator
from pathlib import Path

RELATIVE_TOLERANCE = 1e-6  # linear algebra libraries differ in the last digits


def flatten(value: object, path: str = "") -> Iterator[tuple[str, object]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from flatten(item, f"{path}[{index}]")
    else:
        yield path, value


def same(a: object, b: object) -> bool:
    if isinstance(a, int | float) and isinstance(b, int | float):
        return math.isclose(a, b, rel_tol=RELATIVE_TOLERANCE, abs_tol=1e-9)
    return a == b


def main() -> int:
    published, fresh = (dict(flatten(json.loads(Path(p).read_text(encoding="utf-8")))) for p in sys.argv[1:3])
    different = [k for k in published.keys() | fresh.keys() if not same(published.get(k), fresh.get(k))]
    for key in sorted(different)[:20]:
        print(f"{key}: published {published.get(key)}, fresh {fresh.get(key)}")
    print(f"{len(published)} published numbers, {len(different)} differ")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
