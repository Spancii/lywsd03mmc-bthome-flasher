"""Firmware files: download (pinned pvvx commit + SHA-256) and OTA image building.

The image building is a Python port of pvvx's TelinkMiFlasher.html
(testOTAFirmware + getSignFile); output is verified byte-for-byte against
the original JavaScript (see selftest.py).
"""
import hashlib
import struct
import zlib

import requests

# Pinned, tested source: https://github.com/pvvx/ATC_MiThermometer
PVVX_COMMIT = "40f00f7bb6a1a51c0800ef08cd3f99d3be5d2522"
BASE_URL = f"https://raw.githubusercontent.com/pvvx/ATC_MiThermometer/{PVVX_COMMIT}/"

FILES = {
    "orig": ("bin/Original/Original_OTA_Xiaomi_LYWSD03MMC_v2.1.1_0159c.bin",
             "dae96dacf0ddeb29a02a7ef5ede7ce7b7c76e84eeb89fe53b4603515fbd4381b"),
    "atc": ("bin/ATC_v59.bin",
            "3b1cc457c27ff1946c8d5c915b236b13075461f6f27f1125ace95e7bef37577e"),
    "sign": ("signfiles/sign_2.1.1_0159c.bin",
             "e6e9f1fb5082373e4700bf511762a4ce25c8d6d33b0f26c2dfc13c7a4b301f77"),
}
# SHA-256 of the finished OTA images, as produced by the TelinkMiFlasher JavaScript.
IMAGE_SHA = {
    "orig": "dae96dacf0ddeb29a02a7ef5ede7ce7b7c76e84eeb89fe53b4603515fbd4381b",
    "atc": "40ded42e1a99329a7ef6f46b84a64345d40a6ea4e56bfa637fcb187bad390d7c",
}
ATC_VERSION = "5.9"
MAX_BLE_OTA = 0x20000


class FirmwareError(Exception):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def download(key: str, progress=None, timeout: float = 30) -> bytes:
    path, want = FILES[key]
    r = requests.get(BASE_URL + path, stream=True, timeout=timeout)
    r.raise_for_status()
    total = int(r.headers.get("content-length") or 0)
    buf = bytearray()
    for chunk in r.iter_content(8192):
        buf += chunk
        if progress:
            progress(len(buf), total)
    data = bytes(buf)
    if sha256(data) != want:
        raise FirmwareError(f"{path}: SHA-256 mismatch")
    return data


def crc32_js(b: bytes) -> int:
    """The flasher's crc32: init -1 but NO final XOR (== ~zlib.crc32)."""
    return zlib.crc32(b) ^ 0xFFFFFFFF


def crc16_modbus(b: bytes) -> int:
    crc = 0xFFFF
    for x in b:
        crc ^= x
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def check_telink(data: bytes) -> str:
    """testOTAFirmware (non-Zigbee path): 'ok' | 'sign' | error text."""
    if len(data) < 1024:
        return "too small"
    if len(data) > MAX_BLE_OTA:
        return f"too large ({len(data)} > {MAX_BLE_OTA})"
    if struct.unpack_from("<I", data, 8)[0] != 0x544C4E4B:
        return "not a Telink OTA header"
    hsize = struct.unpack_from("<I", data, 0x18)[0]
    if hsize > len(data) or (hsize & 0x0F) != 4:
        return "bad size field"
    if crc32_js(data[:hsize - 4]) != struct.unpack_from("<I", data, hsize - 4)[0]:
        return "CRC error in file"
    if hsize < len(data) and len(data) - hsize > 1024 and \
            data[hsize:hsize + 12].hex() == "000000004d49ef54464f5441":
        return "sign"
    return "ok"


def add_sign(fw: bytes, sign: bytes) -> bytes:
    """Exact port of getSignFile."""
    fwsize = len(fw)
    c = bytearray(sign)
    cl = c[0] | (c[1] << 8)
    if cl < 64 or cl > len(c):
        raise FirmwareError("invalid sign file")
    crc = crc32_js(bytes(c[:cl]))
    c[0x14:0x18] = struct.pack("<I", fwsize)
    out = bytearray(fw) + b"\x00\x00\x00\x00" + c[4:cl]
    if cl < len(c):
        x = c[cl] | (c[cl + 1] << 8)
        cl += 2
        xdata = bytearray(b"\xff" * ((crc ^ x) & 0xFFFF))
        crc = (crc & 0xFFFF0000) | x
        while cl < len(c):
            x = c[cl] | (c[cl + 1] << 8)
            cl += 2
            lx = (crc ^ x) & 0xFFFF
            crc = (crc & 0xFFFF0000) | x
            x = struct.unpack_from("<I", c, cl)[0]
            cl += 4
            crc ^= x
            for i in range(4):  # JS silently drops out-of-range writes
                if lx + i < len(xdata):
                    xdata[lx + i] = (crc >> (8 * i)) & 0xFF
            crc = x
        out += xdata
    return bytes(out)


def build_image(data: bytes, sign: bytes) -> bytes:
    st = check_telink(data)
    if st == "ok":
        img = add_sign(data, sign)
    elif st == "sign":
        img = data
    else:
        raise FirmwareError(st)
    if len(img) % 16:
        img += b"\xff" * (16 - len(img) % 16)
    if len(img) > MAX_BLE_OTA:
        raise FirmwareError(f"image too large: {len(img)}")
    return img


def build_all(files: dict) -> dict:
    """files: {'orig','atc','sign'} -> {'orig': img, 'atc': img}, verified against the JS output."""
    out = {}
    for k in ("orig", "atc"):
        img = build_image(files[k], files["sign"])
        if sha256(img) != IMAGE_SHA[k]:
            raise FirmwareError(f"{k}: built image differs from the reference")
        out[k] = img
    return out
