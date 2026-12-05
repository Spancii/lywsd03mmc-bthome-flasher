"""Xiaomi cloud: QR-code login and device list.

Ported from Xiaomi-cloud-tokens-extractor by Piotr Machowski (MIT License)
https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor
Only the QR login and the device-list calls are kept.
"""
import base64
import hashlib
import json
import os
import random
import time

import requests

SERVERS = ["de", "cn", "us", "ru", "tw", "sg", "in", "i2"]
THERMO_MODELS = {"miaomiaoce.sensor_ht.t2"}  # LYWSD03MMC


class CloudError(Exception):
    pass


def _rc4_drop1024(key: bytes, data: bytes) -> bytes:
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 0xFF
        s[i], s[j] = s[j], s[i]
    i = j = 0
    out = bytearray()
    for n in range(1024 + len(data)):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        if n >= 1024:
            out.append(data[n - 1024] ^ s[(s[i] + s[j]) & 0xFF])
    return bytes(out)


def _to_json(text: str):
    return json.loads(text.replace("&&&START&&&", ""))


class XiaomiCloud:
    def __init__(self):
        rnd = lambda a, b, n: "".join(chr(random.randint(a, b)) for _ in range(n))
        self._agent = f"{rnd(97, 122, 18)}-{rnd(65, 69, 13)} APP/com.xiaomi.mihome APPV/10.5.201"
        self._s = requests.session()
        self._ssecurity = None
        self.user_id = None
        self._service_token = None
        self._lp_url = None
        self._timeout = 300
        self.login_url = None

    # ------------------------------------------------------------ QR login --
    def get_qr(self) -> bytes:
        r = self._s.get("https://account.xiaomi.com/longPolling/loginUrl", params={
            "_qrsize": "480", "qs": "%3Fsid%3Dxiaomiio%26_json%3Dtrue",
            "callback": "https://sts.api.io.mi.com/sts", "_hasLogo": "false",
            "sid": "xiaomiio", "serviceParam": "", "_locale": "en_GB",
            "_dc": str(int(time.time() * 1000))}, timeout=20)
        if r.status_code != 200:
            raise CloudError(f"loginUrl HTTP {r.status_code}")
        d = _to_json(r.text)
        if "qr" not in d:
            raise CloudError("no QR in response")
        self._lp_url, self.login_url = d["lp"], d["loginUrl"]
        self._timeout = d.get("timeout", 300)
        img = self._s.get(d["qr"], timeout=20)
        if img.status_code != 200:
            raise CloudError(f"QR image HTTP {img.status_code}")
        return img.content

    def wait_for_scan(self) -> None:
        t0 = time.time()
        while True:
            try:
                r = self._s.get(self._lp_url, timeout=10)
            except requests.exceptions.Timeout:
                if time.time() - t0 > self._timeout:
                    raise CloudError("QR timeout")
                continue
            if r.status_code == 200:
                break
            if time.time() - t0 > self._timeout:
                raise CloudError(f"long polling HTTP {r.status_code}")
            time.sleep(1)
        d = _to_json(r.text)
        self.user_id = d["userId"]
        self._ssecurity = d["ssecurity"]
        loc = self._s.get(d["location"], headers={"content-type": "application/x-www-form-urlencoded"},
                          timeout=20)
        if loc.status_code != 200 or "serviceToken" not in loc.cookies:
            raise CloudError("no service token")
        self._service_token = loc.cookies["serviceToken"]

    # ----------------------------------------------------------- API calls --
    def _signed_nonce(self, nonce: str) -> str:
        return base64.b64encode(hashlib.sha256(
            base64.b64decode(self._ssecurity) + base64.b64decode(nonce)).digest()).decode()

    @staticmethod
    def _enc_signature(url, method, signed_nonce, params):
        p = [method.upper(), url.split("com")[1].replace("/app/", "/")]
        p += [f"{k}={v}" for k, v in params.items()]
        p.append(signed_nonce)
        return base64.b64encode(hashlib.sha1("&".join(p).encode()).digest()).decode()

    def _call(self, country: str, path: str, data: str):
        url = "https://" + ("" if country == "cn" else country + ".") + "api.io.mi.com/app" + path
        nonce = base64.b64encode(os.urandom(8) + int(time.time() * 1000 / 60000).to_bytes(4, "big")).decode()
        sn = self._signed_nonce(nonce)
        key = base64.b64decode(sn)
        params = {"data": data}
        params["rc4_hash__"] = self._enc_signature(url, "POST", sn, params)
        for k, v in params.items():
            params[k] = base64.b64encode(_rc4_drop1024(key, v.encode())).decode()
        params.update({"signature": self._enc_signature(url, "POST", sn, params),
                       "ssecurity": self._ssecurity, "_nonce": nonce})
        headers = {"Accept-Encoding": "identity", "User-Agent": self._agent,
                   "Content-Type": "application/x-www-form-urlencoded",
                   "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2", "MIOT-ENCRYPT-ALGORITHM": "ENCRYPT-RC4"}
        cookies = {"userId": str(self.user_id), "yetAnotherServiceToken": str(self._service_token),
                   "serviceToken": str(self._service_token), "locale": "en_GB", "timezone": "GMT+01:00",
                   "is_daylight": "0", "dst_offset": "0", "channel": "MI_APP_STORE"}
        r = self._s.post(url, headers=headers, cookies=cookies, params=params, timeout=20)
        if r.status_code != 200:
            return None
        return json.loads(_rc4_drop1024(key, base64.b64decode(r.text)))

    def thermometers(self, on_server=None) -> list:
        """All LYWSD03MMC devices of the account (own + shared homes), every server."""
        found = {}
        for srv in SERVERS:
            homes, n = [], 0
            try:
                h = self._call(srv, "/v2/homeroom/gethome",
                               '{"fg": true, "fetch_share": true, "fetch_share_dev": true, "limit": 300, "app_ver": 7}')
                for x in ((h or {}).get("result") or {}).get("homelist") or []:
                    homes.append((x["id"], self.user_id))
                c = self._call(srv, "/v2/user/get_device_cnt", '{ "fetch_own": true, "fetch_share": true}')
                for x in ((((c or {}).get("result") or {}).get("share") or {}).get("share_family") or []):
                    homes.append((x["home_id"], x["home_owner"]))
                for home_id, owner in homes:
                    d = self._call(srv, "/v2/home/home_device_list",
                                   '{"home_owner": %s,"home_id": %s,  "limit": 200,  "get_split_device": true, '
                                   '"support_smart_home": true}' % (owner, home_id))
                    for dev in ((d or {}).get("result") or {}).get("device_info") or []:
                        if dev.get("model") in THERMO_MODELS and dev.get("mac") and dev.get("token"):
                            mac = dev["mac"].upper()
                            if mac not in found:
                                n += 1
                                found[mac] = {"name": dev.get("name") or mac, "mac": mac,
                                              "token": dev["token"], "server": srv}
            except requests.RequestException:
                n = -1
            if on_server:
                on_server(srv, n)
        return list(found.values())
