#!/usr/bin/env python3

import argparse
import socket
import struct
import time


MAGIC_IN = b"\xfa\x5a\xa5\xaa"
MAGIC_OUT = b"G1LS"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Forward G1 vendor front laser packets to the ROS host."
    )
    parser.add_argument("--iface", default="eth1")
    parser.add_argument("--laser-ip", default="10.42.0.122")
    parser.add_argument("--local-ip", default="10.42.0.153")
    parser.add_argument("--src-port", type=int, default=2112)
    parser.add_argument(
        "--dst-port",
        type=int,
        default=0,
        help="Laser UDP destination port on this board. Use 0 to accept any port.",
    )
    parser.add_argument("--target-ip", default="10.42.0.101")
    parser.add_argument("--target-port", type=int, default=45557)
    return parser.parse_args()


def main():
    args = parse_args()
    raw = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
    raw.bind((args.iface, 0))

    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    segments = {}
    sequence = 0
    last_report = time.time()
    forwarded = 0

    print(
        f"Forwarding {args.laser_ip}:{args.src_port} -> "
        f"{args.local_ip}:{args.dst_port} to "
        f"{args.target_ip}:{args.target_port}"
    )

    while True:
        packet = raw.recv(65535)
        if len(packet) < 42 or packet[12:14] != b"\x08\x00":
            continue

        ip_header_len = (packet[14] & 0x0F) * 4
        protocol = packet[23]
        src_ip = ".".join(map(str, packet[26:30]))
        dst_ip = ".".join(map(str, packet[30:34]))
        if protocol != 17 or src_ip != args.laser_ip or dst_ip != args.local_ip:
            continue

        udp_offset = 14 + ip_header_len
        src_port, dst_port, udp_len, _ = struct.unpack(
            "!HHHH", packet[udp_offset : udp_offset + 8]
        )
        if src_port != args.src_port:
            continue
        if args.dst_port and dst_port != args.dst_port:
            continue

        payload = packet[udp_offset + 8 : udp_offset + 8 + udp_len - 8]
        if not payload.startswith(MAGIC_IN) or len(payload) < 16:
            continue

        scan_id = payload[8:11]
        segment_id = payload[11]
        if segment_id > 3:
            continue

        data = payload[12:]
        if len(data) % 2:
            data = data[:-1]
        distances = [
            struct.unpack("!H", data[i : i + 2])[0]
            for i in range(0, len(data), 2)
        ]

        segments[(scan_id, segment_id)] = distances
        if not all((scan_id, idx) in segments for idx in range(4)):
            continue

        ranges = []
        for idx in range(4):
            ranges.extend(segments.pop((scan_id, idx)))
        sequence = (sequence + 1) & 0xFFFFFFFF

        message = bytearray()
        message.extend(MAGIC_OUT)
        message.extend(struct.pack("!IdH", sequence, time.time(), len(ranges)))
        message.extend(struct.pack("!" + "H" * len(ranges), *ranges))
        out.sendto(message, (args.target_ip, args.target_port))

        forwarded += 1
        now = time.time()
        if now - last_report >= 5.0:
            print(f"forwarded {forwarded} scans, last_points={len(ranges)}")
            last_report = now


if __name__ == "__main__":
    main()
