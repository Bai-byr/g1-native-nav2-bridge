#!/usr/bin/env python3

import argparse
import ast
import base64
import math
import os
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class MapData:
    yaml_path: Path
    image_path: Path
    width: int
    height: int
    max_value: int
    pixels: bytes
    resolution: float
    origin_x: float
    origin_y: float
    origin_yaw: float
    negate: bool
    occupied_thresh: float
    free_thresh: float

    @property
    def width_m(self):
        return self.width * self.resolution

    @property
    def height_m(self):
        return self.height * self.resolution


def parse_map_yaml(path):
    values = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip()

    required = ("image", "resolution", "origin")
    missing = [key for key in required if key not in values]
    if missing:
        raise ValueError(f"map YAML is missing: {', '.join(missing)}")

    image_value = values["image"].strip("'\"")
    image_path = Path(image_value)
    if not image_path.is_absolute():
        image_path = path.parent / image_path

    origin = ast.literal_eval(values["origin"])
    if not isinstance(origin, (list, tuple)) or len(origin) < 3:
        raise ValueError("map origin must be [x, y, yaw]")

    return {
        "image_path": image_path.resolve(),
        "resolution": float(values["resolution"]),
        "origin_x": float(origin[0]),
        "origin_y": float(origin[1]),
        "origin_yaw": float(origin[2]),
        "negate": bool(int(values.get("negate", "0"))),
        "occupied_thresh": float(values.get("occupied_thresh", "0.65")),
        "free_thresh": float(values.get("free_thresh", "0.25")),
    }


def read_pgm(path):
    with path.open("rb") as stream:
        def next_token():
            token = bytearray()
            while True:
                char = stream.read(1)
                if not char:
                    raise ValueError("unexpected end of PGM header")
                if char == b"#":
                    stream.readline()
                    continue
                if not char.isspace():
                    token.extend(char)
                    break
            while True:
                char = stream.read(1)
                if not char or char.isspace():
                    break
                token.extend(char)
            return bytes(token)

        magic = next_token()
        width = int(next_token())
        height = int(next_token())
        max_value = int(next_token())
        if width <= 0 or height <= 0:
            raise ValueError("PGM dimensions must be positive")
        if not 0 < max_value <= 255:
            raise ValueError("only 8-bit PGM maps are supported")

        if magic == b"P5":
            pixels = stream.read(width * height)
        elif magic == b"P2":
            values = [int(next_token()) for _ in range(width * height)]
            pixels = bytes(values)
        else:
            raise ValueError(f"unsupported PGM format: {magic!r}")

    if len(pixels) != width * height:
        raise ValueError(
            f"PGM pixel data is incomplete: expected {width * height}, "
            f"got {len(pixels)}"
        )
    return width, height, max_value, pixels


def load_map(map_yaml):
    yaml_path = Path(map_yaml).expanduser().resolve()
    metadata = parse_map_yaml(yaml_path)
    width, height, max_value, pixels = read_pgm(metadata["image_path"])
    return MapData(
        yaml_path=yaml_path,
        width=width,
        height=height,
        max_value=max_value,
        pixels=pixels,
        **metadata,
    )


def world_corners(map_data):
    cos_yaw = math.cos(map_data.origin_yaw)
    sin_yaw = math.sin(map_data.origin_yaw)
    corners = []
    for local_x, local_y in (
        (0.0, 0.0),
        (map_data.width_m, 0.0),
        (map_data.width_m, map_data.height_m),
        (0.0, map_data.height_m),
    ):
        corners.append(
            (
                map_data.origin_x + cos_yaw * local_x - sin_yaw * local_y,
                map_data.origin_y + sin_yaw * local_x + cos_yaw * local_y,
            )
        )
    return corners


def axis_aligned_bounds(map_data):
    corners = world_corners(map_data)
    x_values = [point[0] for point in corners]
    y_values = [point[1] for point in corners]
    return min(x_values), max(x_values), min(y_values), max(y_values)


def world_to_pixel(map_data, x, y):
    delta_x = x - map_data.origin_x
    delta_y = y - map_data.origin_y
    cos_yaw = math.cos(map_data.origin_yaw)
    sin_yaw = math.sin(map_data.origin_yaw)
    local_x = cos_yaw * delta_x + sin_yaw * delta_y
    local_y = -sin_yaw * delta_x + cos_yaw * delta_y
    col = math.floor(local_x / map_data.resolution)
    row_from_bottom = math.floor(local_y / map_data.resolution)
    row = map_data.height - 1 - row_from_bottom
    if not (0 <= col < map_data.width and 0 <= row < map_data.height):
        return None
    return col, row


def classify_pixel(map_data, col, row):
    value = map_data.pixels[row * map_data.width + col]
    scaled_value = value / map_data.max_value
    occupancy = scaled_value if map_data.negate else 1.0 - scaled_value
    if occupancy > map_data.occupied_thresh:
        return "occupied"
    if occupancy < map_data.free_thresh:
        return "free"
    return "unknown"


def png_chunk(chunk_type, payload):
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(payload, crc)
    return (
        struct.pack(">I", len(payload))
        + chunk_type
        + payload
        + struct.pack(">I", crc & 0xFFFFFFFF)
    )


def encode_grayscale_png(map_data):
    if map_data.max_value == 255:
        pixels = map_data.pixels
    else:
        pixels = bytes(
            round(value * 255 / map_data.max_value) for value in map_data.pixels
        )
    scanlines = b"".join(
        b"\x00" + pixels[row * map_data.width : (row + 1) * map_data.width]
        for row in range(map_data.height)
    )
    header = struct.pack(
        ">IIBBBBB", map_data.width, map_data.height, 8, 0, 0, 0, 0
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(scanlines, 9))
        + png_chunk(b"IEND", b"")
    )


def format_tick(value):
    if abs(value) < 1e-9:
        value = 0.0
    return f"{value:g}"


def choose_grid_spacing(map_data):
    largest_span = max(map_data.width_m, map_data.height_m)
    if largest_span <= 25.0:
        return 1.0
    if largest_span <= 60.0:
        return 2.0
    if largest_span <= 150.0:
        return 5.0
    return 10.0


def generate_svg(map_data, output_path, grid_spacing):
    if abs(map_data.origin_yaw) > 1e-9:
        raise ValueError(
            "the coordinate-reference SVG currently requires map origin yaw=0"
        )

    max_display_width = 1100.0
    max_display_height = 820.0
    scale = min(
        1.0,
        max_display_width / map_data.width,
        max_display_height / map_data.height,
    )
    display_width = map_data.width * scale
    display_height = map_data.height * scale
    left = 92.0
    top = 72.0
    right = 48.0
    bottom = 190.0
    canvas_width = left + display_width + right
    canvas_height = top + display_height + bottom

    x_min = map_data.origin_x
    x_max = x_min + map_data.width_m
    y_min = map_data.origin_y
    y_max = y_min + map_data.height_m

    def screen_x(world_x):
        return left + (world_x - x_min) / map_data.resolution * scale

    def screen_y(world_y):
        return top + display_height - (world_y - y_min) / map_data.resolution * scale

    png_data = base64.b64encode(encode_grayscale_png(map_data)).decode("ascii")
    elements = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{canvas_width:.0f}" height="{canvas_height:.0f}" '
            f'viewBox="0 0 {canvas_width:.1f} {canvas_height:.1f}">'
        ),
        "<style>",
        "text { font-family: -apple-system, BlinkMacSystemFont, 'Noto Sans CJK SC', "
        "'Microsoft YaHei', sans-serif; fill: #20242a; }",
        ".title { font-size: 22px; font-weight: 600; }",
        ".subtitle { font-size: 14px; fill: #4b5563; }",
        ".tick { font-size: 12px; fill: #374151; }",
        ".legend { font-size: 13px; fill: #20242a; }",
        ".warning { font-size: 13px; fill: #92400e; }",
        ".grid { stroke: #64748b; stroke-width: 1; stroke-opacity: 0.35; "
        "stroke-dasharray: 4 4; }",
        ".axis-x { stroke: #dc2626; stroke-width: 2; }",
        ".axis-y { stroke: #2563eb; stroke-width: 2; }",
        "</style>",
        (
            f'<text class="title" x="{left:.1f}" y="28">'
            "G1 Nav2 地图坐标参考图</text>"
        ),
        (
            f'<text class="subtitle" x="{left:.1f}" y="51">'
            f'X=[{x_min:.3f}, {x_max:.3f}) m　'
            f'Y=[{y_min:.3f}, {y_max:.3f}) m　'
            f'尺寸={map_data.width_m:.2f}×{map_data.height_m:.2f} m　'
            f'分辨率={map_data.resolution:.3f} m/格</text>'
        ),
        (
            f'<rect x="{left:.1f}" y="{top:.1f}" width="{display_width:.1f}" '
            f'height="{display_height:.1f}" fill="#ffffff" stroke="#111827" '
            'stroke-width="1.5"/>'
        ),
        (
            f'<image x="{left:.1f}" y="{top:.1f}" width="{display_width:.1f}" '
            f'height="{display_height:.1f}" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{png_data}"/>'
        ),
    ]

    first_x_tick = math.ceil(x_min / grid_spacing) * grid_spacing
    x_tick = first_x_tick
    while x_tick <= x_max + 1e-9:
        x_pos = screen_x(x_tick)
        axis_class = "axis-x" if abs(x_tick) < 1e-9 else "grid"
        elements.append(
            f'<line class="{axis_class}" x1="{x_pos:.2f}" y1="{top:.2f}" '
            f'x2="{x_pos:.2f}" y2="{top + display_height:.2f}"/>'
        )
        elements.append(
            f'<text class="tick" x="{x_pos:.2f}" '
            f'y="{top + display_height + 22:.2f}" text-anchor="middle">'
            f"{format_tick(x_tick)}</text>"
        )
        x_tick += grid_spacing

    first_y_tick = math.ceil(y_min / grid_spacing) * grid_spacing
    y_tick = first_y_tick
    while y_tick <= y_max + 1e-9:
        y_pos = screen_y(y_tick)
        axis_class = "axis-y" if abs(y_tick) < 1e-9 else "grid"
        elements.append(
            f'<line class="{axis_class}" x1="{left:.2f}" y1="{y_pos:.2f}" '
            f'x2="{left + display_width:.2f}" y2="{y_pos:.2f}"/>'
        )
        elements.append(
            f'<text class="tick" x="{left - 10:.2f}" y="{y_pos + 4:.2f}" '
            f'text-anchor="end">{format_tick(y_tick)}</text>'
        )
        y_tick += grid_spacing

    elements.extend(
        [
            (
                f'<text class="tick" x="{left + display_width / 2:.2f}" '
                f'y="{top + display_height + 50:.2f}" text-anchor="middle">'
                "地图 X 坐标（m，向右增大）</text>"
            ),
            (
                f'<text class="tick" x="20" y="{top + display_height / 2:.2f}" '
                f'text-anchor="middle" transform="rotate(-90 20 '
                f'{top + display_height / 2:.2f})">地图 Y 坐标（m，向上增大）</text>'
            ),
            (
                f'<rect x="{left:.1f}" y="{top + display_height + 77:.1f}" '
                'width="18" height="18" fill="#ffffff" stroke="#111827"/>'
            ),
            (
                f'<text class="legend" x="{left + 27:.1f}" '
                f'y="{top + display_height + 91:.1f}">'
                "白色：静态地图未占用单元（不代表一定可达）</text>"
            ),
            (
                f'<rect x="{left + 360:.1f}" y="{top + display_height + 77:.1f}" '
                'width="18" height="18" fill="#000000" stroke="#111827"/>'
            ),
            (
                f'<text class="legend" x="{left + 387:.1f}" '
                f'y="{top + display_height + 91:.1f}">黑色：静态障碍</text>'
            ),
            (
                f'<line class="axis-x" x1="{left:.1f}" '
                f'y1="{top + display_height + 115:.1f}" x2="{left + 28:.1f}" '
                f'y2="{top + display_height + 115:.1f}"/>'
            ),
            (
                f'<text class="legend" x="{left + 38:.1f}" '
                f'y="{top + display_height + 120:.1f}">红线：X=0</text>'
            ),
            (
                f'<line class="axis-y" x1="{left + 150:.1f}" '
                f'y1="{top + display_height + 115:.1f}" x2="{left + 178:.1f}" '
                f'y2="{top + display_height + 115:.1f}"/>'
            ),
            (
                f'<text class="legend" x="{left + 188:.1f}" '
                f'y="{top + display_height + 120:.1f}">蓝线：Y=0</text>'
            ),
            (
                f'<line class="grid" x1="{left + 300:.1f}" '
                f'y1="{top + display_height + 115:.1f}" x2="{left + 328:.1f}" '
                f'y2="{top + display_height + 115:.1f}"/>'
            ),
            (
                f'<text class="legend" x="{left + 338:.1f}" '
                f'y="{top + display_height + 120:.1f}">'
                f"虚线：{grid_spacing:g} m 网格</text>"
            ),
            (
                f'<text class="warning" x="{left:.1f}" '
                f'y="{top + display_height + 153:.1f}">'
                "选点提示：应选围墙内部的白色区域，并为机器人车体、膨胀层和动态障碍预留安全距离。"
                "</text>"
            ),
            (
                f'<text class="subtitle" x="{left:.1f}" '
                f'y="{top + display_height + 177:.1f}">'
                f"来源：{map_data.yaml_path.name} / {map_data.image_path.name}"
                "</text>"
            ),
            "</svg>",
        ]
    )
    output_path.write_text("\n".join(elements) + "\n", encoding="utf-8")


def default_map_yaml():
    project_root = Path(
        os.environ.get("ROBOT_XJ_HOME", Path(__file__).resolve().parents[1])
    )
    return project_root / "robot_data" / "maps" / "map.yaml"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Print Nav2 map bounds and generate an annotated SVG reference."
    )
    parser.add_argument(
        "--map-yaml",
        type=Path,
        default=default_map_yaml(),
        help="Nav2 map YAML (default: robot_data/maps/map.yaml)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output SVG (default: next to map YAML)",
    )
    parser.add_argument(
        "--grid",
        type=float,
        help="Grid spacing in metres (default: selected from map size)",
    )
    parser.add_argument(
        "--check",
        nargs=2,
        type=float,
        metavar=("X", "Y"),
        help="Also classify one map coordinate",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    map_data = load_map(args.map_yaml)
    x_min, x_max, y_min, y_max = axis_aligned_bounds(map_data)
    print(
        f"Map size: {map_data.width} x {map_data.height} cells, "
        f"{map_data.width_m:.2f} x {map_data.height_m:.2f} m"
    )
    print(f"Outer X range: [{x_min:.3f}, {x_max:.3f}) m")
    print(f"Outer Y range: [{y_min:.3f}, {y_max:.3f}) m")
    print(
        "Note: these are raster bounds, not a guaranteed navigable rectangle. "
        "Choose an interior free area with safety clearance."
    )

    if args.check:
        x, y = args.check
        pixel = world_to_pixel(map_data, x, y)
        if pixel is None:
            print(f"Coordinate ({x:.3f}, {y:.3f}) is outside the map")
        else:
            state = classify_pixel(map_data, *pixel)
            print(
                f"Coordinate ({x:.3f}, {y:.3f}) -> "
                f"pixel ({pixel[0]}, {pixel[1]}), static state={state}"
            )

    output_path = args.output
    if output_path is None:
        output_path = args.map_yaml.resolve().parent / "map_coordinate_reference.svg"
    else:
        output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    grid_spacing = args.grid or choose_grid_spacing(map_data)
    if not math.isfinite(grid_spacing) or grid_spacing <= 0.0:
        raise ValueError("--grid must be a positive finite number")
    generate_svg(map_data, output_path, grid_spacing)
    print(f"Wrote coordinate reference: {output_path}")


if __name__ == "__main__":
    main()
