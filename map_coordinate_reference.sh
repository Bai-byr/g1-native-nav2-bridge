#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ROBOT_XJ_HOME="$SCRIPT_DIR"

OPEN_REFERENCE=1
CHECK_X=""
CHECK_Y=""
GENERATOR_ARGS=()

while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --no-open)
      OPEN_REFERENCE=0
      shift
      ;;
    --check)
      if [[ "$#" -lt 3 ]]; then
        echo "ERROR: --check requires X and Y coordinates" >&2
        exit 2
      fi
      CHECK_X="$2"
      CHECK_Y="$3"
      shift 3
      ;;
    *)
      GENERATOR_ARGS+=("$1")
      shift
      ;;
  esac
done

REFERENCE_PATH="$SCRIPT_DIR/robot_data/maps/map_coordinate_reference.svg"
for ((index = 0; index < ${#GENERATOR_ARGS[@]}; index++)); do
  if [[ "${GENERATOR_ARGS[$index]}" == "--output" ]] \
      && ((index + 1 < ${#GENERATOR_ARGS[@]})); then
    REFERENCE_PATH="${GENERATOR_ARGS[$((index + 1))]}"
  fi
done

if ((${#GENERATOR_ARGS[@]})); then
  python3 "$SCRIPT_DIR/scripts/generate_map_coordinate_reference.py" \
    "${GENERATOR_ARGS[@]}"
else
  python3 "$SCRIPT_DIR/scripts/generate_map_coordinate_reference.py"
fi

open_reference() {
  local reference_path="$1"

  if [[ "$OPEN_REFERENCE" -eq 0 ]]; then
    return
  fi

  if [[ "$(uname -s)" == "Darwin" ]] && command -v open >/dev/null 2>&1; then
    open "$reference_path"
    echo "已打开坐标参考图：$reference_path"
    return
  fi

  if command -v xdg-open >/dev/null 2>&1; then
    local display_value="${DISPLAY:-:0}"
    local display_number="${display_value#:}"
    display_number="${display_number%%.*}"
    local xauthority_value="${XAUTHORITY:-$HOME/.Xauthority}"
    if [[ -S "/tmp/.X11-unix/X${display_number}" ]]; then
      DISPLAY="$display_value" XAUTHORITY="$xauthority_value" \
        xdg-open "$reference_path" >/tmp/g1_map_reference_open.log 2>&1 &
      echo "已在机器人图形桌面打开坐标参考图：$reference_path"
      return
    fi
  fi

  echo "未检测到可用图形桌面，请手动打开：$reference_path"
}

open_reference "$REFERENCE_PATH"

if [[ -n "$CHECK_X" ]]; then
  if [[ -t 0 && "$OPEN_REFERENCE" -eq 1 ]]; then
    read -r -p "请查看参考图，确认坐标后按 Enter 继续检查..."
  fi
  if ((${#GENERATOR_ARGS[@]})); then
    python3 "$SCRIPT_DIR/scripts/generate_map_coordinate_reference.py" \
      "${GENERATOR_ARGS[@]}" --check "$CHECK_X" "$CHECK_Y"
  else
    python3 "$SCRIPT_DIR/scripts/generate_map_coordinate_reference.py" \
      --check "$CHECK_X" "$CHECK_Y"
  fi
fi
