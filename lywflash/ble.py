"""Bluetooth part: scanning, Mi login and Telink OTA.

Python port of the relevant parts of pvvx's TelinkMiFlasher.html
(https://github.com/pvvx/ATC_MiThermometer). Every write goes only to the
device whose MAC (from its own Xiaomi advertisement) matches the chosen one.
"""
import asyncio
import hashlib
import hmac
import logging
import os
import struct
import time

from bleak import BleakClient, BleakScanner

from .fw import crc16_modbus

log = logging.getLogger("lywflash")

UUID_FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"
UUID_FCD2 = "0000fcd2-0000-1000-8000-00805f9b34fb"
UUID_ENC10 = "00000010-0000-1000-8000-00805f9b34fb"
UUID_ENC19 = "00000019-0000-1000-8000-00805f9b34fb"
UUID_SPEED = "ebe0ccd8-7a0a-4b0c-8a1a-6ff2997da3a6"
UUID_OTA = "00010203-0405-0607-0809-0a0b0c0d2b12"
DIS = {"2a26": "fw", "2a27": "hw", "2a28": "sw"}
SUPPORTED_FW = "2.1.1_0159"
OTA_ERR = ["Success", "Lost one or more packets", "CRC error in data", "Writing data to flash",
           "Lost last one or more packets", "Timeout", "Firmware CRC check"]


class FlashError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


# ------------------------------------------------------------------ crypto --
def hkdf(ikm: bytes, salt: bytes, info: bytes, length: int = 64) -> bytes:
    prk = hmac.new(salt or b"\x00" * 32, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def login_values(token: bytes, r_app: bytes, r_dev: bytes):
    """do_login_generate: (expected device info, info to send)."""
    dk = hkdf(token, r_app + r_dev, b"mible-login-info")
    expected = hmac.new(dk[:16], r_dev + r_app, hashlib.sha256).digest()
    send = hmac.new(dk[16:32], r_app + r_dev, hashlib.sha256).digest()
    return expected, send


# ---------------------------------------------------------- advertisements --
def mac_from_fe95(sd: bytes):
    """MiBeacon: frame ctrl(2) product(2) counter(1) [MAC(6) if bit 0x10]."""
    if len(sd) < 11 or not (sd[0] & 0x10):
        return None
    return ":".join(f"{b:02X}" for b in reversed(sd[5:11]))


def parse_bthome(sd: bytes) -> dict:
    """BTHome v2, unencrypted; only the objects the ATC firmware sends by default."""
    if not sd or sd[0] & 0x01 or (sd[0] >> 5) != 2:
        return {}
    sizes = {0x00: 1, 0x01: 1, 0x02: 2, 0x03: 2, 0x0C: 2, 0x10: 1, 0x11: 1, 0x2E: 1, 0x45: 2}
    out, i = {}, 1
    while i < len(sd):
        oid = sd[i]
        n = sizes.get(oid)
        if n is None or i + 1 + n > len(sd):
            break
        v = int.from_bytes(sd[i + 1:i + 1 + n], "little", signed=oid in (0x02, 0x45))
        if oid == 0x01:
            out["battery"] = v
        elif oid == 0x02:
            out["temp"] = v / 100
        elif oid == 0x45:
            out["temp"] = v / 10
        elif oid == 0x03:
            out["hum"] = v / 100
        elif oid == 0x2E:
            out["hum"] = v
        elif oid == 0x0C:
            out["volt"] = v / 1000
        i += 1 + n
    return out


def atc_name(mac: str) -> str:
    return "ATC_" + mac.replace(":", "").upper()[-6:]


async def scan(macs, secs: float = 20, tick=None, stop_when_all: bool = False) -> dict:
    """Find the given MACs. -> {mac: {'dev','state'('stock'|'atc'),'rssi','bthome'}}"""
    want = {m.upper() for m in macs}
    by_name = {atc_name(m): m.upper() for m in want}
    hits = {}

    def cb(d, a):
        name = a.local_name or d.name or ""
        sd = a.service_data.get(UUID_FE95)
        mac = mac_from_fe95(sd) if sd is not None else None
        if mac in want:
            hits[mac] = {"dev": d, "state": "stock", "rssi": a.rssi, "bthome": {}}
        elif name in by_name:
            m = by_name[name]
            bt = parse_bthome(a.service_data.get(UUID_FCD2, b""))
            prev = hits.get(m, {}).get("bthome") or {}
            hits[m] = {"dev": d, "state": "atc", "rssi": a.rssi, "bthome": {**prev, **bt}}

    async with BleakScanner(cb):
        t0 = time.time()
        while time.time() - t0 < secs:
            if tick:
                tick(time.time() - t0, secs, len(hits))
            if stop_when_all and want <= set(hits) and all(
                    h["state"] == "stock" or "temp" in h["bthome"] for h in hits.values()):
                break
            await asyncio.sleep(0.25)
    return hits


# ------------------------------------------------------------- GATT helpers --
async def _wr(c: BleakClient, uuid, data: bytes):
    """Like Chrome's writeValue: with response only if the characteristic supports 'write'."""
    ch = c.services.get_characteristic(uuid) if isinstance(uuid, str) else uuid
    await c.write_gatt_char(ch, data, response="write" in ch.properties)


async def read_dis(c: BleakClient) -> dict:
    info = {}
    for s in c.services:
        for ch in s.characteristics:
            k = ch.uuid[4:8]
            if k in DIS and "read" in ch.properties:
                try:
                    info[DIS[k]] = (await c.read_gatt_char(ch)).decode(errors="replace").strip("\x00 ")
                except Exception:
                    pass
    return info


async def mi_login(c: BleakClient, token: bytes, timeout: float = 30) -> bool:
    q = asyncio.Queue()
    await c.start_notify(UUID_ENC10, lambda _, v: q.put_nowait(("10", bytes(v).hex())))
    await c.start_notify(UUID_ENC19, lambda _, v: q.put_nowait(("19", bytes(v).hex())))

    async def w19(h): await _wr(c, UUID_ENC19, bytes.fromhex(h))
    async def w10(h): await _wr(c, UUID_ENC10, bytes.fromhex(h))

    st = {}

    async def send_login():
        st["r_app"] = os.urandom(16)
        st["s"] = 0
        await w10("24000000")
        await w19("0000000b0100")

    await send_login()
    t_end = time.time() + timeout
    while time.time() < t_end:
        try:
            src, v = await asyncio.wait_for(q.get(), t_end - time.time())
        except asyncio.TimeoutError:
            break
        s = st["s"]
        if src == "10":
            log.debug("enc10 %s", v)
            if v in ("21000000", "e2000000"):
                return True
            if v in ("22000000", "23000000", "e0000000"):
                return False
            continue
        if v[:6] == "000004":
            await w19("00000500" + v[8:] if v[6:8] == "00" else "00000501" + v[8:])
            if v[6:8] == "01":
                await asyncio.sleep(0.25)
                await send_login()
            continue
        if s == 0 and v == "00000101":
            st["s"] = 1
            await w19("0100" + st["r_app"].hex())
        elif s == 1 and v == "0000000d0100":
            st["s"] = 2
            await w19("00000101")
        elif s == 1 and v[:8] == "0000020d":
            st["s"] = 12
            st["exp"], st["snd"] = login_values(token, st["r_app"], bytes.fromhex(v[8:]))
            await w19("00000300")
        elif s == 2 and v[:4] == "0100":
            st["s"] = 3
            st["exp"], st["snd"] = login_values(token, st["r_app"], bytes.fromhex(v[4:]))
            await w19("00000100")
        elif s == 3 and v == "0000000c0200":
            st["s"] = 4
            await w19("00000101")
        elif s == 12 and v[:8] == "0000020c":
            st["s"] = 13
            await w19("00000300")
            if st["exp"].hex() == v[8:]:
                await w19("0000000a0100")
            else:
                st["s"] = 0
                await w19("00000100")
                return False
        elif s == 4 and v[:4] == "0100":
            st["s"] = 5
            st["info"] = v[4:]
        elif s == 5 and v[:4] == "0200":
            st["s"] = 6
            st["info"] += v[4:]
            await w19("00000100")
            await w19("0000000a0200")
        elif s == 6 and v == "00000101":
            st["s"] = 7
            h = st["snd"].hex()
            await w19("0100" + h[:36])
            await w19("0200" + h[36:72])
        elif s == 13 and v == "00000101":
            st["s"] = 14
            await w19("0100" + st["snd"].hex())
        elif s == 14 and v == "00000100":
            st["s"] = 0
    return False


async def _ota(c: BleakClient, img: bytes, progress=None):
    blocks = len(img) // 16
    ch = c.services.get_characteristic(UUID_OTA)
    if ch is None:
        raise FlashError("no_ota")
    resp = "write" in ch.properties
    try:
        await _wr(c, UUID_SPEED, bytes.fromhex("1e0000"))
    except Exception as e:  # optional speed-up only
        log.debug("speed setting skipped: %s", e)
    await asyncio.sleep(0.5)
    await c.write_gatt_char(ch, bytes.fromhex("00ff"), response=resp)
    await c.write_gatt_char(ch, bytes.fromhex("01ff"), response=resp)
    await asyncio.sleep(0.3)
    for n in range(blocks):
        pkt = struct.pack("<H", n) + img[n * 16:(n + 1) * 16]
        pkt += struct.pack("<H", crc16_modbus(pkt))
        await c.write_gatt_char(ch, pkt, response=resp)
        if (n + 1) % 8 == 0:
            r = await c.read_gatt_char(ch)
            if len(r) and r[0] != 0:
                e = r[0]
                raise FlashError("ota_error", f"block {n}: {OTA_ERR[e] if e < len(OTA_ERR) else e}")
            if progress:
                progress(n + 1, blocks)
    last = blocks - 1
    await c.write_gatt_char(ch, bytes.fromhex("02ff") + struct.pack("<HH", last, (~last) & 0xFFFF),
                            response=resp)
    if progress:
        progress(blocks, blocks)
    # Writes without response are queued: a read waits until everything has gone out.
    try:
        r = await c.read_gatt_char(ch)
        log.debug("status after end: %s", r.hex())
    except Exception as e:
        log.debug("status read after end failed (already rebooting?): %s", e)
    # The device disconnects by itself when it accepted the image and reboots.
    t1 = time.time()
    while c.is_connected and time.time() - t1 < 60:
        await asyncio.sleep(0.5)
    if c.is_connected:
        raise FlashError("no_reboot")
    log.debug("device disconnected %.1f s after end", time.time() - t1)


async def flash_one(mac: str, token: bytes, img: bytes, progress=None, status=None, attempts: int = 3):
    """Find the stock device by MAC, check its firmware, log in, send one image."""
    mac = mac.upper()
    last_err = None
    for attempt in range(1, attempts + 1):
        if status:
            status("searching")
        hits = await scan([mac], secs=40, stop_when_all=True)
        hit = hits.get(mac)
        if not hit:
            last_err = FlashError("not_found")
            continue
        if hit["state"] != "stock":
            raise FlashError("not_stock")
        try:
            if status:
                status("connecting")
            async with BleakClient(hit["dev"], timeout=30) as c:
                info = await read_dis(c)
                log.info("device %s rssi %s dis %s", mac, hit["rssi"], info)
                if not info.get("fw", "").startswith(SUPPORTED_FW):
                    raise FlashError("unsupported_fw", info.get("fw", "?"))
                if status:
                    status("login")
                if not await mi_login(c, token):
                    raise FlashError("login_failed")
                if status:
                    status("sending")
                await _ota(c, img, progress)
                return info
        except FlashError as e:
            if e.code in ("unsupported_fw", "login_failed", "not_stock", "ota_error", "no_reboot"):
                raise
            last_err = e
        except Exception as e:  # BLE hiccup: retry the whole step (nothing was committed)
            log.warning("attempt %d failed: %r", attempt, e)
            last_err = FlashError("ble", repr(e))
        await asyncio.sleep(3)
    raise last_err or FlashError("not_found")
