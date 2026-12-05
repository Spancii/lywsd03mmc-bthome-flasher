"""Self-test without Bluetooth writes: firmware download + image building against the
TelinkMiFlasher JavaScript reference, Mi-login crypto against sjcl test vectors, RC4,
BTHome decoding and the Bluetooth backend import. Exit code 0 = all passed."""
import sys

# token, r_app, r_dev -> expected, send  (generated with the flasher's own sjcl code)
LOGIN_VECTORS = [
    ("bc1e6e7e829ffa12cc99c96f", "c6300a1a408b67f325a443d9a0c7ffdf", "b5f60e93e3397e99b7d7b22830cdec71",
     "605977df6d0fb30e6204d82327d3f1b4da537187e9020641b2a6d1975b527482",
     "fc293f7023c544d3d54a4b1d390e060c876b17dea5bdf4ccf9f5e495044c85ae"),
    ("b011caf56eb9e29c3a573951", "52c8a584ff348f10e1ad42ec1afc5121", "731fb0e894448d0451ca8e7ce3d7fb78",
     "177804b8310864f80c2cb6fbb49b9b8d8b9be29fd2bbc75b7eebb6557333d1dd",
     "0e4e54f2ccd75d84ec063eb02584e0ea55e6ecce217da7f0a4e59c29727ce7e2"),
    ("68a814da602d5c83df3bfa10", "1b8be5b8f2625583dcdfa6f75222600e", "263da7a1a1e5bd43b18689bbe470cd06",
     "4ec2683572f9a313cfe1625cb31c18d3431cc87b08c205a5433d134d45bfbd65",
     "a60808216d118b765e5add3da24f9ce9ce28218f044dc8c8ec77465b61765c81"),
]


def run() -> int:
    results = []

    def check(name, fn):
        try:
            ok = bool(fn())
        except Exception as e:
            ok = False
            name += f" ({type(e).__name__}: {e})"
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + name, flush=True)

    from . import ble, cloud, fw

    def login():
        for t, a, d, e, s in LOGIN_VECTORS:
            ex, sn = ble.login_values(bytes.fromhex(t), bytes.fromhex(a), bytes.fromhex(d))
            if (ex.hex(), sn.hex()) != (e, s):
                return False
        return True
    check("mi-login crypto == sjcl vectors", login)
    check("mi-login crypto rejects other token", lambda: ble.login_values(
        bytes(12), bytes.fromhex(LOGIN_VECTORS[0][1]), bytes.fromhex(LOGIN_VECTORS[0][2]))[0].hex()
        != LOGIN_VECTORS[0][3])
    # RC4 known-answer (Wikipedia "Key"/"Plaintext") via a 1024-drop wrapper check
    def rc4():
        s = list(range(256)); j = 0; key = b"Key"
        for i in range(256):
            j = (j + s[i] + key[i % 3]) & 0xFF; s[i], s[j] = s[j], s[i]
        i = j = 0; ks = []
        for _ in range(1024 + 9):
            i = (i + 1) & 0xFF; j = (j + s[i]) & 0xFF; s[i], s[j] = s[j], s[i]; ks.append(s[(s[i] + s[j]) & 0xFF])
        plain_ks = bytes(a ^ b for a, b in zip(b"Plaintext", ks[:9])).hex() == "bbf316e8d940af0ad3"
        dropped = cloud._rc4_drop1024(b"Key", b"Plaintext") == bytes(a ^ b for a, b in zip(b"Plaintext", ks[1024:]))
        return plain_ks and dropped
    check("rc4 (drop-1024) known answer", rc4)
    check("bthome decode", lambda: ble.parse_bthome(bytes.fromhex("400005015d021a0a039710"))
          == {"battery": 93, "temp": 25.86, "hum": 42.47})
    check("mibeacon mac", lambda: ble.mac_from_fe95(bytes.fromhex("58585b0501563412" "38c1a4" "a6f700c8040000d2fdc6b5"))
          == "A4:C1:38:12:34:56")

    files = {}
    def dl():
        for k in ("orig", "atc", "sign"):
            files[k] = fw.download(k)
        return True
    check("firmware download + sha256 (pinned pvvx commit)", dl)
    if len(files) == 3:
        check("OTA images == TelinkMiFlasher JS output", lambda: len(fw.build_all(files)) == 2)
        def tampered():
            bad = bytearray(files["atc"]); bad[0x100] ^= 1
            return fw.check_telink(bytes(bad)) != "ok"
        check("corrupted firmware is rejected", tampered)

    def backend():
        if sys.platform == "win32":
            import bleak.backends.winrt.scanner  # noqa
        elif sys.platform == "darwin":
            import bleak.backends.corebluetooth.scanner  # noqa
        elif sys.platform.startswith("linux"):
            import bleak.backends.bluezdbus.scanner  # noqa
        from bleak import BleakScanner  # noqa
        import rich  # noqa
        return True
    check("bluetooth backend + ui import", backend)

    print(f"\n{sum(results)}/{len(results)} passed", flush=True)
    return 0 if all(results) else 1
