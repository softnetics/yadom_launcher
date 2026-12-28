"""Update a table button's firmware over WiFi.

1. Hold the button 10 s: a 1 s light, then it blinks while it joins the office WiFi and blips every
   2 s once it is ready. It stays in OTA mode for 5 minutes after the last request.
2. From the shooter repo:
       python tools/button_ota.py button_s3                 # builds nothing: sends build/yadom_button.bin
       python tools/button_ota.py button --ip 192.0.2.188
       python tools/button_ota.py button_s3 --mac 02:00:00:00:00:01
   Without --ip it finds the button by its MAC: pings every /24 this PC is on, then reads the ARP
   table (mDNS doesn't get through the office WiFi).

The image is tagged with SipHash-2-4 under the link key in common/link_secrets.h; the button only
writes images with the right tag, and the bootloader rolls back one that doesn't start.
"""
import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from netfind import find_by_mac

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MAC = "02:00:00:00:00:01"   # the XIAO ESP32-S3 button


def siphash24(key: bytes, data: bytes) -> int:
    mask = (1 << 64) - 1

    def rotl(x, b):
        return ((x << b) | (x >> (64 - b))) & mask

    def rounds(v, n):
        v0, v1, v2, v3 = v
        for _ in range(n):
            v0 = (v0 + v1) & mask; v1 = rotl(v1, 13); v1 ^= v0; v0 = rotl(v0, 32)
            v2 = (v2 + v3) & mask; v3 = rotl(v3, 16); v3 ^= v2
            v0 = (v0 + v3) & mask; v3 = rotl(v3, 21); v3 ^= v0
            v2 = (v2 + v1) & mask; v1 = rotl(v1, 17); v1 ^= v2; v2 = rotl(v2, 32)
        return [v0, v1, v2, v3]

    k0 = int.from_bytes(key[:8], "little")
    k1 = int.from_bytes(key[8:], "little")
    v = [0x736F6D6570736575 ^ k0, 0x646F72616E646F6D ^ k1, 0x6C7967656E657261 ^ k0, 0x7465646279746573 ^ k1]
    end = len(data) - len(data) % 8
    for i in range(0, end, 8):
        m = int.from_bytes(data[i:i + 8], "little")
        v[3] ^= m
        v = rounds(v, 2)
        v[0] ^= m
    b = ((len(data) & 0xFF) << 56) | int.from_bytes(data[end:], "little")
    v[3] ^= b
    v = rounds(v, 2)
    v[0] ^= b
    v[2] ^= 0xFF
    v = rounds(v, 4)
    return v[0] ^ v[1] ^ v[2] ^ v[3]


def link_key() -> bytes:
    text = (ROOT / "common" / "link_secrets.h").read_text()
    m = re.search(r"#define\s+YL_KEY\s*\{([^}]*)\}", text)
    key = bytes(int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{2})", m.group(1))) if m else b""
    if len(key) != 16:
        sys.exit("common/link_secrets.h: YL_KEY is not 16 bytes")
    return key


def find_button(mac: str) -> str:
    ip = find_by_mac(mac)
    if not ip:
        sys.exit("button not found: is it in OTA mode (held 10 s, blipping every 2 s)? Or pass --ip")
    return ip


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="button or button_s3 (sends <project>/build/yadom_button.bin), or a .bin path")
    ap.add_argument("--ip", help="the button's IP (skips the search)")
    ap.add_argument("--mac", default=DEFAULT_MAC, help=f"the button's WiFi MAC (default {DEFAULT_MAC})")
    args = ap.parse_args()

    image = Path(args.project)
    if image.suffix != ".bin":
        image = ROOT / args.project / "build" / "yadom_button.bin"
    if not image.is_file():
        sys.exit(f"{image} not found: build it first (idf.py build)")
    data = image.read_bytes()
    tag = f"{siphash24(link_key(), data):016x}"

    ip = args.ip or find_button(args.mac)
    base = f"http://{ip}"
    try:
        info = urllib.request.urlopen(base + "/", timeout=5).read().decode()
    except OSError as e:
        sys.exit(f"{ip} doesn't answer ({e}): is the button in OTA mode?")
    print(info.strip())
    if f"mac {args.mac.lower()}" not in info and not args.ip:
        sys.exit(f"{ip} is not {args.mac}")

    print(f"sending {image.name} ({len(data)} bytes) to {ip} ...")
    req = urllib.request.Request(base + "/ota", data=data, method="POST",
                                 headers={"X-Tag": tag, "Content-Type": "application/octet-stream"})
    try:
        print(urllib.request.urlopen(req, timeout=180).read().decode().strip())
    except urllib.error.HTTPError as e:
        sys.exit(f"refused ({e.code}): {e.read().decode().strip()}")
    print("the button reboots into it, blinks twice and goes back to sleep")


if __name__ == "__main__":
    main()
