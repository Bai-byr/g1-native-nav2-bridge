#!/usr/bin/env python3

"""Generate the Nav2 static map from the G1 native f1.smap map file."""

import argparse
import json
from collections import deque
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--smap",
        type=Path,
        default=Path("robot_data/g1_vendor_map/f1.smap"),
    )
    parser.add_argument(
        "--pgm",
        type=Path,
        default=Path("robot_data/maps/map.pgm"),
    )
    parser.add_argument(
        "--min-component-cells",
        type=int,
        default=6,
        help="Remove only isolated native-map point clusters smaller than this size.",
    )
    args = parser.parse_args()

    smap = json.loads(args.smap.read_text())
    header = smap["header"]
    resolution = float(header["resolution"])
    min_x = float(header["minPos"]["x"])
    min_y = float(header["minPos"]["y"])
    max_x = float(header["maxPos"]["x"])
    max_y = float(header["maxPos"]["y"])
    width = round((max_x - min_x) / resolution) + 1
    height = round((max_y - min_y) / resolution) + 1

    occupied_cells = set()
    for point in smap["normalPosList"]:
        col = round((float(point["x"]) - min_x) / resolution)
        row = height - 1 - round((float(point["y"]) - min_y) / resolution)
        if 0 <= col < width and 0 <= row < height:
            occupied_cells.add((col, row))

    # The native map contains hundreds of one-to-five-cell scan speckles.
    # Keep all meaningful geometry, while removing only these tiny islands.
    retained_cells = set()
    visited = set()
    for cell in occupied_cells:
        if cell in visited:
            continue
        component = []
        queue = deque([cell])
        visited.add(cell)
        while queue:
            col, row = queue.popleft()
            component.append((col, row))
            for delta_col in (-1, 0, 1):
                for delta_row in (-1, 0, 1):
                    neighbor = (col + delta_col, row + delta_row)
                    if neighbor in occupied_cells and neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)

        if len(component) >= args.min_component_cells:
            retained_cells.update(component)

    grid = bytearray([254]) * (width * height)
    for col, row in retained_cells:
        grid[row * width + col] = 0

    args.pgm.parent.mkdir(parents=True, exist_ok=True)
    args.pgm.write_bytes(
        f"P5\n{width} {height}\n255\n".encode("ascii") + bytes(grid)
    )
    print(
        f"wrote {args.pgm}: {width}x{height}, resolution={resolution}, "
        f"origin=({min_x}, {min_y}), map_points={len(retained_cells)}/"
        f"{len(occupied_cells)}"
    )


if __name__ == "__main__":
    main()
