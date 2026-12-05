"""Hungarian / English texts. The language follows the system, override with --lang hu|en."""
import locale
import os
import sys

HU = {
    "title": "Xiaomi LYWSD03MMC → BTHome (pvvx ATC) átíró",
    "intro": ("Ez a program a [b]gyári, 2.1.1_0159-es firmware-ű[/b] Xiaomi LYWSD03MMC hőmérőt\n"
              "átírja pvvx ATC firmware-re, ami [b]BTHome[/b] formátumban sugároz – a Home Assistant\n"
              "magától felismeri.\n\n"
              "Kell hozzá: a hőmérő legyen hozzáadva a Mi Home appban, és legyen a gép mellett."),
    "step": "Lépés",
    "s_fw": "Firmware letöltése (pvvx GitHub)",
    "s_login": "Belépés a Xiaomi-fiókba (QR-kód)",
    "s_list": "Hőmérők a fiókban",
    "s_scan": "Hőmérők keresése Bluetooth-on",
    "s_flash": "Átírás",
    "s_check": "Ellenőrzés",
    "fw_ok": "Firmware rendben: ATC v{ver} + köztes gyári fájl, ellenőrizve",
    "qr_open": "Megnyitottam a QR-kódot egy képnézőben.",
    "qr_file": "Ha nem nyílt meg: {path}",
    "qr_how": ("Telefonon: [b]Mi Home app → Profil → bal felső sarokban a szkenner ikon[/b],\n"
               "és olvasd be a QR-kódot. Utána fogadd el a belépést a telefonon."),
    "qr_wait": "Várom, hogy beolvasd a QR-kódot…",
    "login_ok": "Belépve.",
    "srv": "Szerverek átnézése: {srv}",
    "srv_done": "{srv}: {n} hőmérő",
    "srv_err": "{srv}: nem elérhető",
    "none_in_account": ("Ebben a fiókban nincs LYWSD03MMC hőmérő. Add hozzá a Mi Home appban,\n"
                        "aztán indítsd újra a programot."),
    "close_app": ("[b]Most zárd be teljesen a Mi Home appot a telefonon[/b] (különben az lefoglalja\n"
                  "a hőmérőt), és tedd a hőmérőt a gép mellé."),
    "press_enter": "Nyomj Entert, ha mehet…",
    "scanning": "Keresés… ({n} megtalálva)",
    "col_no": "#", "col_name": "Név", "col_mac": "MAC", "col_state": "Állapot", "col_signal": "Jel",
    "st_stock": "gyári – átírható", "st_atc": "már ATC/BTHome ✓", "st_far": "nem látszik",
    "choose": "Melyiket írjam át? (szám, [b]u[/b] = újrakeresés, [b]k[/b] = kilépés)",
    "nothing_stock": "Nincs a közelben átírható (gyári) hőmérő. Tedd közelebb, vagy vedd ki-be az elemét.",
    "rescan_or_quit": "[b]u[/b] = újrakeresés, [b]k[/b] = kilépés",
    "confirm": ("Átírom: [b]{name}[/b] ({mac}).\n"
                "Kb. 3–4 perc. [b]Közben ne vedd ki az elemet, és ne vidd messzebb a hőmérőt.[/b]\n"
                "Ha mégis megszakad, nincs baj: a hőmérő a gyári firmware-rel indul újra."),
    "part1": "1/2 köztes gyári firmware",
    "part2": "2/2 ATC / BTHome firmware",
    "st_searching": "keresem…", "st_connecting": "kapcsolódás…", "st_login": "belépés a hőmérőbe…",
    "st_sending": "küldés", "st_reboot": "újraindul…",
    "verify": "Várom, hogy a hőmérő BTHome-mal jelentkezzen…",
    "done": ("[b green]KÉSZ![/b green] A hőmérő új neve: [b]{name}[/b]\n"
             "Most mér: [b]{temp}[/b] · páratartalom [b]{hum}[/b] · elem [b]{bat}[/b]\n\n"
             "Home Assistant: a [b]BTHome[/b] integráció magától felajánlja\n"
             "(Beállítások → Eszközök és szolgáltatások → Felfedezett)."),
    "done_noval": "[b green]KÉSZ![/b green] A hőmérő új neve: [b]{name}[/b] (mérést még nem kaptam, de sugároz)",
    "verify_fail": ("A 2. fájl felment, de a hőmérő 60 másodperc alatt nem jelentkezett ATC-ként.\n"
                    "Vedd ki és tedd vissza az elemét, aztán futtasd újra a programot."),
    "another": "Írjak át még egyet? (i/n)",
    "yes": ("i", "igen", "y", "yes"),
    "quit_keys": ("k", "q"),
    "rescan_keys": ("u", "r"),
    "e_not_found": "Nem találom a hőmérőt Bluetooth-on. Tedd közelebb, és zárd be a Mi Home appot.",
    "e_not_stock": "Ezen a hőmérőn már nem gyári firmware fut.",
    "e_unsupported_fw": ("Ezen a hőmérőn más gyári firmware van ({detail}), nem 2.1.1_0159.\n"
                         "Ezt a program nem kezeli – a pvvx böngészős flasherét használd:\n"
                         "https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html"),
    "e_login_failed": ("A hőmérő nem fogadta el a kulcsot. Töröld a Mi Home appból, add hozzá újra,\n"
                       "és indítsd újra a programot."),
    "e_ota_error": "Átviteli hiba ({detail}). A hőmérő a gyári firmware-rel marad – próbáld újra.",
    "e_no_reboot": "A hőmérő az átvitel után nem indult újra. Vedd ki-be az elemét, és próbáld újra.",
    "e_ble": "Bluetooth-hiba ({detail}).",
    "e_no_ota": "A hőmérőnek nincs frissítő szolgáltatása – nem LYWSD03MMC?",
    "retry": "Újrapróbáljam? (i/n)",
    "bt_off": ("Nem érem el a Bluetooth-t. Kapcsold be.\n"
               "Macen: Rendszerbeállítások → Adatvédelem és biztonság → Bluetooth → engedélyezd\n"
               "a Terminált (vagy azt az appot, amiből indítottad)."),
    "net_err": "Hálózati hiba: {e}",
    "cloud_err": "Xiaomi-belépési hiba: {e}",
    "fw_err": "Firmware-hiba: {e}",
    "log_at": "Részletes napló: {path}",
    "bye": "Nyomj Entert a kilépéshez…",
    "interrupted": "Megszakítva.",
}

EN = {
    "title": "Xiaomi LYWSD03MMC → BTHome (pvvx ATC) flasher",
    "intro": ("This tool converts a Xiaomi LYWSD03MMC thermometer with [b]stock firmware 2.1.1_0159[/b]\n"
              "to the pvvx ATC firmware, advertising in [b]BTHome[/b] format – Home Assistant\n"
              "discovers it automatically.\n\n"
              "Requirements: the thermometer is added in the Mi Home app and is next to this computer."),
    "step": "Step",
    "s_fw": "Downloading firmware (pvvx GitHub)",
    "s_login": "Logging in to your Xiaomi account (QR code)",
    "s_list": "Thermometers in the account",
    "s_scan": "Searching for thermometers over Bluetooth",
    "s_flash": "Flashing",
    "s_check": "Verifying",
    "fw_ok": "Firmware OK: ATC v{ver} + intermediate stock file, verified",
    "qr_open": "The QR code was opened in an image viewer.",
    "qr_file": "If it did not open: {path}",
    "qr_how": ("On the phone: [b]Mi Home app → Profile → scanner icon (top left)[/b],\n"
               "scan the QR code, then confirm the login on the phone."),
    "qr_wait": "Waiting for the QR code to be scanned…",
    "login_ok": "Logged in.",
    "srv": "Checking servers: {srv}",
    "srv_done": "{srv}: {n} thermometer(s)",
    "srv_err": "{srv}: not reachable",
    "none_in_account": ("No LYWSD03MMC thermometer in this account. Add it in the Mi Home app,\n"
                        "then start this program again."),
    "close_app": ("[b]Now fully close the Mi Home app on your phone[/b] (otherwise it keeps the\n"
                  "thermometer busy), and put the thermometer next to this computer."),
    "press_enter": "Press Enter when ready…",
    "scanning": "Searching… ({n} found)",
    "col_no": "#", "col_name": "Name", "col_mac": "MAC", "col_state": "State", "col_signal": "Signal",
    "st_stock": "stock – can be flashed", "st_atc": "already ATC/BTHome ✓", "st_far": "not in range",
    "choose": "Which one should I flash? (number, [b]r[/b] = rescan, [b]q[/b] = quit)",
    "nothing_stock": "No flashable (stock) thermometer nearby. Move it closer or re-insert its battery.",
    "rescan_or_quit": "[b]r[/b] = rescan, [b]q[/b] = quit",
    "confirm": ("Flashing: [b]{name}[/b] ({mac}).\n"
                "About 3–4 minutes. [b]Do not remove the battery or move the thermometer away.[/b]\n"
                "If it gets interrupted anyway, no harm: it restarts with the stock firmware."),
    "part1": "1/2 intermediate stock firmware",
    "part2": "2/2 ATC / BTHome firmware",
    "st_searching": "searching…", "st_connecting": "connecting…", "st_login": "logging in…",
    "st_sending": "sending", "st_reboot": "rebooting…",
    "verify": "Waiting for the thermometer to show up with BTHome…",
    "done": ("[b green]DONE![/b green] New name of the thermometer: [b]{name}[/b]\n"
             "Now reading: [b]{temp}[/b] · humidity [b]{hum}[/b] · battery [b]{bat}[/b]\n\n"
             "Home Assistant: the [b]BTHome[/b] integration offers it automatically\n"
             "(Settings → Devices & services → Discovered)."),
    "done_noval": "[b green]DONE![/b green] New name: [b]{name}[/b] (no reading yet, but it is advertising)",
    "verify_fail": ("The 2nd file was sent, but the thermometer did not show up as ATC within 60 s.\n"
                    "Remove and re-insert its battery, then run the program again."),
    "another": "Flash another one? (y/n)",
    "yes": ("y", "yes", "i", "igen"),
    "quit_keys": ("q", "k"),
    "rescan_keys": ("r", "u"),
    "e_not_found": "Thermometer not found over Bluetooth. Move it closer and close the Mi Home app.",
    "e_not_stock": "This thermometer no longer runs the stock firmware.",
    "e_unsupported_fw": ("This thermometer has a different stock firmware ({detail}), not 2.1.1_0159.\n"
                         "This tool does not handle it – use pvvx's browser flasher:\n"
                         "https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html"),
    "e_login_failed": ("The thermometer rejected the key. Remove it from Mi Home, add it again,\n"
                       "then start this program again."),
    "e_ota_error": "Transfer error ({detail}). The thermometer keeps its stock firmware – try again.",
    "e_no_reboot": "The thermometer did not restart after the transfer. Re-insert its battery and try again.",
    "e_ble": "Bluetooth error ({detail}).",
    "e_no_ota": "The device has no update service – not a LYWSD03MMC?",
    "retry": "Try again? (y/n)",
    "bt_off": ("Bluetooth is not available. Turn it on.\n"
               "On a Mac: System Settings → Privacy & Security → Bluetooth → allow Terminal\n"
               "(or the app you started this from)."),
    "net_err": "Network error: {e}",
    "cloud_err": "Xiaomi login error: {e}",
    "fw_err": "Firmware error: {e}",
    "log_at": "Detailed log: {path}",
    "bye": "Press Enter to exit…",
    "interrupted": "Interrupted.",
}


def detect() -> str:
    cands = [os.environ.get(k, "") for k in ("LC_ALL", "LC_MESSAGES", "LANG")]
    try:
        cands.append(locale.getlocale()[0] or "")
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            cands.append("hu" if (lid & 0x3FF) == 0x0E else "")
        except Exception:
            pass
    if sys.platform == "darwin":
        try:
            import subprocess
            cands.append(subprocess.run(["defaults", "read", "-g", "AppleLanguages"],
                                        capture_output=True, text=True, timeout=3).stdout)
        except Exception:
            pass
    return "hu" if any("hu" in c.lower()[:12] or "hungarian" in c.lower() for c in cands) else "en"


def texts(lang: str = None) -> dict:
    return HU if (lang or detect()) == "hu" else EN
