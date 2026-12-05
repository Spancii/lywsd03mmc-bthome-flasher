"""Interactive flasher: Xiaomi QR login → pick a nearby thermometer → 2-step OTA → BTHome check."""
import argparse
import asyncio
import logging
import os
import subprocess
import sys
import tempfile
import time

import requests
from rich.console import Console
from rich.panel import Panel
from rich.progress import (BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn,
                           TimeRemainingColumn)
from rich.prompt import Prompt
from rich.table import Table

from . import __version__, ble, cloud, fw, i18n

LOG_PATH = os.path.join(os.path.expanduser("~"), "lywsd03mmc-flasher.log")
log = logging.getLogger("lywflash")
con = Console(highlight=False)
T = i18n.EN


def step(n: int, key: str):
    con.print()
    con.rule(f"[b cyan]{T['step']} {n}/5 · {T[key]}", align="left")


def ask(text: str) -> str:
    return Prompt.ask(text, console=con, default="", show_default=False).strip().lower()


def open_file(path: str):
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            subprocess.run(["open", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        log.debug("open failed: %s", e)


def fail(key: str, **kw):
    con.print(Panel(T[key].format(**kw), border_style="red"))


def bt_error(e: Exception) -> bool:
    s = repr(e).lower()
    return any(w in s for w in ("bluetooth", "powered", "unauthorized", "not available", "adapter"))


# --------------------------------------------------------------- the steps --
def get_firmware() -> dict:
    step(1, "s_fw")
    files = {}
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn(),
                  TaskProgressColumn(), console=con, transient=True) as p:
        for k in ("orig", "atc", "sign"):
            name = fw.FILES[k][0].rsplit("/", 1)[-1]
            t = p.add_task(name, total=None)
            files[k] = fw.download(k, lambda d, tot, t=t: p.update(t, completed=d, total=tot or None))
            p.update(t, completed=1, total=1)
    imgs = fw.build_all(files)
    con.print(f"[green]✓[/green] {T['fw_ok'].format(ver=fw.ATC_VERSION)}")
    return imgs


def cloud_login() -> list:
    step(2, "s_login")
    xc = cloud.XiaomiCloud()
    qr = xc.get_qr()
    path = os.path.join(tempfile.gettempdir(), "xiaomi-login-qr.png")
    with open(path, "wb") as f:
        f.write(qr)
    open_file(path)
    con.print(T["qr_open"])
    con.print(f"[dim]{T['qr_file'].format(path=path)}[/dim]")
    con.print(Panel(T["qr_how"], border_style="cyan"))
    with con.status(T["qr_wait"]):
        xc.wait_for_scan()
    con.print(f"[green]✓[/green] {T['login_ok']}")

    step(3, "s_list")
    with con.status(T["srv"].format(srv="…")) as st:
        def on_server(srv, n):
            if n < 0:
                con.print(f"  [dim]{T['srv_err'].format(srv=srv)}[/dim]")
            elif n:
                con.print(f"  [green]✓[/green] {T['srv_done'].format(srv=srv, n=n)}")
            st.update(T["srv"].format(srv=srv))
        devs = xc.thermometers(on_server)
    log.info("account thermometers: %s", [d["mac"] for d in devs])
    return devs


def ble_scan(devs: list, secs: float = 20) -> dict:
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn(), console=con,
                  transient=True) as p:
        t = p.add_task(T["scanning"].format(n=0), total=secs)

        def tick(el, tot, n):
            p.update(t, completed=el, description=T["scanning"].format(n=n))
        hits = asyncio.run(ble.scan([d["mac"] for d in devs], secs, tick))
    log.info("scan: %s", {m: (h["state"], h["rssi"]) for m, h in hits.items()})
    return hits


def choose(devs: list):
    """Returns the chosen device dict, or None to quit."""
    step(4, "s_scan")
    con.print(Panel(T["close_app"], border_style="yellow"))
    ask(T["press_enter"])
    while True:
        hits = ble_scan(devs)
        tab = Table(show_lines=False, header_style="b")
        for c in ("col_no", "col_name", "col_mac", "col_state", "col_signal"):
            tab.add_column(T[c])
        selectable = {}
        order = sorted(devs, key=lambda d: (d["mac"] not in hits, -(hits.get(d["mac"], {}).get("rssi") or -999)))
        for i, d in enumerate(order, 1):
            h = hits.get(d["mac"])
            if not h:
                state, sig = f"[dim]{T['st_far']}[/dim]", ""
            elif h["state"] == "stock":
                state, sig = f"[yellow]{T['st_stock']}[/yellow]", f"{h['rssi']} dBm"
                selectable[str(i)] = d
            else:
                state, sig = f"[green]{T['st_atc']}[/green]", f"{h['rssi']} dBm"
            tab.add_row(str(i) if str(i) in selectable else "", d["name"], d["mac"], state, sig)
        con.print(tab)
        if not selectable:
            con.print(f"[yellow]{T['nothing_stock']}[/yellow]")
            a = ask(T["rescan_or_quit"])
        else:
            a = ask(T["choose"])
        if a in T["quit_keys"]:
            return None
        if a in selectable:
            return selectable[a]


def flash(dev: dict, imgs: dict) -> bool:
    step(5, "s_flash")
    con.print(Panel(T["confirm"].format(name=dev["name"], mac=dev["mac"]), border_style="cyan"))
    ask(T["press_enter"])
    token = bytes.fromhex(dev["token"])
    log.info("flash start %s", dev["mac"])
    for key, label in (("orig", "part1"), ("atc", "part2")):
        img = imgs[key]
        with Progress(SpinnerColumn(), TextColumn("[b]{task.description}"), BarColumn(bar_width=None),
                      TaskProgressColumn(), TimeRemainingColumn(), TextColumn("{task.fields[st]}"),
                      console=con) as p:
            t = p.add_task(T[label], total=len(img) // 16, st=T["st_searching"])
            prog = lambda n, tot: p.update(t, completed=n, st=T["st_sending"] if n < tot else T["st_reboot"])
            stat = lambda s: p.update(t, st=T["st_" + s])
            try:
                asyncio.run(ble.flash_one(dev["mac"], token, img, prog, stat))
            except ble.FlashError as e:
                if key == "atc" and e.code == "not_stock":  # already switched (e.g. retry after success)
                    p.update(t, completed=len(img) // 16, st="✓")
                    break
                p.stop()
                log.error("flash %s failed: %s", key, e)
                fail("e_" + e.code, detail=e.detail)
                return False
            p.update(t, st="✓")
        time.sleep(15 if key == "orig" else 5)
    return verify(dev)


def verify(dev: dict) -> bool:
    con.print()
    con.rule(f"[b cyan]{T['s_check']}", align="left")
    with con.status(T["verify"]):
        hits = asyncio.run(ble.scan([dev["mac"]], 60, stop_when_all=True))
    h = hits.get(dev["mac"])
    log.info("verify %s: %s", dev["mac"], h and (h["state"], h["bthome"]))
    if not h or h["state"] != "atc":
        fail("verify_fail")
        return False
    b, name = h["bthome"], ble.atc_name(dev["mac"])
    if "temp" in b:
        con.print(Panel(T["done"].format(
            name=name, temp=f"{b['temp']:.1f} °C", hum=f"{b.get('hum', 0):.0f} %",
            bat=f"{b.get('battery', '?')} %"), border_style="green"))
    else:
        con.print(Panel(T["done_noval"].format(name=name), border_style="green"))
    return True


# --------------------------------------------------------------------- main --
def run():
    con.print(Panel(T["intro"], title=f"[b]{T['title']}[/b]", subtitle=f"v{__version__}",
                    border_style="cyan"))
    try:
        imgs = get_firmware()
    except requests.RequestException as e:
        fail("net_err", e=e)
        return
    except fw.FirmwareError as e:
        fail("fw_err", e=e)
        return
    try:
        devs = cloud_login()
    except (cloud.CloudError, requests.RequestException) as e:
        log.exception("cloud")
        fail("cloud_err", e=e)
        return
    if not devs:
        fail("none_in_account")
        return
    while True:
        dev = choose(devs)
        if dev is None:
            return
        ok = flash(dev, imgs)
        if not ok and ask(T["retry"]) in T["yes"]:
            continue
        if ask(T["another"]) not in T["yes"]:
            return


def main():
    global T
    ap = argparse.ArgumentParser(prog="lywsd03mmc-flasher")
    ap.add_argument("--lang", choices=["hu", "en"])
    ap.add_argument("--selftest", action="store_true", help="offline/online checks, no Bluetooth writes")
    ap.add_argument("--no-pause", action="store_true", help="do not wait for Enter at the end")
    a = ap.parse_args()
    if a.selftest:
        from . import selftest
        sys.exit(selftest.run())
    T = i18n.texts(a.lang)
    logging.basicConfig(filename=LOG_PATH, level=logging.DEBUG,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for noisy in ("bleak", "urllib3", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.INFO)
    log.info("start v%s %s %s", __version__, sys.platform, sys.version.split()[0])
    try:
        run()
    except KeyboardInterrupt:
        con.print(f"\n{T['interrupted']}")
    except Exception as e:
        log.exception("fatal")
        if bt_error(e):
            fail("bt_off")
        else:
            con.print(Panel(f"{type(e).__name__}: {e}", border_style="red"))
    con.print(f"[dim]{T['log_at'].format(path=LOG_PATH)}[/dim]")
    if not a.no_pause:
        try:
            input(T["bye"])
        except (EOFError, KeyboardInterrupt):
            pass
