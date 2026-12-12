#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GuyBastien
"""helper : yon zouti pou fè travay chak jou fasil sou Debian.
Kreyòl / Français / English."""

import glob
import getpass
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata
import urllib.request

import gettext

VERSION = "0.2.0"
LANGS = ("ht", "fr", "en")
LANG = "ht"
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "helper", "config.json")


# ======================================================================
# Lang
# ======================================================================

_ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
# Nan depo devlopman an (gen po/), itilize locale/ ki build.sh fè ; sinon /usr/share/locale
LOCALEDIR = os.path.join(_ROOT, "locale") if os.path.isdir(os.path.join(_ROOT, "po")) else None
_TR = {}


def T(msgid, **kw):
    """Tradui yon tèks ak gettext (domèn « helper »). Tèks sous yo an anglè."""
    tr = _TR.get(LANG)
    if tr is None:
        tr = _TR[LANG] = gettext.translation("helper", LOCALEDIR, languages=[LANG], fallback=True)
    s = tr.gettext(msgid)
    return s.format(**kw) if kw else s


def N_(msgid):
    """Make tèks pou xgettext san tradui l touswit."""
    return msgid


def load_conf():
    try:
        with open(CONF) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_conf(c):
    try:
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        with open(CONF, "w") as f:
            json.dump(c, f)
    except OSError:
        pass


def lang_from_env():
    l = (os.environ.get("LANGUAGE") or os.environ.get("LANG") or "").lower()
    if l.startswith("fr"):
        return "fr"
    if l.startswith("en"):
        return "en"
    return "ht"


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


# ======================================================================
# Zouti
# ======================================================================

def has(cmd):
    return shutil.which(cmd) is not None


def run(cmd, root=False, capture=True, inp=None):
    if root and os.geteuid() != 0:
        cmd = (["sudo"] if sys.stdin.isatty() or not has("pkexec") else ["pkexec"]) + cmd
    try:
        return subprocess.run(cmd, text=True, input=inp,
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.PIPE if capture else None)
    except FileNotFoundError:
        return subprocess.CompletedProcess(cmd, 127, "", "not found")


def out(cmd, root=False):
    return run(cmd, root).stdout or ""


def ok(cmd, root=False, capture=True):
    return run(cmd, root, capture).returncode == 0


def launch(cmd):
    subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def need(cmd, pkg):
    if has(cmd):
        return True
    if ui.yesno(T('Command "{cmd}" is not installed (package: {pkg}). Install it?', cmd=cmd, pkg=pkg)):
        ok(["apt", "install", "-y", pkg], root=True, capture=False)
    return has(cmd)


def desktop():
    return (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()


def is_de(*names):
    d = desktop()
    return any(n in d for n in names)


def not_root():
    if os.geteuid() == 0:
        ui.msg(T("Don't run this command with sudo. Just type: helper ..."))
        return False
    return True


def nm_split(line):
    """nmcli -t separe ak ':' epi li chape '\\:'."""
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def kwrite():
    return shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5")


def local_ips():
    ips = []
    for l in out(["ip", "-4", "-br", "addr"]).splitlines():
        p = l.split()
        if p and p[0] != "lo" and len(p) > 2:
            ips.append(p[2].split("/")[0])
    return ips


def gateway():
    m = re.search(r"default via (\S+)", out(["ip", "route"]))
    return m.group(1) if m else ""


def fetch(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "helper"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ======================================================================
# Koze ak moun nan (whiptail oswa tèks)
# ======================================================================

class UI:
    def __init__(self):
        self.tui = has("whiptail") and sys.stdin.isatty() and sys.stdout.isatty()

    def _size(self):
        s = shutil.get_terminal_size((80, 24))
        return s.columns, s.lines

    def _wt(self, *args):
        r = subprocess.run(["whiptail", "--title", "Helper",
                            "--ok-button", T('OK'), "--cancel-button", T('Back'),
                            "--yes-button", T('Yes'), "--no-button", T('No'), *args],
                           stderr=subprocess.PIPE, text=True)
        return r.returncode, r.stderr

    def msg(self, text):
        if not self.tui:
            print(text)
            return
        cols, rows = self._size()
        lines = text.split("\n")
        w = min(max(max(len(l) for l in lines) + 6, 40), cols - 2)
        h = min(len(lines) + 7, rows - 1)
        self._wt("--scrolltext", "--msgbox", text, str(h), str(w))

    def ask(self, q, default=""):
        if self.tui:
            code, r = self._wt("--inputbox", q, "10", "76", default)
            return r.strip() if code == 0 else None
        try:
            r = input(q + (f" [{default}]" if default else "") + " ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        return r or default

    def password(self, q):
        if self.tui:
            code, r = self._wt("--passwordbox", q, "10", "76")
            return r if code == 0 else None
        try:
            return getpass.getpass(q + " ")
        except (EOFError, KeyboardInterrupt):
            print()
            return None

    def yesno(self, q):
        if self.tui:
            return self._wt("--yesno", q, "10", "76")[0] == 0
        try:
            r = input(f"{q} [{T('Yes')[0].lower()}/{T('No')[0].lower()}] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        return r[:1] in ("w", "o", "y")

    def menu(self, q, items):
        """items : lis (tag, etikèt). Retounen tag la oswa None."""
        if not items:
            return None
        if self.tui:
            cols, rows = self._size()
            n = min(len(items), rows - 8)
            w = min(max(max(len(str(t)) + len(l) for t, l in items) + 12, 50), cols - 2)
            flat = [x for t, l in items for x in (str(t), l)]
            code, r = self._wt("--notags", "--menu", q, str(n + 8), str(w), str(n), *flat)
            return r.strip() if code == 0 else None
        print(q)
        for i, (_, l) in enumerate(items, 1):
            print(f"  {i:2d}) {l}")
        try:
            r = input(T('Choice:') + " ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if r.isdigit() and 1 <= int(r) <= len(items):
            return str(items[int(r) - 1][0])
        return None

    def status(self, text):
        print(text)

    def number(self, q, default, lo, hi):
        return self.ask(q, str(default))

    def pause(self):
        if sys.stdin.isatty():
            try:
                input(T('Press Enter to continue...'))
            except (EOFError, KeyboardInterrupt):
                print()


ui = None

# ======================================================================
# Lis aksyon yo
# ======================================================================

ACTIONS = {}   # id -> dict(fn, group, names, kw, term)
GROUPS = ["net", "screen", "apps", "files", "system"]
GROUP_LABELS = {
    "net": N_('Network and Internet'),
    "screen": N_('Screen, sound and keyboard'),
    "apps": N_('Programs'),
    "files": N_('Files and disks'),
    "system": N_('System'),
}
LABELS = {
    "wifi": N_('Connect to a wifi'),
    "network": N_('Configure the network (IP, DNS...)'),
    "bluetooth": N_('Bluetooth'),
    "hotspot": N_('Share the connection (hotspot)'),
    "wifipass": N_('Show saved wifi passwords'),
    "vpn": N_('VPN'),
    "publicip": N_('Show my IP address'),
    "speed": N_('Internet speed test'),
    "netcheck": N_('Find an Internet problem'),
    "wallpaper": N_('Change the wallpaper'),
    "volume": N_('Sound volume'),
    "fixsound": N_('Repair the sound'),
    "brightness": N_('Screen brightness'),
    "screenshot": N_('Take a screenshot'),
    "sleep": N_('Sleep mode'),
    "theme": N_('Dark / light mode'),
    "keyboard": N_('Keyboard layout'),
    "lock": N_('Lock the screen'),
    "update": N_('Update the system'),
    "snapshot": N_('System snapshots (go back in time)'),
    "autoupdate": N_('Automatic updates'),
    "fixapt": N_('Repair apt (installs that are stuck)'),
    "install": N_('Install a program'),
    "remove": N_('Remove a program'),
    "search": N_('Search for a program'),
    "flathub": N_('Flatpak and Flathub'),
    "open": N_('Open an app, a file or a website'),
    "kill": N_('Close a frozen program'),
    "startup": N_('Startup applications'),
    "usb": N_('USB drives (view / eject)'),
    "bigfiles": N_('Biggest files'),
    "diskhealth": N_('Disk health'),
    "backup": N_('Make a backup'),
    "share": N_('Share a folder on the network'),
    "clean": N_('Free disk space'),
    "system": N_('Computer information'),
    "battery": N_('Battery'),
    "temp": N_('Temperature'),
    "memory": N_('Memory and processor'),
    "swap": N_('Swap and zram (more memory)'),
    "services": N_('Services'),
    "printer": N_('Printers'),
    "firmware": N_('Missing drivers and firmware'),
    "time": N_('Time and date'),
    "users": N_('Users and passwords'),
    "firewall": N_('Firewall'),
    "ssh": N_('SSH (remote access)'),
    "errors": N_('Show system errors'),
    "report": N_('Report for a technician'),
    "poweroff": N_('Shut down'),
    "reboot": N_('Restart'),
    "language": N_('Lang / Langue / Language'),
}


def action(aid, group, names, kw, term=False):
    def deco(fn):
        ACTIONS[aid] = dict(fn=fn, group=group, names=names, kw=kw, term=term)
        return fn
    return deco


# ---------------------------------------------------------------- Rezo

@action("wifi", "net", ["wifi", "wi-fi"],
        ["wifi", "wi-fi", "sans fil", "wireless", "konekte", "connecter", "connect"])
def a_wifi(args):
    if not need("nmcli", "network-manager"):
        return
    run(["nmcli", "radio", "wifi", "on"])
    ui.status(T('Scanning for wifi networks...'))
    nets = {}
    for line in out(["nmcli", "-t", "-f", "SSID,SECURITY,SIGNAL", "dev", "wifi",
                     "list", "--rescan", "yes"]).splitlines():
        p = nm_split(line)
        if len(p) < 3 or not p[0]:
            continue
        sig = int(p[2]) if p[2].isdigit() else 0
        if p[0] not in nets or nets[p[0]][1] < sig:
            nets[p[0]] = (p[1], sig)
    ssid = " ".join(args)
    if not ssid:
        if not nets:
            ui.msg(T('No wifi found. Check that wifi is turned on.'))
            return
        items = [(s, f"{v[1]:3d}%  {s}  [{v[0] or T('open')}]")
                 for s, v in sorted(nets.items(), key=lambda x: -x[1][1])]
        items.append(("__hidden__", T('Hidden network (type the name)')))
        ssid = ui.menu(T('Choose the wifi:'), items)
        if not ssid:
            return
        if ssid == "__hidden__":
            ssid = ui.ask(T('Wifi network name:'))
            if not ssid:
                return
    sec = nets.get(ssid, ("WPA2", 0))[0]

    if "802.1X" in sec:
        user = ui.ask(T('Username for {ssid}:', ssid=ssid))
        if not user:
            return
        pw = ui.password(T('Password for {user}:', user=user))
        if pw is None:
            return
        ifname = next((nm_split(l)[0] for l in out(["nmcli", "-t", "-f", "DEVICE,TYPE", "dev"]).splitlines()
                       if l.endswith(":wifi")), "")
        run(["nmcli", "con", "delete", ssid])
        r = run(["nmcli", "con", "add", "type", "wifi", "ifname", ifname, "con-name", ssid, "ssid", ssid,
                 "wifi-sec.key-mgmt", "wpa-eap", "802-1x.eap", "peap", "802-1x.phase2-auth", "mschapv2",
                 "802-1x.identity", user, "802-1x.password", pw])
        if r.returncode == 0:
            r = run(["nmcli", "con", "up", ssid])
    elif sec in ("", "--"):
        r = run(["nmcli", "dev", "wifi", "connect", ssid])
    else:
        pw = ui.password(T('Password for wifi {ssid}:', ssid=ssid))
        if pw is None:
            return
        r = run(["nmcli", "dev", "wifi", "connect", ssid, "password", pw])
    if r.returncode == 0:
        ui.msg(T('Connected to {ssid}.', ssid=ssid))
    else:
        ui.msg(T('Connection failed:') + "\n" + (r.stderr or r.stdout).strip())


def active_con():
    for l in out(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show", "--active"]).splitlines():
        p = nm_split(l)
        if len(p) >= 2 and not re.search("loopback|bridge|tun|wireguard|vpn", p[1]):
            return p[0]
    return None


def net_status():
    lines = [T('Devices:')]
    for l in out(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev"]).splitlines():
        p = nm_split(l)
        if p[0] != "lo" and p[1] in ("wifi", "ethernet", "gsm", "bt"):
            lines.append(f"  {p[0]:<12} {p[1]:<9} {p[2]:<14} {p[3]}")
    dns = sorted(set(re.findall(r"IP4\.DNS\[\d+\]:\s+(\S+)", out(["nmcli", "dev", "show"]))))
    lines += ["", T('Local IP: {ip}', ip=" ".join(local_ips()) or "-"),
              T('Gateway: {gw}', gw=gateway() or "-"),
              T('DNS: {dns}', dns=" ".join(dns) or "-"), ""]
    lines.append(T('Internet: yes, it works.') if ok(["ping", "-c1", "-W2", "1.1.1.1"]) else T('Internet: no connection.'))
    ui.msg("\n".join(lines))


@action("network", "net", ["rezo", "reseau", "network", "net"],
        ["rezo", "reseau", "network", "ip", "dns", "dhcp", "ip fixe", "static"])
def a_network(args):
    if not need("nmcli", "network-manager"):
        return
    a = args[0] if args else ui.menu(T('What do you want to do with the network?'), [
        ("status", T('Show network status')), ("static", T('Set a static IP')), ("dhcp", T('Back to automatic IP (DHCP)')),
        ("dns", T('Change DNS')), ("restart", T('Restart the network'))])
    if not a:
        return
    if a in ("status", "eta", "etat"):
        return net_status()
    if a in ("restart", "rekomanse", "redemarrer"):
        run(["nmcli", "networking", "off"])
        time.sleep(2)
        run(["nmcli", "networking", "on"])
        return ui.msg(T('Network restarted.'))
    con = active_con()
    if not con:
        return ui.msg(T('No active connection.'))
    if a in ("static", "ipfiks", "fixe"):
        ip = ui.ask(T('New IP address (e.g. 192.168.1.50/24):'))
        if not ip:
            return
        if "/" not in ip:
            ip += "/24"
        gw = ui.ask(T('Gateway:'), gateway())
        dns = ui.ask(T('DNS (separated by spaces):'), "1.1.1.1 8.8.8.8")
        if gw is None or dns is None:
            return
        if ok(["nmcli", "con", "mod", con, "ipv4.method", "manual", "ipv4.addresses", ip,
               "ipv4.gateway", gw, "ipv4.dns", dns], root=True) and ok(["nmcli", "con", "up", con], root=True):
            ui.msg(T('Static IP {ip} set on "{con}".', ip=ip, con=con))
    elif a == "dhcp":
        if ok(["nmcli", "con", "mod", con, "ipv4.method", "auto", "ipv4.addresses", "",
               "ipv4.gateway", "", "ipv4.dns", ""], root=True) and ok(["nmcli", "con", "up", con], root=True):
            ui.msg(T('"{con}" is back to automatic IP.', con=con))
    elif a == "dns":
        dns = ui.ask(T('DNS (separated by spaces):'), "1.1.1.1 8.8.8.8")
        if dns and ok(["nmcli", "con", "mod", con, "ipv4.dns", dns, "ipv4.ignore-auto-dns", "yes"], root=True) \
                and ok(["nmcli", "con", "up", con], root=True):
            ui.msg(T('DNS changed: {dns}', dns=dns))


@action("bluetooth", "net", ["bluetooth", "bt"], ["bluetooth", "ecouteur", "headphone", "kask", "speaker", "enceinte"])
def a_bluetooth(args):
    if not need("bluetoothctl", "bluez"):
        return
    a = args[0] if args else ui.menu(T('Bluetooth:'), [
        ("on", T('Turn bluetooth on')), ("off", T('Turn bluetooth off')), ("connect", T('Find and connect a device')), ("disconnect", T('Disconnect devices'))])
    if a in ("on", "limen", "allumer"):
        run(["rfkill", "unblock", "bluetooth"])
        ok(["bluetoothctl", "power", "on"]) and ui.msg(T('Bluetooth is on.'))
    elif a in ("off", "etenn", "eteindre"):
        ok(["bluetoothctl", "power", "off"]) and ui.msg(T('Bluetooth is off.'))
    elif a in ("connect", "konekte", "connecter"):
        run(["rfkill", "unblock", "bluetooth"])
        run(["bluetoothctl", "power", "on"])
        ui.status(T('Scanning for devices for 10 seconds...'))
        run(["bluetoothctl", "--timeout", "10", "scan", "on"])
        items = []
        for l in out(["bluetoothctl", "devices"]).splitlines():
            p = l.split(" ", 2)
            if len(p) >= 2:
                items.append((p[1], p[2] if len(p) > 2 else p[1]))
        if not items:
            return ui.msg(T('No device found.'))
        mac = ui.menu(T('Choose the device:'), items)
        if not mac:
            return
        run(["bluetoothctl", "pair", mac])
        run(["bluetoothctl", "trust", mac])
        ui.msg(T('Device connected.') if ok(["bluetoothctl", "connect", mac]) else T('Failed. Put the device in pairing mode.'))
    elif a in ("disconnect", "dekonekte", "deconnecter"):
        run(["bluetoothctl", "disconnect"])
        ui.msg(T('Devices disconnected.'))


@action("hotspot", "net", ["pataje", "partage", "hotspot"],
        ["pataje", "partage", "partager", "hotspot", "point d'acces", "share"])
def a_hotspot(args):
    if not need("nmcli", "network-manager"):
        return
    if args and args[0] in ("off", "etenn", "arreter", "stop"):
        run(["nmcli", "con", "down", "Hotspot"])
        return ui.msg(T('Hotspot stopped.'))
    name = ui.ask(T('Name of the wifi to create:'), os.uname().nodename + "-wifi")
    if not name:
        return
    pw = ui.password(T('Password (at least 8 characters):'))
    if pw is None:
        return
    if len(pw) < 8:
        return ui.msg(T('Password too short.'))
    if ok(["nmcli", "dev", "wifi", "hotspot", "ssid", name, "password", pw]):
        ui.msg(T('Hotspot is on. Wifi: {name}\nTo stop it: helper hotspot off', name=name))
    else:
        ui.msg(T("Could not start the hotspot. Some wifi cards can't do it."))


@action("wifipass", "net", ["modpaswifi", "mdpwifi", "wifipass"],
        ["modpas wifi", "mot de passe wifi", "wifi password", "cle wifi", "kod wifi"])
def a_wifipass(args):
    if not need("nmcli", "network-manager"):
        return
    items = [(p[0], p[0]) for p in (nm_split(l) for l in out(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"]).splitlines())
             if len(p) > 1 and p[1] == "802-11-wireless"]
    if not items:
        return ui.msg(T('No saved wifi.'))
    k = " ".join(args) or ui.menu(T('Which wifi?'), items)
    if not k:
        return
    pw = out(["nmcli", "-s", "-g", "802-11-wireless-security.psk", "con", "show", k], root=True).strip()
    ui.msg(T('Wifi: {ssid}\nPassword: {pw}', ssid=k, pw=pw or T('not found')))


def vpn_list():
    res = []
    for l in out(["nmcli", "-t", "-f", "NAME,TYPE,DEVICE", "connection", "show"]).splitlines():
        p = nm_split(l)
        if len(p) >= 3 and p[1] in ("vpn", "wireguard"):
            res.append((p[0], bool(p[2])))
    return res


@action("vpn", "net", ["vpn", "wireguard", "openvpn"], ["vpn", "wireguard", "openvpn", "ovpn", "tunel", "tunnel"])
def a_vpn(args):
    a = ui.menu(T('VPN:'), [("import", T('Add a VPN from a file (.conf / .ovpn)')), ("up", T('Connect a VPN')),
                            ("down", T('Disconnect a VPN')), ("delete", T('Delete a VPN'))])
    if a == "import":
        f = ui.ask(T('Path of the VPN file (.conf for WireGuard, .ovpn for OpenVPN):'),
           out(["xdg-user-dir", "DOWNLOAD"]).strip() or os.path.expanduser("~"))
        if not f:
            return
        f = os.path.abspath(os.path.expanduser(f))
        if not os.path.isfile(f):
            return ui.msg(T('This file or folder does not exist: {f}', f=f))
        kind = "openvpn" if f.lower().endswith(".ovpn") else "wireguard"
        if kind == "openvpn" and not os.path.exists("/usr/lib/NetworkManager/VPN/nm-openvpn-service.name"):
            if not ui.yesno(T('The OpenVPN plugin is missing (network-manager-openvpn). Install it?')):
                return
            ok(["apt", "install", "-y", "network-manager-openvpn"], root=True, capture=False)
        r = run(["nmcli", "connection", "import", "type", kind, "file", f])
        ui.msg(T('VPN added. Choose "Connect a VPN" to use it.') if r.returncode == 0 else (r.stderr or T("That didn't work.")))
        return
    vpns = vpn_list()
    if a in ("up", "down", "delete"):
        pool = [v for v in vpns if (a != "up" or not v[1]) and (a != "down" or v[1])]
        if not pool:
            return ui.msg(T('No VPN here.'))
        n = ui.menu(T('Which VPN?'), [(v[0], v[0] + ("  ✔" if v[1] else "")) for v in pool])
        if not n:
            return
        cmd = {"up": "up", "down": "down", "delete": "delete"}[a]
        r = run(["nmcli", "connection", cmd, n])
        if r.returncode == 0:
            ui.msg({"up": T('VPN {name} is connected.'), "down": T('VPN {name} is disconnected.'),
                    "delete": T('VPN {name} is deleted.')}[a].format(name=n))
        else:
            ui.msg(r.stderr or T("That didn't work."))


@action("publicip", "net", ["ippiblik", "ippublique", "publicip", "ip"],
        ["ip piblik", "ip publique", "public ip", "adres ip", "adresse ip", "my ip", "ip mwen"])
def a_publicip(args):
    try:
        pub = fetch("https://ifconfig.me/ip").decode().strip()
    except Exception:
        pub = T('not found')
    ui.msg(T('Local IP: {ip}', ip=" ".join(local_ips()) or "-") + "\n" + T('Public IP: {ip}', ip=pub))


@action("netcheck", "net", ["dyagnostik", "diagnostic", "netcheck"],
        ["dyagnostik", "diagnostic", "pa gen entenet", "pas internet", "no internet", "entenet pa mache",
         "internet ne marche pas", "internet not working", "pwoblem entenet", "probleme internet"])
def a_netcheck(args):
    ui.status(T('Checking the connection...'))
    lines, cause, soft = [], "", ""

    def step(good, text):
        lines.append(("✔ " if good else "✘ ") + text)
        return good

    def ping(host):
        r = run(["ping", "-c", "4", "-W", "2", "-q", host])
        loss = re.search(r"(\d+(?:\.\d+)?)% packet loss", r.stdout or "")
        avg = re.search(r"= [\d.]+/([\d.]+)/", r.stdout or "")
        return r.returncode == 0, float(loss.group(1)) if loss else 100.0, float(avg.group(1)) if avg else 0.0

    con = out(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active"]).splitlines()
    con = [nm_split(l)[0] for l in con if nm_split(l)[-1] not in ("loopback", "bridge", "tun")]
    if not step(bool(con), T('Connected to a network: {name}', name=", ".join(con)) if con else T('Not connected to any network')):
        cause = T('The computer is not connected to any wifi or cable. Connect to a network first.')
    gw = gateway()
    if not cause and not step(bool(gw), T('Router address: {ip}', ip=gw) if gw else T('No router found')):
        cause = T('The network gives no router address (DHCP). Disconnect and reconnect, or restart the router.')
    if not cause:
        good, loss, avg = ping(gw)
        # xgettext: no-python-format
        if not step(good, T('Router answers ({loss}% lost, {ms} ms)', loss=int(loss), ms=int(avg)) if good else T('Router does not answer')):
            cause = T('The router does not answer. Move closer to it, or restart it.')
    if not cause:
        good, loss, avg = ping("1.1.1.1")
        # xgettext: no-python-format
        if not step(good, T('Internet answers ({loss}% lost, {ms} ms)', loss=int(loss), ms=int(avg)) if good else T('Internet does not answer')):
            cause = T('The router works but has no Internet. The problem is with the router or the provider (check credit / subscription).')
        elif loss >= 25:
            soft = T('Internet works but loses many packets: the connection is unstable.')
        elif avg >= 400:
            soft = T('Internet works but is very slow to answer.')
    if not cause:
        try:
            socket.setdefaulttimeout(5)
            socket.getaddrinfo("deb.debian.org", 443)
            dns = True
        except OSError:
            dns = False
        if not step(dns, T('Names resolve (DNS)') if dns else T('Names do not resolve (DNS)')):
            cause = T('Internet works but DNS does not. Choose "Configure the network" and put DNS 1.1.1.1 8.8.8.8.')
        else:
            try:
                fetch("https://deb.debian.org/", timeout=10)
                web = True
            except Exception:
                web = False
            if not step(web, T('Websites open') if web else T('Websites do not open')):
                cause = T('Websites do not open. There may be a proxy, a captive portal (login page), or a wrong date and time.')
    ui.msg("\n".join(lines) + "\n\n" + (cause or soft or T('Everything works. Internet is OK.')))


@action("speed", "net", ["vites", "vitesse", "speed", "speedtest"],
        ["vites", "vitesse", "speed", "speedtest", "debit", "rapid", "lent", "slow", "internet lent", "slow internet"])
def a_speed(args):
    ui.status(T('Testing speed (25 MB)...'))
    size = 25_000_000
    try:
        t0 = time.time()
        n = len(fetch(f"https://speed.cloudflare.com/__down?bytes={size}", timeout=90))
        dt = time.time() - t0
    except Exception:
        return ui.msg(T('The test failed. Check your Internet.'))
    m = re.search(r"= [\d.]+/([\d.]+)/", out(["ping", "-c3", "-q", "1.1.1.1"]))
    ui.msg(T('Download speed: {mbps} Mbit/s\nPing: {ping} ms', mbps=f"{n * 8 / dt / 1e6:.1f}", ping=f"{float(m.group(1)):.0f}" if m else "?"))


# ---------------------------------------------------------------- Ekran ak son

def pick_image():
    gui = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    if gui and has("kdialog"):
        return out(["kdialog", "--getopenfilename", os.path.expanduser("~"),
                    "image/png image/jpeg image/webp image/bmp"]).strip()
    if gui and has("zenity"):
        return out(["zenity", "--file-selection", "--file-filter=*.png *.jpg *.jpeg *.webp *.bmp"]).strip()
    return ui.ask(T('Image path (e.g. ~/Pictures/bg.jpg):')) or ""


@action("wallpaper", "screen", ["fon", "fond", "wallpaper"],
        ["fon ekran", "fond d'ecran", "fond ecran", "wallpaper", "background", "imaj fon"])
def a_wallpaper(args):
    if not not_root():
        return
    img = " ".join(args) or pick_image()
    if not img:
        return
    img = os.path.realpath(os.path.expanduser(img))
    if not os.path.isfile(img):
        return ui.msg(T('This file or folder does not exist: {f}', f=img))
    uri = "file://" + img
    if is_de("kde", "plasma"):
        r = ok(["plasma-apply-wallpaperimage", img])
    elif is_de("gnome", "ubuntu", "unity", "budgie"):
        r = ok(["gsettings", "set", "org.gnome.desktop.background", "picture-uri", uri])
        run(["gsettings", "set", "org.gnome.desktop.background", "picture-uri-dark", uri])
    elif is_de("cinnamon"):
        r = ok(["gsettings", "set", "org.cinnamon.desktop.background", "picture-uri", uri])
    elif is_de("mate"):
        r = ok(["gsettings", "set", "org.mate.background", "picture-filename", img])
    elif is_de("xfce"):
        props = [p for p in out(["xfconf-query", "-c", "xfce4-desktop", "-l"]).split() if p.endswith("last-image")]
        r = any([ok(["xfconf-query", "-c", "xfce4-desktop", "-p", p, "-s", img]) for p in props])
    elif is_de("lxqt"):
        r = ok(["pcmanfm-qt", "--set-wallpaper", img])
    else:
        r = need("feh", "feh") and ok(["feh", "--bg-scale", img])
    ui.msg(T('Wallpaper changed.') if r else T("That didn't work."))


def ask_number(q, default, lo, hi, args):
    v = args[0] if args else ui.number(q, default, lo, hi)
    if v is None:
        return None
    v = str(v).rstrip("%")
    if not v.isdigit() or not lo <= int(v) <= hi:
        ui.msg(T('Enter a number between {lo} and {hi}.', lo=lo, hi=hi))
        return None
    return int(v)


@action("volume", "screen", ["son", "volume", "volim", "sound"],
        ["son", "volume", "volim", "sound", "odyo", "audio", "hauts-parleurs"])
def a_volume(args):
    if args and args[0] in ("mute", "koupe", "muet"):
        if has("wpctl"):
            run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        else:
            run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
        return
    v = ask_number(T('Volume (0 to 100):'), 50, 0, 150, args)
    if v is None:
        return
    if has("wpctl"):
        ok(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%"])
    elif has("pactl"):
        ok(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{v}%"])
    else:
        ok(["amixer", "-q", "set", "Master", f"{v}%"])
    ui.status(T('Volume: {v}%', v=v))


def pa_list(kind):
    """Opalè (sinks) oswa mikwo (sources): [(non, deskripsyon)]."""
    try:
        items = json.loads(out(["pactl", "-f", "json", "list", kind]) or "[]")
    except ValueError:
        return []
    res = []
    for it in items:
        name = it.get("name", "")
        if kind == "sources" and name.endswith(".monitor"):
            continue
        d = it.get("description") or ""
        if not d or d == "(null)":
            pr = it.get("properties", {})
            d = pr.get("device.description") or pr.get("node.nick") or name
        res.append((name, d))
    return res


@action("fixsound", "screen", ["reparesoun", "repareson", "fixsound"],
        ["repare son", "reparer le son", "fix sound", "pa gen son", "son an pa mache", "son pa soti", "sound not working", "pas de son", "no sound", "son pa mache",
         "le son ne marche pas", "mikwo", "micro", "microphone", "kas", "ecouteur", "headphones", "opale", "haut-parleur"])
def a_fixsound(args):
    if not has("pactl"):
        if ui.yesno(T('Command "{cmd}" is not installed (package: {pkg}). Install it?', cmd="pactl", pkg="pulseaudio-utils")):
            ok(["apt", "install", "-y", "pulseaudio-utils"], root=True, capture=False)
        if not has("pactl"):
            return
    a = ui.menu(T('Sound:'), [("auto", T('Repair automatically')), ("out", T('Choose the speaker / headphones')),
                              ("in", T('Choose the microphone')), ("test", T('Play a test sound'))])
    if a == "auto":
        ui.status(T('Restarting the sound system...'))
        units = [u for u in ("pipewire", "pipewire-pulse", "wireplumber")
                 if out(["systemctl", "--user", "is-enabled", u + ".service"]).strip() in ("enabled", "static", "alias")]
        if units:
            ok(["systemctl", "--user", "restart", *[u + ".service" for u in units]])
        elif has("pulseaudio"):
            ok(["pulseaudio", "-k"])
        time.sleep(2)
        sinks = pa_list("sinks")
        real = [x for x in sinks if x[0] != "auto_null"]
        if not real:
            msg = T('No sound card found.')
            if "sof" in out(["journalctl", "-k", "-b", "--no-pager", "-q", "-g", "sof|firmware"]).lower():
                msg += "\n" + T('The sound card needs firmware: choose "Missing drivers and firmware" (package firmware-sof-signed).')
            return ui.msg(msg)
        ok(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"])
        ok(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "0"])
        vol = re.search(r"(\d+)%", out(["pactl", "get-sink-volume", "@DEFAULT_SINK@"]))
        if vol and int(vol.group(1)) < 20:
            ok(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "60%"])
        cur = out(["pactl", "get-default-sink"]).strip()
        name = next((d for n, d in sinks if n == cur), cur)
        ui.msg(T('Sound restarted and unmuted.\nSound goes to: {d}\nIf you still hear nothing, choose "Choose the speaker / headphones".', d=name))
    elif a in ("out", "in"):
        kind = "sinks" if a == "out" else "sources"
        items = [x for x in pa_list(kind) if x[0] != "auto_null"]
        if not items:
            return ui.msg(T('No sound card found.'))
        cur = out(["pactl", "get-default-sink" if a == "out" else "get-default-source"]).strip()
        n = ui.menu(T('Where should the sound go?') if a == "out" else T('Which microphone?'),
                    [(nm, d + ("  ✔" if nm == cur else "")) for nm, d in items])
        if n:
            ok(["pactl", "set-default-sink" if a == "out" else "set-default-source", n])
            ok(["pactl", "set-sink-mute" if a == "out" else "set-source-mute", n, "0"])
            ui.msg(T('Done.'))
    elif a == "test":
        snd = next((f for f in ("/usr/share/sounds/freedesktop/stereo/complete.oga",
                                "/usr/share/sounds/freedesktop/stereo/bell.oga",
                                "/usr/share/sounds/alsa/Front_Center.wav") if os.path.exists(f)), "")
        if snd and has("pw-play"):
            run(["pw-play", snd])
        elif snd and has("paplay"):
            run(["paplay", snd])
        elif has("speaker-test"):
            run(["speaker-test", "-t", "wav", "-c", "2", "-l", "1"])
        else:
            return ui.msg(T('No test sound found.'))
        ui.msg(T('Did you hear a sound? If not, choose "Choose the speaker / headphones".'))


@action("brightness", "screen", ["limye", "luminosite", "brightness"],
        ["limye", "luminosite", "brightness", "klere", "eclairage"])
def a_brightness(args):
    v = ask_number(T('Brightness (5 to 100):'), 70, 5, 100, args)
    if v is None:
        return
    if has("brightnessctl"):
        ok(["brightnessctl", "-q", "set", f"{v}%"])
    else:
        d = sorted(glob.glob("/sys/class/backlight/*"))
        if not d:
            return ui.msg(T('No brightness control found.'))
        mx = int(open(d[0] + "/max_brightness").read())
        run(["tee", d[0] + "/brightness"], root=True, inp=str(mx * v // 100))
    ui.status(T('Brightness: {v}%', v=v))


@action("screenshot", "screen", ["foto", "capture", "screenshot"],
        ["foto ekran", "capture", "screenshot", "kapti", "photo ecran"])
def a_screenshot(args):
    if not not_root():
        return
    d = out(["xdg-user-dir", "PICTURES"]).strip() or os.path.expanduser("~")
    f = os.path.join(d, time.strftime("ekran-%Y%m%d-%H%M%S.png"))
    for cmd in (["spectacle", "-b", "-n", "-f", "-o", f], ["gnome-screenshot", "-f", f],
                ["xfce4-screenshooter", "-f", "-s", f], ["grim", f], ["scrot", f]):
        if has(cmd[0]):
            run(cmd)
            break
    else:
        return ui.msg(T('Command "{cmd}" is not installed (package: {pkg}). Install it?', cmd="scrot", pkg="scrot"))
    time.sleep(1)
    ui.msg(T('Screenshot saved:\n{f}', f=f) if os.path.exists(f) else T("That didn't work."))


@action("sleep", "screen", ["veye", "veille", "sleep"],
        ["veye", "veille", "sleep", "suspend", "mise en veille", "dodo", "dormi"])
def a_sleep(args):
    if not not_root():
        return
    m = ask_number(T('Sleep after how many idle minutes? (0 = never)'), 10, 0, 600, args)
    if m is None:
        return
    s = m * 60
    if is_de("kde", "plasma"):
        kw = kwrite()
        for p in ("AC", "Battery", "LowBattery"):
            g = ["--file", "powerdevilrc", "--group", p, "--group", "SuspendAndShutdown"]
            run([kw, *g, "--key", "AutoSuspendAction", "0" if m == 0 else "1"])
            if m:
                run([kw, *g, "--key", "AutoSuspendIdleTimeoutSec", str(s)])
        run(["qdbus6", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
             "org.kde.Solid.PowerManagement.refreshStatus"])
    elif is_de("gnome", "ubuntu", "unity", "budgie", "cinnamon"):
        sch = "org.cinnamon.settings-daemon.plugins.power" if is_de("cinnamon") \
            else "org.gnome.settings-daemon.plugins.power"
        t = "nothing" if m == 0 else "suspend"
        for k, v in (("sleep-inactive-ac-type", t), ("sleep-inactive-battery-type", t),
                     ("sleep-inactive-ac-timeout", str(s)), ("sleep-inactive-battery-timeout", str(s))):
            run(["gsettings", "set", sch, k, v])
    elif is_de("xfce"):
        for k in ("inactivity-on-ac", "inactivity-on-battery"):
            run(["xfconf-query", "-c", "xfce4-power-manager", "-p", "/xfce4-power-manager/" + k,
                 "-n", "-t", "int", "-s", str(m)])
    else:
        return ui.msg(T('This desktop ({de}) is not supported yet.', de=desktop() or "?"))
    ui.msg(T('Sleep disabled.') if m == 0 else T('The computer will sleep after {m} idle minutes.', m=m))


@action("theme", "screen", ["tem", "theme", "dark", "nwa"],
        ["mod nwa", "mode sombre", "dark mode", "theme", "tem", "nwa", "sombre", "klè", "clair", "light"])
def a_theme(args):
    if not not_root():
        return
    a = args[0] if args else ui.menu(T('Which mode?'), [("dark", T('Dark')), ("light", T('Light'))])
    if not a:
        return
    dark = a in ("dark", "nwa", "sombre")
    if is_de("kde", "plasma"):
        r = ok(["plasma-apply-lookandfeel", "-a",
                "org.kde.breezedark.desktop" if dark else "org.kde.breeze.desktop"])
    elif is_de("gnome", "ubuntu", "unity", "budgie"):
        r = ok(["gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
                "prefer-dark" if dark else "default"])
        run(["gsettings", "set", "org.gnome.desktop.interface", "gtk-theme", "Adwaita-dark" if dark else "Adwaita"])
    elif is_de("cinnamon"):
        r = ok(["gsettings", "set", "org.cinnamon.desktop.interface", "gtk-theme",
                "Mint-Y-Dark" if dark else "Mint-Y"])
    elif is_de("xfce"):
        r = ok(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName", "-s",
                "Adwaita-dark" if dark else "Adwaita"])
    else:
        return ui.msg(T('This desktop ({de}) is not supported yet.', de=desktop() or "?"))
    ui.msg(T('Theme changed.') if r else T("That didn't work."))


@action("keyboard", "screen", ["klavye", "clavier", "keyboard"],
        ["klavye", "clavier", "keyboard", "azerty", "qwerty"])
def a_keyboard(args):
    if not not_root():
        return
    lay = args[0] if args else ui.menu(T('Which keyboard?'), [
        ("fr", "Français AZERTY (fr)"), ("us", "English QWERTY (us)"),
        ("ca", "Français Canada (ca)"), ("be", "Belgique (be)"), ("ch", "Suisse (ch)"),
        ("es", "Español (es)"), ("other", T('Other (type the code)'))])
    if lay == "other":
        lay = ui.ask(T('Keyboard code (e.g. de, it, pt):'))
    if not lay:
        return
    if is_de("kde", "plasma"):
        run([kwrite(), "--file", "kxkbrc", "--group", "Layout", "--key", "LayoutList", lay])
        run([kwrite(), "--file", "kxkbrc", "--group", "Layout", "--key", "Use", "true"])
        run(["dbus-send", "--session", "--type=signal", "--reply-timeout=100", "--dest=org.kde.keyboard",
             "/Layouts", "org.kde.keyboard.reloadConfig"])
    elif is_de("gnome", "ubuntu", "unity", "budgie"):
        run(["gsettings", "set", "org.gnome.desktop.input-sources", "sources", f"[('xkb', '{lay}')]"])
    elif is_de("cinnamon"):
        run(["gsettings", "set", "org.gnome.libgnomekbd.keyboard", "layouts", f"['{lay}']"])
    if has("setxkbmap") and os.environ.get("DISPLAY"):
        run(["setxkbmap", lay])
    ui.msg(T('Keyboard: {lay}', lay=lay))


@action("lock", "screen", ["bloke", "verrouiller", "lock"],
        ["bloke ekran", "verrouiller", "lock", "fèmen ekran"])
def a_lock(args):
    if not (ok(["loginctl", "lock-session"]) or ok(["xdg-screensaver", "lock"])):
        ui.msg(T("That didn't work."))


# ---------------------------------------------------------------- Pwogram

@action("update", "apps", ["mizajou", "majour", "miseajour", "update", "upgrade"],
        ["mizajou", "mise a jour", "update", "upgrade", "ajou", "actualiser"], term=True)
def a_update(args):
    ui.status("== apt update ==")
    if not ok(["apt", "update"], root=True, capture=False):
        return ui.msg(T("That didn't work."))
    n = len([l for l in out(["apt", "list", "--upgradable"]).splitlines() if "/" in l])
    if n == 0:
        return ui.msg(T('Everything is already up to date.'))
    if ui.yesno(T('{n} packages can be upgraded. Do it now?', n=n)):
        snap_before_update()
        ok(["apt", "full-upgrade", "-y"], root=True, capture=False) and ui.msg(T('Upgrade finished.'))
    if has("flatpak") and out(["flatpak", "list", "--app"]).strip():
        ok(["flatpak", "update", "-y"], capture=False)


@action("fixapt", "apps", ["repareapt", "reparerapt", "fixapt"],
        ["repare apt", "reparer apt", "fix apt", "apt bloke", "apt bloque", "apt broken", "dpkg", "broken packages",
         "pake kase", "paquets casses", "lock"], term=True)
def a_fixapt(args):
    busy = out(["pgrep", "-a", "-x", "apt|apt-get|dpkg|aptitude|unattended-upgr|packagekitd|synaptic"]).strip()
    if busy:
        return ui.msg(T('Another program is installing right now. Wait for it to finish, then try again:') + "\n" + busy)
    bad = []
    for title, cmd in ((T('Finish interrupted installs'), ["dpkg", "--configure", "-a"]),
                       (T('Repair missing dependencies'), ["apt-get", "-f", "install", "-y"]),
                       (T('Reload the package lists'), ["apt-get", "update"]),
                       (T('Check everything'), ["apt-get", "check"])):
        ui.status("== " + title + " ==")
        if not ok(cmd, root=True, capture=False):
            bad.append(title)
    ui.msg(T('apt is repaired.') if not bad else T('These steps still have errors (read the messages above):') + "\n- " + "\n- ".join(bad))


AUTO_UPG = "/etc/apt/apt.conf.d/20auto-upgrades"


def ts_list():
    """Foto Timeshift yo: [(non, etikèt, kòmantè)], pi resan an dènye."""
    res = []
    for l in out(["timeshift", "--list", "--scripted"], root=True).splitlines():
        m = re.match(r"\s*\d+\s+>\s+(\S+)\s+(\S*)\s*(.*)$", l)
        if m:
            res.append((m.group(1), m.group(2), m.group(3).strip()))
    return res


def ts_ready():
    if not has("timeshift"):
        if not ui.yesno(T('System snapshots need Timeshift. Install it?')):
            return False
        ok(["apt", "install", "-y", "timeshift"], root=True, capture=False)
    return has("timeshift")


def ts_create(comment):
    btrfs = out(["findmnt", "-n", "-o", "FSTYPE", "/"]).strip() == "btrfs" and "subvol=/@" in out(["findmnt", "-n", "-o", "OPTIONS", "/"])
    ui.status(T('Taking a snapshot of the system...'))
    return ok(["timeshift", "--create", "--scripted", "--btrfs" if btrfs else "--rsync", "--comments", comment, "--tags", "O"],
              root=True, capture=False)


def snap_before_update():
    """Rele pa a_update : foto otomatik anvan mizajou, kenbe 5 dènye yo."""
    if not load_conf().get("snap_update") or not has("timeshift"):
        return
    ts_create("helper: " + T('before update'))
    auto = sorted(x for x in ts_list() if x[2].startswith("helper: "))
    for name, _, _ in auto[:-5]:
        ok(["timeshift", "--delete", "--snapshot", name, "--scripted"], root=True)


@action("snapshot", "apps", ["fotosistem", "snapshot", "instantane", "timeshift"],
        ["foto sistem", "snapshot", "instantane", "timeshift", "retounen", "revenir en arriere", "go back", "restaurer le systeme",
         "restore system", "mizajou kase", "mise a jour cassee"], term=True)
def a_snapshot(args):
    if not ts_ready():
        return
    c = load_conf()
    a = ui.menu(T('System snapshots:'), [
        ("new", T('Take a snapshot now')), ("list", T('Show snapshots')), ("restore", T('Go back to a snapshot')),
        ("delete", T('Delete a snapshot')),
        ("auto", T('Snapshot before each update: on') if c.get("snap_update") else T('Snapshot before each update: off'))])
    if a == "new":
        com = ui.ask(T('A short note for this snapshot:'), T('manual'))
        if com is not None:
            ui.msg(T('Snapshot taken.') if ts_create(com or "helper") else T("That didn't work."))
        return
    if a == "auto":
        c["snap_update"] = not c.get("snap_update")
        save_conf(c)
        return ui.msg(T('Snapshot before each update: on') if c["snap_update"] else T('Snapshot before each update: off'))
    snaps = ts_list()
    if not snaps:
        return ui.msg(T('No snapshot yet.'))
    if a == "list":
        return ui.msg("\n".join(f"{n}   {com}" for n, _, com in reversed(snaps)))
    n = ui.menu(T('Which snapshot?'), [(n, f"{n}   {com}") for n, _, com in reversed(snaps)])
    if not n:
        return
    if a == "delete":
        ok(["timeshift", "--delete", "--snapshot", n, "--scripted"], root=True) and ui.msg(T('Snapshot deleted.'))
    elif a == "restore":
        if not ui.yesno(T('The system will go back to {n}. Your personal files (/home) are not touched. '
                          'The computer must restart after. Continue?', n=n)):
            return
        if ok(["timeshift", "--restore", "--snapshot", n, "--scripted", "--yes", "--skip-grub"], root=True, capture=False):
            ui.yesno(T('Done. Restart now?')) and run(["systemctl", "reboot"])
        else:
            ui.msg(T("That didn't work."))


@action("autoupdate", "apps", ["mizajouotomatik", "majauto", "autoupdate"],
        ["mizajou otomatik", "mise a jour automatique", "automatic update", "auto update", "unattended"])
def a_autoupdate(args):
    on = 'Unattended-Upgrade "1"' in read(AUTO_UPG, "") and os.path.exists("/usr/bin/unattended-upgrade")
    a = ui.menu(T('Automatic updates are on.') if on else T('Automatic updates are off.'),
                [("on", T('Turn on (security updates every day)')), ("off", T('Turn off'))])
    if a == "on":
        if not os.path.exists("/usr/bin/unattended-upgrade"):
            ok(["apt", "install", "-y", "unattended-upgrades"], root=True, capture=False)
        run(["tee", AUTO_UPG], root=True, inp='APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n')
        ok(["systemctl", "enable", "--now", "unattended-upgrades"], root=True)
        ui.msg(T('Automatic updates are on.'))
    elif a == "off":
        run(["tee", AUTO_UPG], root=True, inp='APT::Periodic::Update-Package-Lists "0";\nAPT::Periodic::Unattended-Upgrade "0";\n')
        ui.msg(T('Automatic updates are off.'))


@action("install", "apps", ["enstale", "installer", "install"],
        ["enstale", "installer", "install", "telechaje", "telecharger", "download"], term=True)
def a_install(args):
    pkgs = args or (ui.ask(T('Which program do you want to install?')) or "").split()
    if not pkgs:
        return
    apt_ok = [p for p in pkgs if run(["apt-cache", "show", p]).returncode == 0 and out(["apt-cache", "show", p]).strip()]
    rest = [p for p in pkgs if p not in apt_ok]
    if apt_ok:
        ok(["apt", "install", "-y", *apt_ok], root=True, capture=False)
    for p in rest:
        if has("flatpak"):
            ui.status(T('"{p}" is not in apt, searching Flatpak...', p=p))
            res = out(["flatpak", "search", "--columns=application,name", p]).splitlines()
            items = [(l.split("\t")[0], " - ".join(reversed(l.split("\t")))) for l in res if "\t" in l][:15]
            if items:
                app = ui.menu(T('Flatpak results for "{p}":', p=p), items)
                if app:
                    ok(["flatpak", "install", "-y", "flathub", app], capture=False)
                continue
        found = out(["apt-cache", "search", "--names-only", p]).splitlines()[:15]
        if found:
            name = ui.menu(T('"{p}" doesn\'t exist as is. Maybe one of these:', p=p), [(l.split(" - ")[0], l[:70]) for l in found])
            if name:
                ok(["apt", "install", "-y", name], root=True, capture=False)
        else:
            ui.msg(T('Program "{p}" not found.', p=p))


@action("remove", "apps", ["retire", "supprimer", "desinstaller", "remove", "uninstall"],
        ["retire", "supprimer", "desinstaller", "remove", "uninstall", "efase"], term=True)
def a_remove(args):
    pkgs = args or (ui.ask(T('Which program do you want to remove?')) or "").split()
    if pkgs and ui.yesno(T('Really remove: {p}?', p=" ".join(pkgs))):
        ok(["apt", "remove", "-y", *pkgs], root=True, capture=False)


@action("search", "apps", ["chache", "chercher", "search"],
        ["chache", "chercher", "search", "trouver", "find"], term=True)
def a_search(args):
    q = " ".join(args) or ui.ask(T('What are you looking for?'))
    if q:
        res = out(["apt-cache", "search", q]).splitlines()[:40]
        ui.msg("\n".join(res) or T('Program "{p}" not found.', p=q))


def desktop_files():
    dirs = ["/usr/share/applications", "/usr/local/share/applications",
            os.path.expanduser("~/.local/share/applications"), "/var/lib/flatpak/exports/share/applications",
            os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
            "/var/lib/snapd/desktop/applications"]
    for d in dirs:
        for f in glob.glob(os.path.join(d, "*.desktop")):
            try:
                txt = open(f, errors="ignore").read()
            except OSError:
                continue
            main = txt.split("\n[", 1)[0]
            if re.search(r"^NoDisplay=true", main, re.M) or re.search(r"^Type=(?!Application)", main, re.M):
                continue
            names = re.findall(r"^(?:Name|GenericName|Keywords)(?:\[[^\]]*\])?=(.*)$", main, re.M)
            name = re.search(r"^Name=(.*)$", main, re.M)
            exe = re.search(r"^Exec=(.*)$", main, re.M)
            yield f, (name.group(1) if name else os.path.basename(f)), names, exe.group(1) if exe else ""


def find_apps(q):
    q = norm(q)
    exact, part = [], []
    for f, name, names, exe in desktop_files():
        n = [norm(x) for x in names] + [norm(os.path.basename(f)[:-8]), norm(exe.split(" ")[0])]
        if any(x == q for x in n) or norm(name) == q:
            exact.append((f, name))
        elif any(q in x for x in n):
            part.append((f, name))
    return exact or part


def open_desktop(f):
    base = os.path.basename(f)
    if has("gtk-launch"):
        launch(["gtk-launch", base])
    elif has("gio"):
        launch(["gio", "launch", f])
    else:
        exe = re.search(r"^Exec=(.*)$", open(f).read(), re.M).group(1)
        launch(["sh", "-c", re.sub(r" ?%[fFuUdDnNickvm]", "", exe)])


@action("flathub", "apps", ["flatpak", "flathub"], ["flatpak", "flathub", "plis pwogram", "plus de programmes", "more apps"], term=True)
def a_flathub(args):
    if not has("flatpak"):
        ok(["apt", "install", "-y", "flatpak"], root=True, capture=False)
        if not has("flatpak"):
            return ui.msg(T("That didn't work."))
        if is_de("kde", "plasma"):
            ok(["apt", "install", "-y", "plasma-discover-backend-flatpak"], root=True, capture=False)
        elif is_de("gnome"):
            ok(["apt", "install", "-y", "gnome-software-plugin-flatpak"], root=True, capture=False)
    if "flathub" not in out(["flatpak", "remotes"]):
        ok(["flatpak", "remote-add", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo"],
           root=True, capture=False)
    if "flathub" in out(["flatpak", "remotes"]):
        ui.msg(T('Flathub is ready. Use "Install a program" to find apps. Log out and back in to see them in the menu.'))
    else:
        ui.msg(T("That didn't work."))


@action("open", "apps", ["ouvri", "ouvrir", "open", "lanse", "lancer", "launch"],
        ["ouvri", "ouvrir", "open", "lanse", "lancer", "launch", "demarrer"])
def a_open(args, quiet=False):
    if not not_root():
        return False
    q = " ".join(args) or ui.ask(T('Which app, file or website? (e.g. firefox, calculator)'))
    if not q:
        return False
    if os.path.exists(os.path.expanduser(q)):
        launch(["xdg-open", os.path.expanduser(q)])
        return True
    if re.match(r"^(https?://|www\.)", q):
        launch(["xdg-open", q if q.startswith("http") else "https://" + q])
        return True
    apps = find_apps(q)
    if not apps:
        if has(q.split()[0]):
            launch(q.split())
            return True
        if not quiet:
            ui.msg(T('No app "{q}" found.', q=q))
        return False
    f = apps[0][0]
    if len(apps) > 1:
        seen, items = set(), []
        for p, n in apps:
            if n not in seen:
                seen.add(n)
                items.append((p, n))
        if len(items) > 1:
            f = ui.menu(T('Several apps found:'), items[:20])
            if not f:
                return True
    open_desktop(f)
    ui.status(T('Opening {app}...', app=dict(apps).get(f, q)))
    return True


@action("kill", "apps", ["touye", "tuer", "fermer", "kill"],
        ["touye", "tuer", "kill", "bloke", "bloque", "freeze", "pa reponn", "ne repond pas", "not responding"])
def a_kill(args):
    if args:
        q = " ".join(args)
        return ui.msg(T('"{p}" closed.', p=q) if ok(["pkill", "-i", "-f", q]) else T('"{p}" was not running.', p=q))
    items = []
    for l in out(["ps", "-u", str(os.getuid()), "-o", "pid=,rss=,comm=", "--sort=-rss"]).splitlines()[:15]:
        pid, rss, comm = l.split(None, 2)
        items.append((pid, f"{comm:<22} {int(rss) // 1024} Mo"))
    pid = ui.menu(T('Which program to close? (biggest memory users first)'), items)
    if pid:
        run(["kill", pid])
        time.sleep(2)
        run(["kill", "-9", pid])
        ui.msg(T('"{p}" closed.', p=pid))


@action("startup", "apps", ["demaraj", "demarrage", "startup", "autostart"],
        ["demaraj", "demarrage", "startup", "autostart", "au demarrage", "lè machin nan limen"])
def a_startup(args):
    if not not_root():
        return
    d = os.path.expanduser("~/.config/autostart")
    os.makedirs(d, exist_ok=True)
    a = ui.menu(T('Startup applications:'), [("add", T('Add an app')), ("del", T('Remove an app')), ("list", T('Show the list'))])
    cur = [(f, (re.search(r"^Name=(.*)$", open(f, errors="ignore").read(), re.M) or [None, os.path.basename(f)])[1])
           for f in sorted(glob.glob(d + "/*.desktop"))]
    if a == "add":
        q = ui.ask(T('Which app, file or website? (e.g. firefox, calculator)'))
        apps = find_apps(q) if q else []
        if not apps:
            return ui.msg(T('No app "{q}" found.', q=q or ""))
        shutil.copy(apps[0][0], d)
        ui.msg(T('{app} will start at login.', app=apps[0][1]))
    elif a == "del":
        if not cur:
            return ui.msg(T('The list is empty.'))
        f = ui.menu(T('Remove an app'), cur)
        if f:
            os.remove(f)
            ui.msg(T('Done.'))
    elif a == "list":
        ui.msg("\n".join(n for _, n in cur) or T('The list is empty.'))


# ---------------------------------------------------------------- Fichye ak disk

@action("usb", "files", ["usb", "kle", "cle"],
        ["usb", "kle usb", "cle usb", "ejekte", "ejecter", "eject", "disk deyo", "disque externe"])
def a_usb(args):
    try:
        data = json.loads(out(["lsblk", "-J", "-p", "-o", "NAME,TRAN,SIZE,MOUNTPOINT,HOTPLUG,LABEL,TYPE"]))
    except ValueError:
        return ui.msg(T("That didn't work."))
    disks = [d for d in data.get("blockdevices", []) if d.get("tran") == "usb" or d.get("hotplug") in (True, "1")]
    disks = [d for d in disks if d.get("type") == "disk"]
    if not disks:
        return ui.msg(T('No USB drive or external disk.'))
    items = []
    for d in disks:
        parts = d.get("children") or [d]
        mnts = ", ".join(p.get("mountpoint") or "" for p in parts if p.get("mountpoint")) or T('not mounted')
        label = " ".join(p.get("label") or "" for p in parts).strip()
        items.append((d["name"], f"{d['name']}  {d['size']}  {label}  {mnts}"))
    dev = ui.menu(T('Choose the disk to eject:'), items)
    if not dev or not need("udisksctl", "udisks2"):
        return
    disk = next(d for d in disks if d["name"] == dev)
    for p in disk.get("children") or [disk]:
        if p.get("mountpoint") and not ok(["udisksctl", "unmount", "-b", p["name"]]):
            return ui.msg(T("Can't unmount {p}. Close open files on it.", p=p["name"]))
    run(["udisksctl", "power-off", "-b", dev])
    ui.msg(T('You can remove the disk now.'))


@action("bigfiles", "files", ["gwofichye", "grosfichiers", "bigfiles"],
        ["gwo fichye", "gros fichiers", "big files", "plein", "full", "espas", "espace"])
def a_bigfiles(args):
    d = os.path.expanduser(args[0] if args else "~")
    ui.status(T('Searching in {d}...', d=d))
    files = []
    for root, dirs, fs in os.walk(d):
        dirs[:] = [x for x in dirs if not os.path.ismount(os.path.join(root, x))]
        for f in fs:
            p = os.path.join(root, f)
            try:
                if not os.path.islink(p):
                    files.append((os.path.getsize(p), p))
            except OSError:
                pass
    files.sort(reverse=True)
    lines = [f"{s / 1048576:8.0f} Mo  {p}" for s, p in files[:20]]
    ui.msg(T('20 biggest files in {d}:', d=d) + "\n\n" + "\n".join(lines))


@action("diskhealth", "files", ["santedisk", "santedisque", "diskhealth", "smart"],
        ["sante disk", "sante disque", "disk health", "smart", "smartctl", "ssd", "hdd", "disk la ap mouri", "disque mort"])
def a_diskhealth(args):
    if not need("smartctl", "smartmontools"):
        return
    disks = []
    for l in out(["lsblk", "-d", "-n", "-o", "NAME,TYPE"]).splitlines():
        p = l.split()
        if len(p) == 2 and p[1] == "disk" and not p[0].startswith(("zram", "loop")):
            disks.append(p[0])
    if not disks:
        return ui.msg(T('No disk found.'))
    ui.status(T('Reading disk health...'))
    script = "for d in " + " ".join("/dev/" + d for d in disks) + "; do o=$(smartctl -j -H -A -i $d); echo \"$o\" | grep -q smart_status || o=$(smartctl -d sat -j -H -A -i $d); echo \"$o\"; echo '@@@'; done"
    reports = out(["sh", "-c", script], root=True).split("@@@")
    res = []
    for d, raw in zip(disks, reports):
        try:
            j = json.loads(raw)
        except ValueError:
            res.append(f"/dev/{d}: " + T('cannot read health (USB box or unsupported disk)'))
            continue
        name = (j.get("model_name") or "").strip()
        size = j.get("user_capacity", {}).get("bytes", 0) // 10**9
        passed = j.get("smart_status", {}).get("passed")
        info, warn = [], []
        hours = j.get("power_on_time", {}).get("hours")
        if hours is not None:
            info.append(T('{h} hours of use', h=hours))
        temp = j.get("temperature", {}).get("current")
        if temp:
            info.append(f"{temp} °C")
            if temp >= 60:
                warn.append(T('too hot'))
        nv = j.get("nvme_smart_health_information_log")
        if nv:
            used = nv.get("percentage_used", 0)
            info.append(T('{p}% worn', p=used))
            if used >= 80:
                warn.append(T('almost worn out'))
            if nv.get("media_errors", 0):
                warn.append(T('{n} read errors', n=nv["media_errors"]))
        for a in j.get("ata_smart_attributes", {}).get("table", []):
            raw_v = a.get("raw", {}).get("value", 0)
            if a.get("id") in (5, 197, 198) and raw_v:
                warn.append(T('{n} bad sectors ({attr})', n=raw_v, attr=a.get("name", "")))
        if passed is None:
            verdict = "?"
        elif not passed:
            verdict = "✘ " + T('FAILING: copy your files elsewhere now!')
        elif warn:
            verdict = "⚠ " + T('Watch it, make backups') + " (" + ", ".join(warn) + ")"
        else:
            verdict = "✔ " + T('Good')
        res.append(f"/dev/{d} {name} {size} GB\n   {verdict}" + ("\n   " + ", ".join(info) if info else ""))
    ui.msg("\n\n".join(res))


@action("backup", "files", ["sove", "sauvegarde", "backup"],
        ["sove", "sovgad", "sauvegarde", "sauvegarder", "backup", "kopi", "copie"])
def a_backup(args):
    src = ui.ask(T('Which folder to back up?'), os.path.expanduser("~/Documents"))
    if not src:
        return
    src = os.path.expanduser(src)
    if not os.path.isdir(src):
        return ui.msg(T('This file or folder does not exist: {f}', f=src))
    media = sorted(glob.glob(f"/media/{getpass.getuser()}/*") + glob.glob(f"/run/media/{getpass.getuser()}/*"))
    dst = ui.ask(T('Where to put the backup? (e.g. a USB drive)'), media[0] if media else "")
    if not dst:
        return
    dst = os.path.expanduser(dst)
    if not os.path.isdir(dst):
        return ui.msg(T('This file or folder does not exist: {f}', f=dst))
    f = os.path.join(dst, f"sovgad-{os.path.basename(src.rstrip('/'))}-{time.strftime('%Y%m%d-%H%M')}.tar.gz")
    ui.status(T('Backing up...'))
    if ok(["tar", "-czf", f, "-C", os.path.dirname(src.rstrip("/")), os.path.basename(src.rstrip("/"))]):
        run(["sync"])
        ui.msg(T('Backup finished:\n{f} ({size})', f=f, size=f"{os.path.getsize(f) / 1048576:.0f} Mo"))
    else:
        ui.msg(T("That didn't work."))


def free_mb():
    st = os.statvfs("/")
    return st.f_bavail * st.f_frsize // 1048576


SMB_CONF = "/etc/samba/smb.conf"
SMB_HELPER = "/etc/samba/helper.conf"


def smb_shares():
    """Dosye helper pataje yo: {non: {kle: valè}}."""
    shares, cur = {}, None
    for l in read(SMB_HELPER, "").splitlines():
        l = l.strip()
        m = re.match(r"\[(.+)\]$", l)
        if m:
            cur = shares.setdefault(m.group(1), {})
        elif cur is not None and "=" in l and not l.startswith(("#", ";")):
            k, _, v = l.partition("=")
            cur[k.strip()] = v.strip()
    return shares


def smb_write(shares):
    """Ekri helper.conf, tcheke l ak testparm, epi rechaje Samba."""
    old = read(SMB_HELPER, "")
    txt = "# " + T('Managed by helper') + "\n"
    for name, opts in shares.items():
        txt += f"\n[{name}]\n" + "".join(f"   {k} = {v}\n" for k, v in opts.items())
    run(["tee", SMB_HELPER], root=True, inp=txt)
    t = run(["testparm", "-s", SMB_CONF], root=True)
    if t.returncode != 0:
        run(["tee", SMB_HELPER], root=True, inp=old + "\n")
        ui.msg(T('Invalid Samba setting, nothing was changed:\n{err}', err=(t.stderr or "").strip()[-600:]))
        return False
    ok(["systemctl", "enable", "--now", "smbd"], root=True)
    ok(["systemctl", "reload-or-restart", "smbd"], root=True)
    return True


def smb_ready():
    """Enstale Samba si l manke epi mete 'include' helper.conf nan smb.conf."""
    if not os.path.exists("/usr/sbin/smbd"):
        if not ui.yesno(T('To share folders, Samba must be installed. Install it?')):
            return False
        ok(["apt", "install", "-y", "samba"], root=True, capture=False)
        if not os.path.exists("/usr/sbin/smbd"):
            return False
    if not any(l.strip().replace(" ", "") == "include=" + SMB_HELPER for l in read(SMB_CONF, "").splitlines()):
        if not os.path.exists(SMB_HELPER):
            run(["tee", SMB_HELPER], root=True, inp="# " + T('Managed by helper') + "\n")
        run(["tee", "-a", SMB_CONF], root=True, inp=f"\n# helper\ninclude = {SMB_HELPER}\n")
    if has("ufw") and "Status: active" in out(["ufw", "status"], root=True):
        ok(["ufw", "allow", "samba"], root=True)
    return True


def smb_where(name):
    ip = (local_ips() or ["?"])[0]
    return T('On Windows, type in the address bar: {win}\nOn Linux, Mac or Android: {smb}',
             win=f"\\\\{ip}\\{name}", smb=f"smb://{ip}/{name}")


@action("share", "files", ["patajedosye", "partagedossier", "samba", "sharefolder"],
        ["pataje dosye", "partager dossier", "partager un dossier", "share folder", "share a folder", "samba", "smb",
         "dosye sou rezo", "dossier reseau", "network folder"])
def a_share(args):
    a = ui.menu(T('Share a folder:'), [
        ("add", T('Share a folder')), ("remove", T('Stop sharing a folder')),
        ("list", T('Shared folders')), ("pass", T('Set the password for shared folders'))])
    if not a or not smb_ready():
        return
    me = getpass.getuser()
    shares = smb_shares()
    if a == "add":
        d = ui.ask(T('Which folder to share?'), os.path.expanduser("~/Public"))
        if not d:
            return
        d = os.path.abspath(os.path.expanduser(d))
        if not os.path.isdir(d):
            return ui.msg(T('This file or folder does not exist: {f}', f=d))
        name = re.sub(r"[^A-Za-z0-9_-]", "_", "".join(c for c in unicodedata.normalize("NFD", os.path.basename(d)) if unicodedata.category(c) != "Mn") or "share")[:40]
        name = ui.ask(T('Name seen on the network:'), name)
        if not name:
            return
        name = re.sub(r"[^A-Za-z0-9_-]", "_", name)[:40]
        who = ui.menu(T('Who can open it?'), [("guest", T('Everyone on the network (no password)')),
                                               ("me", T('Only with my password'))])
        rw = ui.menu(T('What can they do?'), [("ro", T('Read only')), ("rw", T('Read and write'))])
        if not who or not rw:
            return
        opts = {"comment": "helper", "path": d, "read only": "yes" if rw == "ro" else "no", "force user": me}
        if who == "guest":
            opts["guest ok"] = "yes"
        else:
            opts["valid users"] = me
            opts["guest ok"] = "no"
        shares[name] = opts
        if not smb_write(shares):
            return
        msg = T('Folder {d} is shared as "{name}".', d=d, name=name) + "\n\n" + smb_where(name)
        if who == "me":
            if me not in out(["pdbedit", "-L"], root=True):
                msg += "\n\n" + T('First choose "Set the password for shared folders".')
            else:
                msg += "\n\n" + T('User: {u}', u=me)
        ui.msg(msg)
    elif a == "remove":
        if not shares:
            return ui.msg(T('No folder is shared.'))
        n = ui.menu(T('Stop sharing which folder?'), [(k, f"{k}  ({v.get('path', '')})") for k, v in shares.items()])
        if n and n in shares:
            del shares[n]
            smb_write(shares) and ui.msg(T('"{name}" is no longer shared.', name=n))
    elif a == "list":
        if not shares:
            return ui.msg(T('No folder is shared.'))
        ip = (local_ips() or ["?"])[0]
        ui.msg("\n\n".join(
            f"{k}: {v.get('path', '')}\n   smb://{ip}/{k}   "
            + (T('no password') if v.get("guest ok") == "yes" else T('with password'))
            + ", " + (T('read only') if v.get("read only") == "yes" else T('read and write'))
            for k, v in shares.items()))
    elif a == "pass":
        p1 = ui.password(T('New password for shared folders (user {u}):', u=me))
        if not p1:
            return
        if ui.password(T('Type it again:')) != p1:
            return ui.msg(T('The two passwords are not the same.'))
        r = run(["smbpasswd", "-s", "-a", me], root=True, inp=f"{p1}\n{p1}\n")
        ui.msg(T('Password saved. User: {u}', u=me) if r.returncode == 0 else (r.stderr or T("That didn't work.")))


@action("clean", "files", ["netwaye", "nettoyer", "clean"],
        ["netwaye", "nettoyer", "clean", "cleanup", "liberer", "free space"], term=True)
def a_clean(args):
    before = free_mb()
    ok(["apt", "autoremove", "-y"], root=True, capture=False)
    ok(["apt", "clean"], root=True)
    run(["journalctl", "--vacuum-time=7d"], root=True)
    shutil.rmtree(os.path.expanduser("~/.cache/thumbnails"), ignore_errors=True)
    if has("flatpak"):
        run(["flatpak", "uninstall", "--unused", "-y"])
    ui.msg(T('Cleanup done. Space freed: {mb} MB.', mb=max(free_mb() - before, 0)))


# ---------------------------------------------------------------- Sistèm

def read(p, default="?"):
    try:
        return open(p).read().strip()
    except OSError:
        return default


@action("system", "system", ["sistem", "systeme", "system", "info"],
        ["sistem", "systeme", "system", "info", "enfomasyon", "information", "ram", "memwa", "memoire"])
def a_system(args):
    osr = dict(re.findall(r'^(\w+)="?([^"\n]*)"?', read("/etc/os-release", ""), re.M))
    cpu = re.search(r"model name\s*:\s*(.*)", read("/proc/cpuinfo", ""))
    mem = dict(re.findall(r"^(\w+):\s+(\d+)", read("/proc/meminfo", ""), re.M))
    tot, av = int(mem.get("MemTotal", 0)) / 1048576, int(mem.get("MemAvailable", 0)) / 1048576
    du = shutil.disk_usage("/")
    up = float(read("/proc/uptime", "0").split()[0])
    bat = glob.glob("/sys/class/power_supply/BAT*/capacity")
    ui.msg("\n".join([
        T('Computer: {v}', v=os.uname().nodename),
        T('System: {v}', v=osr.get("PRETTY_NAME", "?")),
        T('Kernel: {v}', v=os.uname().release),
        T('Desktop: {v}', v=os.environ.get("XDG_CURRENT_DESKTOP", "?")),
        T('CPU: {v}', v=cpu.group(1) if cpu else "?"),
        T('Memory: {used} GiB used of {tot} GiB', used=f"{tot - av:.1f}", tot=f"{tot:.1f}"),
        T('Disk: {used} GB used of {tot} GB ({free} GB free)', used=f"{du.used / 1e9:.0f}", tot=f"{du.total / 1e9:.0f}", free=f"{du.free / 1e9:.0f}"),
        T('Battery: {v}', v=read(bat[0]) + "%" if bat else "-"),
        T('Up for: {h} h {m} min', h=int(up // 3600), m=int(up % 3600 // 60)),
    ]))


@action("battery", "system", ["batri", "batterie", "battery"], ["batri", "batterie", "battery", "chaj", "charge"])
def a_battery(args):
    b = sorted(glob.glob("/sys/class/power_supply/BAT*"))
    if not b:
        return ui.msg(T('This computer has no battery.'))
    b = b[0]
    full = read(b + "/energy_full", "") or read(b + "/charge_full", "")
    design = read(b + "/energy_full_design", "") or read(b + "/charge_full_design", "")
    health = f"{int(full) * 100 // int(design)}%" if full.isdigit() and design.isdigit() and int(design) else "?"
    ui.msg(T('Charge: {pct}%\nStatus: {st}\nBattery health: {health}', pct=read(b + "/capacity"), st=read(b + "/status"), health=health))


@action("temp", "system", ["tanperati", "temperature", "temp"],
        ["tanperati", "temperature", "temp", "cho", "chaud", "hot", "chofe", "chauffe"])
def a_temp(args):
    if has("sensors"):
        return ui.msg("\n".join(l for l in out(["sensors"]).splitlines() if "°C" in l)[:3000])
    lines = []
    for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        t = read(z + "/temp", "")
        if t.lstrip("-").isdigit():
            lines.append(f"{read(z + '/type')}: {int(t) // 1000}°C")
    ui.msg("\n".join(lines) or T('Command "{cmd}" is not installed (package: {pkg}). Install it?', cmd="sensors", pkg="lm-sensors"))


@action("memory", "system", ["memwa", "memoire", "memory", "ram", "cpu"],
        ["memwa", "memoire", "memory", "ram", "cpu", "pwosese", "processeur", "lan", "lent", "slow", "top",
         "memwa plen", "memoire pleine", "memory full", "ram plen", "ram pleine", "ki pwogram ki manje"])
def a_memory(args):
    mem = {}
    for l in read("/proc/meminfo", "").splitlines():
        k, _, v = l.partition(":")
        mem[k] = int(v.split()[0]) // 1024 if v.split() else 0
    tot, avail = mem.get("MemTotal", 0), mem.get("MemAvailable", 0)
    sw, swf = mem.get("SwapTotal", 0), mem.get("SwapFree", 0)
    load = read("/proc/loadavg", "0 0 0").split()[:3]
    # xgettext: no-python-format
    txt = T('Memory: {used} MB used of {tot} MB ({p}%)', used=tot - avail, tot=tot, p=(tot - avail) * 100 // max(tot, 1))
    txt += "\n" + T('Swap: {used} MB used of {tot} MB', used=sw - swf, tot=sw)
    txt += "\n" + T('Processor load: {l} (for {n} cores)', l=" ".join(load), n=os.cpu_count())
    for title, key in ((T('Using the most memory:'), "-rss"), (T('Using the most processor:'), "-%cpu")):
        rows = out(["ps", "-eo", "comm,rss,%cpu", "--sort=" + key, "--no-headers"]).splitlines()[:6]
        txt += "\n\n" + title
        for r in rows:
            p = r.split()
            if len(p) >= 3:
                txt += f"\n   {p[0][:22]:<22} {int(p[1]) // 1024:>6} MB  {p[2]:>5}%"
    if tot and avail * 100 // tot < 10:
        txt += "\n\n" + T('Memory is almost full. Close programs, or turn on zram in "Swap and zram".')
    ui.msg(txt)


@action("swap", "system", ["swap", "zram"], ["swap", "zram", "memwa vityel", "memoire virtuelle", "virtual memory"])
def a_swap(args):
    swaps = [l.split() for l in read("/proc/swaps", "").splitlines()[1:] if len(l.split()) >= 3]
    show = "\n".join(f"{w[0]}  {int(w[2]) // 1024} MB" for w in swaps)
    files = [w[0] for w in swaps if w[1] == "file"]
    a = ui.menu(T('Swap now:') + "\n" + (show or T('none')), [
        ("zon", T('Turn on zram (compressed memory, recommended)')), ("zoff", T('Turn off zram')),
        ("fon", T('Create a swap file')), ("foff", T('Remove the swap file'))])
    if a == "zon":
        if not os.path.exists("/etc/default/zramswap"):
            ok(["apt", "install", "-y", "zram-tools"], root=True, capture=False)
        run(["tee", "/etc/default/zramswap"], root=True, inp="# " + T('Managed by helper') + "\nALGO=zstd\nPERCENT=50\nPRIORITY=100\n")
        ok(["systemctl", "enable", "zramswap"], root=True)
        ok(["systemctl", "restart", "zramswap"], root=True) and ui.msg(T('zram is on.'))
    elif a == "zoff":
        ok(["systemctl", "disable", "--now", "zramswap"], root=True) and ui.msg(T('zram is off.'))
    elif a == "fon":
        if files or os.path.exists("/swapfile"):
            return ui.msg(T('There is already a swap file: {f}', f=", ".join(files) or "/swapfile"))
        g = ui.ask(T('Size of the swap file in GB:'), "4")
        if not g or not g.isdigit() or not 1 <= int(g) <= 64:
            return
        ui.status(T('Creating the swap file...'))
        if out(["findmnt", "-n", "-o", "FSTYPE", "/"]).strip() == "btrfs":
            good = ok(["btrfs", "filesystem", "mkswapfile", "--size", g + "G", "/swapfile"], root=True)
        else:
            good = (ok(["fallocate", "-l", g + "G", "/swapfile"], root=True) and ok(["chmod", "600", "/swapfile"], root=True)
                    and ok(["mkswap", "/swapfile"], root=True))
        if not good or not ok(["swapon", "/swapfile"], root=True):
            run(["rm", "-f", "/swapfile"], root=True)
            return ui.msg(T("That didn't work."))
        if "/swapfile" not in read("/etc/fstab", ""):
            run(["tee", "-a", "/etc/fstab"], root=True, inp="/swapfile none swap sw 0 0\n")
        ui.msg(T('Swap file of {g} GB is on.', g=g))
    elif a == "foff":
        if not os.path.exists("/swapfile"):
            return ui.msg(T('There is no /swapfile.') + (" " + T('Other swap files were not made by helper: {f}', f=", ".join(files)) if files else ""))
        ok(["swapoff", "/swapfile"], root=True)
        ok(["sed", "-i", "\\|^/swapfile |d", "/etc/fstab"], root=True)
        ok(["rm", "-f", "/swapfile"], root=True) and ui.msg(T('Swap file removed.'))


@action("services", "system", ["sevis", "services", "service", "systemctl"],
        ["sevis", "service", "services", "systemctl", "demon", "daemon", "apache", "mysql", "nginx"])
def a_services(args):
    run_now = [l.split()[0] for l in out(["systemctl", "list-units", "--type=service", "--state=running",
                                          "--no-legend", "--plain"]).splitlines() if l.split()]
    items = [("__name", T('Type a service name...'))] + [(u, u[:-8] if u.endswith(".service") else u) for u in run_now]
    u = args[0] if args else ui.menu(T('Running services (choose one):'), items)
    if u == "__name":
        u = ui.ask(T('Service name (e.g. apache2, mariadb):'))
    if not u:
        return
    u = u if u.endswith(".service") else u + ".service"
    if not out(["systemctl", "list-unit-files", u, "--no-legend"]).strip():
        return ui.msg(T('Service {s} not found.', s=u))
    state = out(["systemctl", "is-active", u]).strip()
    boot = out(["systemctl", "is-enabled", u]).strip()
    a = ui.menu(T('{s}: {state}, at startup: {boot}', s=u, state=state, boot=boot), [
        ("start", T('Start')), ("stop", T('Stop')), ("restart", T('Restart')),
        ("enable", T('Start at boot')), ("disable", T('Do not start at boot')), ("log", T('Show its log'))])
    if a == "log":
        ui.msg(out(["journalctl", "-u", u, "-n", "25", "--no-pager", "-q"]) or T('Nothing.'))
    elif a:
        r = run(["systemctl", a, u], root=True)
        ui.msg(T('{s}: {state}, at startup: {boot}', s=u, state=out(["systemctl", "is-active", u]).strip(),
                 boot=out(["systemctl", "is-enabled", u]).strip()) if r.returncode == 0 else (r.stderr or T("That didn't work.")))


@action("printer", "system", ["enprimant", "imprimante", "printer", "print"],
        ["enprimant", "imprimante", "imprimer", "printer", "print", "enprime", "cups"])
def a_printer(args):
    if not has("lpstat"):
        if not ui.yesno(T('The printing system (CUPS) is not installed. Install it?')):
            return
        ok(["apt", "install", "-y", "cups", "cups-browsed", "printer-driver-all"], root=True, capture=False)
        ok(["usermod", "-aG", "lpadmin", getpass.getuser()], root=True)
    a = ui.menu(T('Printers:'), [("list", T('Show printers')), ("add", T('Add a printer')),
                                 ("test", T('Print a test page')), ("queue", T('Cancel waiting prints'))])
    printers = [l.strip() for l in out(["lpstat", "-e"]).splitlines() if l.strip()]
    if a == "list":
        ui.msg(out(["lpstat", "-p", "-d"]).strip() or T('No printer.'))
    elif a == "add":
        if is_de("kde", "plasma") and has("kcmshell6"):
            launch(["kcmshell6", "kcm_printer_manager"])
        elif has("system-config-printer"):
            launch(["system-config-printer"])
        else:
            if ui.yesno(T('Install the printer settings tool?')):
                ok(["apt", "install", "-y", "system-config-printer"], root=True, capture=False)
                launch(["system-config-printer"])
            else:
                launch(["xdg-open", "http://localhost:631/admin"])
        ui.msg(T('Plug in or turn on the printer: most recent printers are added automatically.'))
    elif a == "test":
        if not printers:
            return ui.msg(T('No printer.'))
        pr = printers[0] if len(printers) == 1 else ui.menu(T('Which printer?'), [(p, p) for p in printers])
        page = next((f for f in ("/usr/share/cups/data/testprint", "/usr/share/cups/data/default-testpage.pdf") if os.path.exists(f)), "")
        if pr and page:
            r = run(["lp", "-d", pr, page])
            ui.msg(T('Test page sent to {p}.', p=pr) if r.returncode == 0 else (r.stderr or T("That didn't work.")))
    elif a == "queue":
        ok(["cancel", "-a"]) and ui.msg(T('Waiting prints canceled.'))


@action("firmware", "system", ["firmware", "pilot", "pilote", "driver"],
        ["firmware", "pilot", "pilote", "driver", "drivers", "nvidia", "wifi pa parèt", "pas de wifi"], term=True)
def a_firmware(args):
    log = out(["journalctl", "-k", "-b", "--no-pager", "-q"]) or out(["dmesg"], root=True)
    missing = sorted(set(re.findall(r"(?:Direct firmware load for|failed to load firmware|firmware: failed to load) (\S+)", log)))
    txt = (T('Missing firmware:') + "\n" + "\n".join("   " + m.rstrip(".,:") for m in missing)) if missing else T('No missing firmware in the system log.')
    gpu = out(["lspci"])
    if "NVIDIA" in gpu.upper() and not out(["lsmod"]).count("nvidia"):
        txt += "\n\n" + T('NVIDIA card found without the NVIDIA driver (package nvidia-driver, needs the "non-free" section).')
    if not missing:
        return ui.msg(txt)
    if ui.yesno(txt + "\n\n" + T('Search and install the missing firmware now?')):
        if not has("isenkram-autoinstall-firmware"):
            ok(["apt", "install", "-y", "isenkram-cli"], root=True, capture=False)
        ok(["isenkram-autoinstall-firmware"], root=True, capture=False)
        ui.msg(T('Done. Restart the computer to use the new firmware.'))


@action("time", "system", ["le", "heure", "time", "date", "dat"],
        ["le", "heure", "time", "date", "dat", "zone", "timezone", "fuseau"])
def a_time(args):
    tz = out(["timedatectl", "show", "-p", "Timezone", "--value"]).strip()
    a = ui.menu(T('Now: {now} ({tz})', now=time.strftime("%d/%m/%Y %H:%M"), tz=tz), [
        ("haiti", T('Use Haiti time')), ("zone", T('Choose another time zone')), ("ntp", T('Automatic time from Internet'))])
    if a == "haiti":
        ok(["timedatectl", "set-timezone", "America/Port-au-Prince"], root=True) and \
            ui.msg(T('Time zone: {tz}', tz="America/Port-au-Prince"))
    elif a == "zone":
        z = ui.ask(T('Time zone (e.g. America/New_York):'))
        if z:
            ui.msg(T('Time zone: {tz}', tz=z) if ok(["timedatectl", "set-timezone", z], root=True) else T("That didn't work."))
    elif a == "ntp":
        ok(["timedatectl", "set-ntp", "true"], root=True) and ui.msg(T('Time now updates automatically.'))


@action("users", "system", ["itilizate", "utilisateurs", "users", "modpas", "passwd"],
        ["itilizate", "utilisateur", "user", "compte", "account", "modpas", "mot de passe", "password"], term=True)
def a_users(args):
    a = ui.menu(T('Users:'), [("pw", T('Change my password')), ("new", T('Create a user')),
                               ("admin", T('Give admin rights')), ("list", T('List users'))])
    if a == "pw":
        run(["passwd"], capture=False)
    elif a == "new":
        u = ui.ask(T('New user name (lowercase, no spaces):'))
        if u and re.fullmatch(r"[a-z][a-z0-9_-]*", u):
            run(["adduser", u], root=True, capture=False)
        elif u:
            ui.msg(T('Invalid name.'))
    elif a == "admin":
        u = ui.ask(T('User name:'))
        if u and ui.yesno(T('Give {u} admin rights?', u=u)) and ok(["usermod", "-aG", "sudo", u], root=True):
            ui.msg(T('{u} is now an administrator.', u=u))
    elif a == "list":
        ui.msg("\n".join(f"{l.split(':')[0]}  ({l.split(':')[4]})" for l in read("/etc/passwd", "").splitlines()
                         if l.count(":") >= 6 and 1000 <= int(l.split(":")[2]) < 65534))


@action("firewall", "system", ["pafe", "parefeu", "firewall", "ufw"], ["pafe", "pare-feu", "parefeu", "firewall", "ufw", "port", "pot"])
def a_firewall(args):
    if not need("ufw", "ufw"):
        return
    a = ui.menu(T('Firewall:'), [("on", T('Turn firewall on')), ("off", T('Turn firewall off')), ("port", T('Open a port')), ("status", T('Show status'))])
    if a == "on":
        ok(["ufw", "--force", "enable"], root=True) and ui.msg(T('Firewall is on.'))
    elif a == "off":
        ok(["ufw", "disable"], root=True) and ui.msg(T('Firewall is off.'))
    elif a == "port":
        p = ui.ask(T('Which port? (e.g. 22, 80, 8080/tcp)'))
        if p and ok(["ufw", "allow", p], root=True):
            ui.msg(T('Port {p} opened.', p=p))
    elif a == "status":
        ui.msg(out(["ufw", "status", "verbose"], root=True))


SSHD_DROP = "/etc/ssh/sshd_config.d/01-helper.conf"


def sshd_effective():
    """Valè sshd ap itilize toutbon (sshd -T)."""
    v = {}
    for l in out(["sshd", "-T"], root=True).splitlines():
        k, _, val = l.partition(" ")
        v.setdefault(k, val)
    return v


def sshd_set(key, val):
    """Mete yon paramèt nan 01-helper.conf, tcheke l ak sshd -t, epi rechaje ssh."""
    old = read(SSHD_DROP, "")
    lines = [l for l in old.splitlines() if l.split(" ")[0].lower() != key.lower() and l.strip()]
    if not lines:
        lines = ["# " + T('Managed by helper')]
    lines.append(f"{key} {val}")
    new = "\n".join(lines) + "\n"
    run(["mkdir", "-p", os.path.dirname(SSHD_DROP)], root=True)
    run(["tee", SSHD_DROP], root=True, inp=new)
    t = run(["sshd", "-t"], root=True)
    if t.returncode != 0:
        if old:
            run(["tee", SSHD_DROP], root=True, inp=old)
        else:
            run(["rm", "-f", SSHD_DROP], root=True)
        ui.msg(T('Invalid SSH setting, nothing was changed:\n{err}', err=(t.stderr or "").strip()))
        return False
    if out(["systemctl", "is-active", "ssh.socket"]).strip() == "active":
        if key == "Port":
            # ssh.socket pa li sshd_config : fò n chanje pò a nan socket la tou
            run(["mkdir", "-p", "/etc/systemd/system/ssh.socket.d"], root=True)
            run(["tee", "/etc/systemd/system/ssh.socket.d/helper.conf"], root=True,
                inp=f"[Socket]\nListenStream=\nListenStream={val}\n")
        ok(["systemctl", "daemon-reload"], root=True)
        ok(["systemctl", "restart", "ssh.socket"], root=True)
    elif out(["systemctl", "is-active", "ssh"]).strip() == "active":
        ok(["systemctl", "restart", "ssh"], root=True)
    return True


def ssh_has_keys():
    f = os.path.expanduser("~/.ssh/authorized_keys")
    return any(l.strip() and not l.startswith("#") for l in read(f, "").splitlines())


@action("ssh", "system", ["ssh"], ["ssh", "a distans", "a distance", "remote", "sshd", "fail2ban"])
def a_ssh(args):
    valid = ("on", "off", "status", "port", "password", "root", "key", "mykey", "who", "fail2ban")
    a = args[0] if args and args[0] in valid else ui.menu(T('SSH:'), [
        ("on", T('Turn SSH on')), ("off", T('Turn SSH off')), ("status", T('Show status')),
        ("port", T('Change the SSH port')), ("password", T('Allow / forbid password login')),
        ("root", T('Allow / forbid root login')), ("key", T('Add a public key (authorized_keys)')),
        ("mykey", T('Create my own SSH key')), ("who", T('Who is connected')),
        ("fail2ban", T('Protect against attacks (fail2ban)'))])
    if a in ("port", "password", "root", "status") and not os.path.exists("/usr/sbin/sshd"):
        ui.msg(T('The SSH server is not installed. Choose "Turn SSH on" first.'))
        return
    if a == "on":
        if not os.path.exists("/usr/sbin/sshd"):
            ok(["apt", "install", "-y", "openssh-server"], root=True, capture=False)
        if ok(["systemctl", "enable", "--now", "ssh"], root=True):
            port = sshd_effective().get("port", "22")
            pp = "" if port == "22" else f" -p {port}"
            ui.msg(T('SSH is on. Connect with:\n{cmd}', cmd=f"ssh{pp} {getpass.getuser()}@{(local_ips() or ['?'])[0]}"))
    elif a == "off":
        ok(["systemctl", "disable", "--now", "ssh"], root=True) and ui.msg(T('SSH is off.'))
    elif a == "status":
        v = sshd_effective()
        ui.msg(T('SSH: {state}\nPort: {port}\nPassword login: {pw}\nRoot login: {root}\nKey login: {key}',
                 state=out(["systemctl", "is-active", "ssh"]).strip(), port=v.get("port", "?"),
                 pw=v.get("passwordauthentication", "?"), root=v.get("permitrootlogin", "?"),
                 key=v.get("pubkeyauthentication", "?")))
    elif a == "port":
        cur = sshd_effective().get("port", "22")
        p = ui.ask(T('New SSH port (1-65535):'), cur)
        if not p or not p.isdigit() or not 1 <= int(p) <= 65535:
            return
        if sshd_set("Port", p):
            if has("ufw") and "Status: active" in out(["ufw", "status"], root=True):
                ok(["ufw", "allow", f"{p}/tcp"], root=True)
            ui.msg(T('SSH port is now {p}. Connect with: ssh -p {p} ...', p=p))
    elif a == "password":
        on = ui.menu(T('Password login:'), [("yes", T('Allow')), ("no", T('Forbid (keys only)'))])
        if on == "no" and not ssh_has_keys() and not ui.yesno(
                T('You have no key in ~/.ssh/authorized_keys. You could be locked out. Continue?')):
            return
        if on and sshd_set("PasswordAuthentication", on):
            ui.msg(T('Done.'))
    elif a == "root":
        on = ui.menu(T('Root login:'), [("no", T('Forbid')), ("prohibit-password", T('With a key only')), ("yes", T('Allow'))])
        if on and sshd_set("PermitRootLogin", on):
            ui.msg(T('Done.'))
    elif a == "key":
        k = ui.ask(T('Paste the public key (ssh-ed25519 ... or ssh-rsa ...):')).strip()
        if not k:
            return
        if run(["ssh-keygen", "-l", "-f", "-"], inp=k + "\n").returncode != 0:
            ui.msg(T('This is not a valid public key.'))
            return
        d = os.path.expanduser("~/.ssh")
        os.makedirs(d, mode=0o700, exist_ok=True)
        f = os.path.join(d, "authorized_keys")
        if k in read(f, ""):
            ui.msg(T('This key is already there.'))
            return
        with open(f, "a") as fh:
            fh.write(k + "\n")
        os.chmod(f, 0o600)
        ui.msg(T('Key added.'))
    elif a == "mykey":
        f = os.path.expanduser("~/.ssh/id_ed25519")
        if not os.path.exists(f):
            os.makedirs(os.path.dirname(f), mode=0o700, exist_ok=True)
            if not ok(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", f, "-C", f"{getpass.getuser()}@{os.uname().nodename}"]):
                ui.msg(T('Could not create the key.'))
                return
        ui.msg(T('Your public key (give this one, never the other file):') + "\n\n" + read(f + ".pub").strip())
    elif a == "who":
        lines = [l for l in out(["who"]).splitlines() if "(" in l]
        ui.msg("\n".join(lines) if lines else T('Nobody is connected by SSH.'))
    elif a == "fail2ban":
        if not has("fail2ban-client"):
            if not ui.yesno(T('fail2ban blocks addresses that try wrong passwords too often. Install it?')):
                return
            ok(["apt", "install", "-y", "fail2ban", "python3-systemd"], root=True, capture=False)
        ok(["systemctl", "enable", "--now", "fail2ban"], root=True)
        st = out(["fail2ban-client", "status", "sshd"], root=True)
        ui.msg(T('fail2ban is on.') + ("\n\n" + st if st else ""))


@action("errors", "system", ["ere", "erreurs", "errors", "log"], ["ere", "erreur", "error", "log", "jounal", "journal", "pwoblem", "probleme"])
def a_errors(args):
    lines = out(["journalctl", "-b", "-p", "3", "--no-pager", "-q"]).splitlines()[-25:]
    ui.msg(T('Latest errors since boot:') + "\n\n" + "\n".join(l[:150] for l in lines) if lines else T('No errors.'))


@action("report", "system", ["rapo", "rapport", "report"],
        ["rapo", "rapport", "report", "teknisyen", "technicien", "technician", "depanaj", "depannage", "support"])
def a_report(args):
    ui.status(T('Collecting information...'))
    sections = [
        ("helper", lambda: VERSION),
        ("os-release", lambda: read("/etc/os-release")),
        ("uname -a", lambda: out(["uname", "-a"])),
        ("uptime", lambda: out(["uptime"])),
        ("CPU", lambda: next((l.split(":", 1)[1].strip() for l in read("/proc/cpuinfo", "").splitlines() if l.startswith("model name")), "?")),
        ("free -h", lambda: out(["free", "-h"])),
        ("df -h", lambda: out(["df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs", "-x", "efivarfs"])),
        ("lsblk", lambda: out(["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL"])),
        ("/proc/swaps", lambda: read("/proc/swaps")),
        ("ip -br addr", lambda: out(["ip", "-br", "addr"])),
        ("ip route", lambda: out(["ip", "route"])),
        ("nmcli general / device", lambda: out(["nmcli", "general"]) + "\n" + out(["nmcli", "device"])),
        ("DNS", lambda: out(["resolvectl", "dns"]) if has("resolvectl") else read("/etc/resolv.conf")),
        ("ping 1.1.1.1", lambda: out(["ping", "-c", "3", "-W", "2", "1.1.1.1"])[-200:]),
        ("apt sources", lambda: "\n".join(f"{f}:\n{read(f)}" for f in sorted(glob.glob("/etc/apt/sources.list")
                                          + glob.glob("/etc/apt/sources.list.d/*")) if not f.endswith(".gpg"))),
        ("dpkg --audit", lambda: out(["dpkg", "--audit"]) or "OK"),
        ("apt-get check", lambda: (lambda r: (r.stdout or "") + (r.stderr or ""))(run(["apt-get", "check"]))),
        ("systemctl --failed", lambda: out(["systemctl", "--failed", "--no-legend", "--plain"]) or "OK"),
        ("journalctl -p 3 -b (50)", lambda: "\n".join(out(["journalctl", "-b", "-p", "3", "--no-pager", "-q"]).splitlines()[-50:])),
        ("firmware", lambda: "\n".join(sorted(set(re.findall(r"(?:Direct firmware load for|failed to load firmware) \S+",
                                                          out(["journalctl", "-k", "-b", "--no-pager", "-q"]))))) or "OK"),
        ("lspci", lambda: out(["lspci"])),
        ("lsusb", lambda: out(["lsusb"])),
        ("aplay -l", lambda: out(["aplay", "-l"])),
        ("pactl info", lambda: out(["pactl", "info"])),
        ("sensors", lambda: out(["sensors"])),
    ]
    txt = "helper — " + T('Report for a technician') + " — " + time.strftime("%Y-%m-%d %H:%M") + "\n"
    for title, fn in sections:
        try:
            body = fn() or ""
        except Exception as e:
            body = f"({e})"
        txt += f"\n===== {title} =====\n{body.strip()}\n"
    txt = re.sub(r"(://)[^/@\s]+@", r"\1***@", txt)  # kache user:modpas nan adrès yo
    d = out(["xdg-user-dir", "DOCUMENTS"]).strip() or os.path.expanduser("~")
    if not os.path.isdir(d):
        d = os.path.expanduser("~")
    f = os.path.join(d, "helper-rapo-" + time.strftime("%Y%m%d-%H%M") + ".txt")
    with open(f, "w") as fh:
        fh.write(txt)
    ui.msg(T('Report saved:\n{f}\n\nSend this file to the person helping you. It contains no password, '
             'but it shows your computer name, your local network and your installed hardware.', f=f))
    if not sys.stdin.isatty():
        launch(["xdg-open", f])


@action("poweroff", "system", ["etenn", "eteindre", "poweroff", "shutdown"], ["etenn", "eteindre", "shutdown", "power off", "fermer l'ordinateur"])
def a_poweroff(args):
    ui.yesno(T('Shut down now?')) and run(["systemctl", "poweroff"])


@action("reboot", "system", ["rekomanse", "redemarrer", "reboot", "restart"], ["rekomanse", "redemarrer", "reboot", "restart"])
def a_reboot(args):
    ui.yesno(T('Restart now?')) and run(["systemctl", "reboot"])


@action("language", "system", ["lang", "langue", "language"], ["lang", "langue", "language", "kreyol", "francais", "english", "anglais"])
def a_language(args):
    global LANG
    l = args[0] if args else ui.menu("Lang / Langue / Language", [
        ("ht", "Kreyòl ayisyen"), ("fr", "Français"), ("en", "English")])
    l = {"kreyol": "ht", "kr": "ht", "francais": "fr", "english": "en", "anglais": "en", "angle": "en"}.get(l, l)
    if l in LANGS:
        LANG = l
        c = load_conf()
        c["lang"] = l
        save_conf(c)
        ui.msg(T('Language: English.'))


# ======================================================================
# Ede, meni, fraz lib
# ======================================================================

def help_text():
    lines = [T('helper {v}: a tool that makes everyday tasks easy on Debian.\nType "helper" for the menu, or:', v=VERSION), ""]
    for g in GROUPS:
        lines.append(" " + T(GROUP_LABELS[g]))
        for aid, a in ACTIONS.items():
            if a["group"] == g:
                n = "/".join(dict.fromkeys(a["names"][:3]))
                lines.append(f"   helper {n:<38} {T(LABELS[aid])}")
        lines.append("")
    lines.append(T('You can also type freely: helper connect wifi, helper volume 50, helper firefox'))
    return "\n".join(lines)


def menu():
    while True:
        g = ui.menu(T('Hello {user}! What do you want to do?', user=getpass.getuser()),
                    [(g, T(GROUP_LABELS[g])) for g in GROUPS] + [("quit", T('Quit'))])
        if not g or g == "quit":
            break
        while True:
            aid = ui.menu(T(GROUP_LABELS[g]), [(k, T(LABELS[k])) for k, a in ACTIONS.items() if a["group"] == g])
            if not aid:
                break
            ACTIONS[aid]["fn"]([])
            if ACTIONS[aid]["term"] or not ui.tui:
                ui.pause()


def find_command(word):
    w = norm(word)
    for aid, a in ACTIONS.items():
        if w == aid or w in [norm(n) for n in a["names"]]:
            return aid
    return None


def guess(words):
    """Konprann yon fraz lib : « konekte wifi », « mets le volume à 50 »..."""
    phrase = " " + norm(" ".join(words)) + " "
    best, score = None, 0
    for aid, a in ACTIONS.items():
        s = sum(len(k) for k in a["kw"] if f" {norm(k)} " in phrase or (len(k) > 4 and norm(k) in phrase))
        if s > score:
            best, score = aid, s
    return best


def phrase_match(words):
    """Aksyon ki gen yon fraz plizyè mo ki parèt egzakteman nan sa moun nan ekri a (oswa None)."""
    phrase = " " + norm(" ".join(words)) + " "
    best, size = None, 0
    for aid, a in ACTIONS.items():
        for k in a["kw"]:
            if " " in k.strip() and f" {norm(k)} " in phrase and len(k) > size:
                best, size = aid, len(k)
    return best


def resolve(args):
    """Ki aksyon yon liy kòmand vle di (oswa None)."""
    if not args:
        return None
    return (len(args) > 1 and phrase_match(args)) or find_command(args[0]) or guess(args)


def dispatch(args):
    """Egzekite yon kòmand oswa yon fraz lib. Retounen False si l pa konprann."""
    aid = find_command(args[0])
    if aid:
        ACTIONS[aid]["fn"](args[1:])
        return True

    # Fraz lib
    aid = guess(args)
    if aid:
        a = ACTIONS[aid]
        filler = {"la", "le", "les", "a", "an", "the", "app", "mwen", "my", "mon", "ma", "pou", "pour", "for",
                  "un", "une", "yon", "mete", "mets", "set", "put", "fe", "fais", "do", "please", "souple"}
        skip = {norm(w) for k in a["kw"] + a["names"] for w in k.split()} | filler
        rest = [w for w in args if norm(w) not in skip]
        if aid in ("open", "install", "remove", "search", "kill", "wallpaper"):
            a["fn"](rest)
            return True
        nums = [w.rstrip("%") for w in args if w.rstrip("%").isdigit()]
        a["fn"](nums[:1])
        return True
    # Petèt se non yon aplikasyon
    return bool(a_open(args, quiet=True))


def main():
    global LANG, ui
    c = load_conf()
    LANG = os.environ.get("HELPER_LANG") or c.get("lang") or ""
    ui = UI()
    if LANG not in LANGS and ui.tui and len(sys.argv) > 1 and sys.argv[1] in ("--gui", "gui"):
        LANG = lang_from_env()
    if LANG not in LANGS:
        LANG = lang_from_env()
        if ui.tui and len(sys.argv) == 1:
            a_language([])
        else:
            c["lang"] = LANG
            save_conf(c)

    args = sys.argv[1:]
    gui_ok = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if args[:1] in (["--gui"], ["gui"], ["fenet"], ["fenetre"], ["window"]) or (not args and not ui.tui and gui_ok):
        # GTK li pwòp tèks li yo (bouton estanda...) ak gettext tou : fè l swiv lang helper la
        os.environ["LANGUAGE"] = LANG
        import fenet
        return fenet.start(sys.modules[__name__])
    if not args:
        return menu()
    first = args[0]
    if first in ("-h", "--help", "help", "ede", "aide"):
        return print(help_text())
    if first in ("-v", "--version", "vesyon", "version"):
        return print(f"helper {VERSION}")

    if dispatch(args):
        return
    print(T('I don\'t understand: "{q}"', q=" ".join(args)))
    print(T('Type "helper help" to see what I can do.'))
    sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)
