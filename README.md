# LYWSD03MMC → BTHome flasher

**[Magyar](#magyar) · [English](#english)**

> 🤖 **Vibe-coded with [Claude](https://claude.ai) (Claude Code).** / **Claude-dal „vibe code”-olva készült.**

One-click tool that converts a Xiaomi **LYWSD03MMC** thermometer with the new stock firmware
**2.1.1_0159** to [pvvx's ATC firmware](https://github.com/pvvx/ATC_MiThermometer), advertising in
**BTHome** format (Home Assistant discovers it automatically). No browser, no copy-pasting keys.

---

## Magyar

### Mire jó?
Az újabb gyári Xiaomi LYWSD03MMC hőmérőkre (firmware **2.1.1_0159**) a pvvx ATC firmware közvetlenül
nem írható fel: „kész”-t mond, de a kijelző sötét marad (ld.
[pvvx/ATC_MiThermometer#602](https://github.com/pvvx/ATC_MiThermometer/issues/602)). A bevált
megoldás: előbb egy köztes gyári fájl, aztán az ATC. Ez a program ezt csinálja végig magától:

1. letölti a firmware-t pvvx GitHubjáról (rögzített, ellenőrzött változat),
2. belép a Xiaomi-fiókodba **QR-kóddal** (jelszót nem kér), és kilistázza a hőmérőidet,
3. megkeresi Bluetooth-on, melyik van a közelben,
4. a kiválasztottat átírja (2 lépés, állapotjelzővel, kb. 3–4 perc),
5. a végén megmutatja az első BTHome-mérést (hőmérséklet, pára, elem).

### Letöltés
A **[Releases](../../releases/latest)** oldalról:
- Windows: `lywsd03mmc-flasher-windows.zip`
- Mac (M1/M2/M3/M4): `lywsd03mmc-flasher-macos-apple-silicon.zip`
- Mac (Intel): `lywsd03mmc-flasher-macos-intel.zip`
- Linux (PC): `lywsd03mmc-flasher-linux-x64.zip` · Linux (ARM, pl. Raspberry Pi 64 bit): `lywsd03mmc-flasher-linux-arm64.zip`

Csomagold ki, és indítsd el dupla kattintással.

> Kipróbálva valódi hőmérőkön: macOS (Apple Silicon). A Windows és Linux változat elkészül és
> átmegy az önteszten, de valódi hőmérővel még nem próbáltuk – ha működik nálad, jelezd egy Issue-ban.

- **Windows:** ha a „Windows védelem” ablak jön fel → *További információ* → *Futtatás mindenképp*.
- **Mac:** a program nincs Apple-aláírással, ezért az első dupla kattintásra a Mac letiltja.
  Ilyenkor: *Rendszerbeállítások → Adatvédelem és biztonság* → lent *„Megnyitás mindenképp”* → újra
  dupla kattintás. Ha a Terminál Bluetooth-hozzáférést kér, engedélyezd.
- **Linux:** terminálból: `unzip lywsd03mmc-flasher-linux-*.zip && ./lywsd03mmc-flasher`.
  Kell hozzá a BlueZ (a legtöbb asztali Linuxon alapból fut), és legyen bekapcsolva a Bluetooth
  (`bluetoothctl power on`).

### Előtte
- A hőmérő legyen **hozzáadva a Mi Home appban** (ehhez a fiókhoz lépsz be).
- Átírás előtt **zárd be teljesen a Mi Home appot** a telefonon, és tedd a hőmérőt a gép mellé.
- A gépen legyen bekapcsolva a Bluetooth.

### Biztonság
- Csak a te fiókodban lévő, és a kiválasztott hőmérőt írja – a közelben lévő többi eszközhöz nem nyúl.
- Nem állít át semmilyen más beállítást, Zigbee-t nem használ.
- A kulcsok csak a memóriában vannak, sehova nem menti és nem küldi el őket.
- Ha az átírás megszakad, a hőmérő a gyári firmware-rel indul újra – próbáld újra.
- Más gyári firmware-rel (nem 2.1.1_0159) nem próbálkozik; ilyenkor a pvvx böngészős
  [flasherét](https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html) használd.

### Hiba esetén
A program a végén kiírja a részletes napló helyét (`lywsd03mmc-flasher.log` a saját mappádban).
Hibabejelentéshez ezt csatold egy [Issue](../../issues)-hoz.

---

## English

### What it does
Newer stock Xiaomi LYWSD03MMC thermometers (firmware **2.1.1_0159**) cannot take the pvvx ATC
firmware directly: the flasher reports success, but the display stays dark (see
[pvvx/ATC_MiThermometer#602](https://github.com/pvvx/ATC_MiThermometer/issues/602)). The working
method is an intermediate stock image first, then ATC. This tool does all of it:

1. downloads the firmware from pvvx's GitHub (pinned, checksum-verified version),
2. logs in to your Xiaomi account with a **QR code** (no password) and lists your thermometers,
3. finds which ones are in Bluetooth range,
4. flashes the one you pick (2 steps, progress bar, about 3–4 minutes),
5. shows the first BTHome reading (temperature, humidity, battery).

### Download
From **[Releases](../../releases/latest)**: Windows, macOS Apple Silicon, macOS Intel,
Linux x64 or Linux arm64 (e.g. 64-bit Raspberry Pi) zip. Unzip and double-click.

> Tested on real thermometers: macOS (Apple Silicon). Windows and Linux builds pass the self-test
> but have not yet been tried with a real thermometer – please report in an Issue.

- **Windows:** if SmartScreen appears → *More info* → *Run anyway*.
- **Mac:** the program is not Apple-signed, so the first double-click is blocked. Then open
  *System Settings → Privacy & Security* → *"Open Anyway"* at the bottom → double-click again.
  Allow Bluetooth access for Terminal when asked.
- **Linux:** from a terminal: `unzip lywsd03mmc-flasher-linux-*.zip && ./lywsd03mmc-flasher`.
  Needs BlueZ (running by default on most desktop distros) and Bluetooth powered on
  (`bluetoothctl power on`).

### Before you start
- The thermometer must be **added in the Mi Home app** (that's the account you log in with).
- Before flashing, **fully close the Mi Home app** on the phone and put the thermometer next to the computer.
- Bluetooth must be on.

### Safety
- Only the selected thermometer of your own account is written; other nearby devices are never touched.
- No other settings are changed, no Zigbee.
- Keys stay in memory only; they are never saved or sent anywhere.
- If flashing is interrupted, the thermometer restarts with its stock firmware – just try again.
- Other stock firmware versions (not 2.1.1_0159) are refused; use pvvx's browser
  [flasher](https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html) for those.

### Run from source
```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip ...
.venv/bin/python run.py                         # --lang hu|en, --selftest
```

---

## Credits
- Written with [Claude](https://claude.ai) (Claude Code) – vibe coded, tested on real devices.
- [pvvx/ATC_MiThermometer](https://github.com/pvvx/ATC_MiThermometer) – the ATC firmware, the
  intermediate stock image, the sign file and the TelinkMiFlasher logic this tool is ported from.
- [PiotrMachowski/Xiaomi-cloud-tokens-extractor](https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor)
  (MIT) – the Xiaomi cloud QR login.

Not affiliated with Xiaomi. Use at your own risk.

## License
MIT
