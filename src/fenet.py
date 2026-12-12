# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GuyBastien
"""Fenèt grafik helper (GTK 3).
Aksyon yo se menm ak sa ki nan helper.py ; se sèlman fason pou poze kesyon yo ki chanje."""

import getpass
import glob
import locale
import os
import re
import shutil
import shlex
import sys
import threading
import traceback

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Gdk  # noqa: E402

h = None  # modil helper la

ICONS = {
    "wifi": "network-wireless", "network": "network-wired", "bluetooth": "bluetooth",
    "hotspot": "network-wireless-hotspot", "wifipass": "dialog-password", "vpn": "network-vpn", "publicip": "network-server",
    "speed": "utilities-system-monitor", "netcheck": "network-error", "wallpaper": "preferences-desktop-wallpaper",
    "volume": "audio-volume-high", "fixsound": "audio-card", "brightness": "display-brightness", "screenshot": "camera-photo",
    "sleep": "system-suspend", "theme": "preferences-desktop-theme", "keyboard": "input-keyboard",
    "lock": "system-lock-screen", "update": "system-software-update", "snapshot": "document-revert", "autoupdate": "software-update-available", "fixapt": "applications-utilities", "install": "list-add",
    "remove": "list-remove", "search": "system-search", "flathub": "package-x-generic", "open": "document-open", "kill": "process-stop",
    "startup": "system-run", "usb": "media-removable", "bigfiles": "drive-harddisk", "diskhealth": "drive-harddisk-system",
    "backup": "document-save", "share": "folder-remote", "clean": "edit-clear-all", "system": "computer", "battery": "battery",
    "temp": "temperature-normal", "memory": "utilities-system-monitor", "swap": "media-flash", "services": "preferences-system-services", "printer": "printer", "firmware": "cpu", "time": "preferences-system-time", "users": "system-users",
    "firewall": "security-high", "ssh": "utilities-terminal", "errors": "dialog-warning", "report": "text-x-generic",
    "poweroff": "system-shutdown", "reboot": "system-reboot", "language": "preferences-desktop-locale",
}
GROUP_ICONS = {"net": "network-wireless", "screen": "video-display", "apps": "applications-other",
               "files": "folder", "system": "preferences-system"}



def T(msgid, **kw):
    return h.T(msgid, **kw)


def icon(name, size):
    theme = Gtk.IconTheme.get_default()
    for n in (name, name + "-symbolic", "application-x-executable"):
        if theme.has_icon(n):
            return Gtk.Image.new_from_icon_name(n, size)
    return Gtk.Image()


def on_main(fn, *a):
    """Kouri fn nan fil prensipal GTK la epi tann rezilta a."""
    if threading.current_thread() is threading.main_thread():
        return fn(*a)
    box, ev = {}, threading.Event()

    def w():
        try:
            box["r"] = fn(*a)
        finally:
            ev.set()
        return False
    GLib.idle_add(w)
    ev.wait()
    return box.get("r")


# ======================================================================
# Kesyon yo an fenèt
# ======================================================================

class GtkUI:
    tui = False

    def __init__(self, app):
        self.app = app

    def _dialog(self):
        d = Gtk.Dialog(title="Helper", transient_for=self.app.window, modal=True)
        d.set_default_size(440, -1)
        area = d.get_content_area()
        area.set_spacing(12)
        area.set_border_width(14)
        return d, area

    def _label(self, text, mono=False):
        lbl = Gtk.Label(label=text, xalign=0, selectable=True)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(90)
        if mono:
            lbl.get_style_context().add_class("monospace")
        return lbl

    # --- msg
    def msg(self, text):
        on_main(self._msg, text)

    def _msg(self, text):
        d, area = self._dialog()
        d.add_button(T('OK'), Gtk.ResponseType.OK)
        mono = "  " in text
        lbl = self._label(text, mono)
        if text.count("\n") > 14 or len(text) > 1200:
            sw = Gtk.ScrolledWindow()
            sw.set_min_content_height(400)
            sw.set_min_content_width(680)
            sw.add(lbl)
            area.pack_start(sw, True, True, 0)
        else:
            area.pack_start(lbl, False, False, 0)
        d.show_all()
        d.run()
        d.destroy()

    # --- ask / password
    def ask(self, q, default=""):
        return on_main(self._entry, q, default, False)

    def password(self, q):
        return on_main(self._entry, q, "", True)

    def _entry(self, q, default, secret):
        d, area = self._dialog()
        d.add_button(T('Back'), Gtk.ResponseType.CANCEL)
        d.add_button(T('OK'), Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        area.pack_start(self._label(q), False, False, 0)
        e = Gtk.Entry()
        e.set_text(default or "")
        e.set_activates_default(True)
        if secret:
            e.set_visibility(False)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
            e.connect("icon-press", lambda w, *_: w.set_visibility(not w.get_visibility()))
        area.pack_start(e, False, False, 0)
        d.show_all()
        r = d.run()
        t = e.get_text()
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return None
        return t if secret else t.strip()

    # --- yesno
    def yesno(self, q):
        return on_main(self._yesno, q)

    def _yesno(self, q):
        d, area = self._dialog()
        d.add_button(T('No'), Gtk.ResponseType.NO)
        d.add_button(T('Yes'), Gtk.ResponseType.YES)
        area.pack_start(self._label(q), False, False, 0)
        d.show_all()
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.YES

    # --- menu
    def menu(self, q, items):
        return on_main(self._menu, q, items) if items else None

    def _menu(self, q, items):
        d, area = self._dialog()
        d.add_button(T('Back'), Gtk.ResponseType.CANCEL)
        area.pack_start(self._label(q), False, False, 0)
        lb = Gtk.ListBox()
        lb.set_selection_mode(Gtk.SelectionMode.NONE)
        chosen = {}
        for tag, label in items:
            row = Gtk.ListBoxRow()
            l = Gtk.Label(label=label, xalign=0)
            l.set_margin_top(8)
            l.set_margin_bottom(8)
            l.set_margin_start(10)
            l.set_margin_end(10)
            row.add(l)
            row.tag = str(tag)
            lb.add(row)

        def act(_, row):
            chosen["t"] = row.tag
            d.response(Gtk.ResponseType.OK)
        lb.connect("row-activated", act)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_propagate_natural_height(True)
        sw.set_max_content_height(430)
        sw.set_min_content_width(420)
        sw.add(lb)
        area.pack_start(sw, True, True, 0)
        d.show_all()
        d.run()
        d.destroy()
        return chosen.get("t")

    # --- number (ba)
    def number(self, q, default, lo, hi):
        return on_main(self._number, q, default, lo, hi)

    def _number(self, q, default, lo, hi):
        d, area = self._dialog()
        d.add_button(T('Back'), Gtk.ResponseType.CANCEL)
        d.add_button(T('OK'), Gtk.ResponseType.OK)
        area.pack_start(self._label(q), False, False, 0)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
        sc.set_value(default)
        sc.set_digits(0)
        area.pack_start(sc, False, False, 0)
        d.show_all()
        r = d.run()
        v = int(sc.get_value())
        d.destroy()
        return v if r == Gtk.ResponseType.OK else None

    def status(self, text):
        GLib.idle_add(self.app.set_status, text, True)

    def pause(self):
        pass


# ======================================================================
# Fenèt prensipal
# ======================================================================

CSS = b"""
.tile { padding: 14px 8px; border-radius: 12px; }
.tile label { font-size: 10.5pt; }
.status { padding: 6px 12px; }
.side row { padding: 2px 6px; }
.side label { font-size: 10.5pt; }
.card { background-color: alpha(@theme_fg_color, 0.06); border-radius: 14px; padding: 14px 16px; }
.card-title { font-weight: bold; }
.card-value { font-size: 16pt; font-weight: bold; }
.hello { font-size: 17pt; font-weight: bold; }
"""


class App:
    def __init__(self):
        self.busy = False
        self.window = Gtk.Window()
        self.window.set_default_size(860, 580)
        dev_icon = os.path.join(os.path.dirname(os.path.realpath(__file__)), "helper.svg")
        if Gtk.IconTheme.get_default().has_icon("helper"):
            self.window.set_icon_name("helper")
        elif os.path.exists(dev_icon):
            self.window.set_icon_from_file(dev_icon)
        self.cards = {}
        self.window.connect("destroy", Gtk.main_quit)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.hb = Gtk.HeaderBar(show_close_button=True)
        self.window.set_titlebar(self.hb)
        self.lang = Gtk.ComboBoxText()
        for code, name in (("ht", "Kreyòl"), ("fr", "Français"), ("en", "English")):
            self.lang.append(code, name)
        self.lang.set_active_id(h.LANG)
        self.lang.connect("changed", self.on_lang)
        self.hb.pack_end(self.lang)
        self.build()
        GLib.timeout_add_seconds(20, self.refresh_home)

    def build(self, page=None):
        child = self.window.get_child()
        if child:
            self.window.remove(child)
        self.hb.set_title("Helper")
        self.hb.set_subtitle(T('Everyday tasks made easy'))

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text(T('Type what you want to do... (e.g. connect wifi, firefox, volume 50)'))
        self.search.set_margin_top(10)
        self.search.set_margin_bottom(10)
        self.search.set_margin_start(14)
        self.search.set_margin_end(14)
        self.search.connect("activate", self.on_search)
        root.pack_start(self.search, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        side = Gtk.ListBox()
        side.get_style_context().add_class("side")
        side.add(self.side_row("home", T("Home"), "go-home"))
        for g in h.GROUPS:
            side.add(self.side_row(g, T(h.GROUP_LABELS[g]), GROUP_ICONS[g]))
        side.connect("row-selected", lambda _, r: r and self.stack.set_visible_child_name(r.page))
        side_sw = Gtk.ScrolledWindow()
        side_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        side_sw.set_size_request(230, -1)
        side_sw.add(side)
        body.pack_start(side_sw, False, False, 0)
        self.stack.add_named(self.build_home(), "home")
        body.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        body.pack_start(self.stack, True, True, 0)

        for g in h.GROUPS:
            fb = Gtk.FlowBox(homogeneous=True, selection_mode=Gtk.SelectionMode.NONE)
            fb.set_max_children_per_line(5)
            fb.set_min_children_per_line(2)
            fb.set_row_spacing(10)
            fb.set_column_spacing(10)
            fb.set_border_width(16)
            fb.set_valign(Gtk.Align.START)
            for aid, a in h.ACTIONS.items():
                if a["group"] != g:
                    continue
                b = Gtk.Button()
                b.get_style_context().add_class("tile")
                b.set_relief(Gtk.ReliefStyle.NONE)
                v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
                v.pack_start(icon(ICONS.get(aid, "system-run"), Gtk.IconSize.DIALOG), False, False, 0)
                l = Gtk.Label(label=T(h.LABELS[aid]), justify=Gtk.Justification.CENTER)
                l.set_line_wrap(True)
                l.set_max_width_chars(16)
                v.pack_start(l, False, False, 0)
                b.add(v)
                b.set_tooltip_text(" / ".join(dict.fromkeys(a["names"][:3])))
                b.connect("clicked", lambda _, x=aid: self.run_action(x, []))
                fb.add(b)
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sw.add(fb)
            self.stack.add_named(sw, g)
        root.pack_start(body, True, True, 0)

        st = Gtk.Box(spacing=8)
        st.get_style_context().add_class("status")
        self.spinner = Gtk.Spinner()
        self.status = Gtk.Label(label=T('Ready.'), xalign=0)
        self.status.set_ellipsize(3)
        st.pack_start(self.spinner, False, False, 0)
        st.pack_start(self.status, True, True, 0)
        root.pack_start(Gtk.Separator(), False, False, 0)
        root.pack_start(st, False, False, 0)

        self.window.add(root)
        self.window.show_all()
        for r in side.get_children():
            if r.page == (page or "home"):
                side.select_row(r)
        self.search.grab_focus()
        self.refresh_home()

    def side_row(self, name, label, ico):
        row = Gtk.ListBoxRow()
        b = Gtk.Box(spacing=12)
        b.set_border_width(9)
        img = icon(ico, Gtk.IconSize.LARGE_TOOLBAR)
        img.set_pixel_size(24)
        b.pack_start(img, False, False, 0)
        b.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
        row.add(b)
        row.page = name
        return row

    # ---------------------------------------------------------------- Paj akèy

    def card(self, ico, title, bar=False):
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        c.get_style_context().add_class("card")
        top = Gtk.Box(spacing=8)
        img = icon(ico, Gtk.IconSize.DND)
        img.set_pixel_size(28)
        top.pack_start(img, False, False, 0)
        t = Gtk.Label(label=title, xalign=0)
        t.get_style_context().add_class("card-title")
        top.pack_start(t, True, True, 0)
        c.pack_start(top, False, False, 0)
        val = Gtk.Label(label="…", xalign=0)
        val.get_style_context().add_class("card-value")
        val.set_ellipsize(3)
        c.pack_start(val, False, False, 0)
        lvl = None
        if bar:
            lvl = Gtk.LevelBar(min_value=0, max_value=100)
            if bar == "usage":  # koulè net pou espas itilize (pa vèt/wouj)
                for o in ("low", "high", "full"):
                    lvl.remove_offset_value(o)
            c.pack_start(lvl, False, False, 2)
        sub = Gtk.Label(label="", xalign=0)
        sub.get_style_context().add_class("dim-label")
        sub.set_ellipsize(3)
        c.pack_start(sub, False, False, 0)
        return c, (val, sub, lvl)

    def build_home(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_border_width(18)
        top = Gtk.Box(spacing=12)
        img = Gtk.Image()
        dev_icon = os.path.join(os.path.dirname(os.path.realpath(__file__)), "helper.svg")
        if Gtk.IconTheme.get_default().has_icon("helper"):
            img = Gtk.Image.new_from_icon_name("helper", Gtk.IconSize.DIALOG)
        elif os.path.exists(dev_icon):
            from gi.repository import GdkPixbuf
            img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(dev_icon, 48, 48))
        top.pack_start(img, False, False, 0)
        hello = Gtk.Label(label=T("Hello {user}!", user=getpass.getuser()), xalign=0)
        hello.get_style_context().add_class("hello")
        top.pack_start(hello, True, True, 0)
        rb = Gtk.Button.new_from_icon_name("view-refresh", Gtk.IconSize.BUTTON)
        rb.set_tooltip_text(T("Refresh"))
        rb.connect("clicked", lambda _: self.refresh_home())
        top.pack_end(rb, False, False, 0)
        box.pack_start(top, False, False, 0)

        fb = Gtk.FlowBox(homogeneous=True, selection_mode=Gtk.SelectionMode.NONE)
        fb.set_min_children_per_line(2)
        fb.set_max_children_per_line(3)
        fb.set_row_spacing(12)
        fb.set_column_spacing(12)
        fb.set_valign(Gtk.Align.START)
        self.cards = {}
        for key, ico, title, bar in (
                ("net", "network-wireless", T("Network"), False),
                ("internet", "applications-internet", T("Internet"), False),
                ("battery", "battery", T("Battery"), "battery"),
                ("disk", "drive-harddisk", T("Disk"), "usage"),
                ("ram", "media-flash", T("Memory"), "usage"),
                ("pc", "computer", T("Computer"), False)):
            c, parts = self.card(ico, title, bar)
            self.cards[key] = parts
            fb.add(c)
        box.pack_start(fb, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(box)
        return sw

    def refresh_home(self):
        def work():
            try:
                d = self.collect()
            except Exception:
                traceback.print_exc()
                return
            GLib.idle_add(self.apply_home, d)
        threading.Thread(target=work, daemon=True).start()
        return True  # pou GLib.timeout_add kontinye

    def collect(self):
        d = {"con": None, "sig": "", "ip": " ".join(h.local_ips())}
        for l in h.out(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show", "--active"]).splitlines():
            p = h.nm_split(l)
            if len(p) > 1 and re.search("wireless|ethernet|gsm", p[1]):
                d["con"] = p
                break
        for l in h.out(["nmcli", "-t", "-f", "IN-USE,SIGNAL", "dev", "wifi"]).splitlines():
            if l.startswith("*"):
                d["sig"] = h.nm_split(l)[1]
        d["internet"] = h.ok(["ping", "-c1", "-W2", "1.1.1.1"])
        d["gw"] = h.gateway()
        bat = sorted(glob.glob("/sys/class/power_supply/BAT*"))
        if bat:
            d["bat"] = (h.read(bat[0] + "/capacity", "0"), h.read(bat[0] + "/status", ""))
        du = shutil.disk_usage("/")
        d["disk"] = (du.used / 1e9, du.total / 1e9, du.free / 1e9)
        mem = dict(re.findall(r"^(\w+):\s+(\d+)", h.read("/proc/meminfo", ""), re.M))
        tot, av = int(mem.get("MemTotal", 1)) / 1048576, int(mem.get("MemAvailable", 0)) / 1048576
        d["ram"] = (tot - av, tot)
        d["up"] = float(h.read("/proc/uptime", "0").split()[0])
        return d

    def apply_home(self, d):
        if not self.cards:
            return False
        def setc(key, val, sub="", lvl=None):
            v, s_, b = self.cards[key]
            v.set_text(val)
            s_.set_text(sub)
            if b is not None and lvl is not None:
                b.set_value(max(0, min(100, lvl)))

        con = d["con"]
        if not con:
            setc("net", T("Not connected"), d["ip"])
        elif "wireless" in con[1]:
            setc("net", con[0], T("Wi-Fi, signal {s}%", s=d["sig"] or "?") + (f" · {d['ip']}" if d["ip"] else ""))
        else:
            setc("net", T("Cable (Ethernet)"), d["ip"])
        setc("internet", T("Connected") if d["internet"] else T("No connection"),
             T("Gateway: {gw}", gw=d["gw"]) if d["gw"] else "")
        if "bat" in d:
            pct, st = d["bat"]
            st = {"Charging": T("Charging"), "Discharging": T("On battery"), "Full": T("Full"),
                  "Not charging": T("Plugged in, not charging")}.get(st, st)
            setc("battery", f"{pct}%", st, int(pct) if pct.isdigit() else 0)
        else:
            setc("battery", T("No battery"), "", 0)
        used, tot, free = d["disk"]
        setc("disk", T("{free} GB free", free=f"{free:.0f}"),
             T("{used} GB used of {tot} GB", used=f"{used:.0f}", tot=f"{tot:.0f}"), used * 100 / tot)
        used, tot = d["ram"]
        setc("ram", T("{used} GiB used", used=f"{used:.1f}"), T("of {tot} GiB", tot=f"{tot:.1f}"), used * 100 / tot)
        up = d["up"]
        setc("pc", os.uname().nodename, T("Up for: {h} h {m} min", h=int(up // 3600), m=int(up % 3600 // 60)))
        return False

    def set_status(self, text, spin=None):
        self.status.set_text(text)
        if spin is True:
            self.spinner.start()
        elif spin is False:
            self.spinner.stop()
        return False

    def on_lang(self, combo):
        code = combo.get_active_id()
        if code and code != h.LANG:
            h.LANG = code
            c = h.load_conf()
            c["lang"] = code
            h.save_conf(c)
            self.build(self.stack.get_visible_child_name())

    def in_terminal(self, args):
        script = os.path.realpath(h.__file__)
        cmd = " ".join(shlex.quote(x) for x in [sys.executable, script, *args])
        cmd += f"; echo; read -r -p {shlex.quote(h.T('Press Enter to continue...'))} _"
        term = next((t for t in ("x-terminal-emulator", "konsole", "gnome-terminal", "xfce4-terminal", "xterm")
                     if h.has(t)), None)
        if not term:
            return h.ui.msg(T("That didn't work."))
        env = dict(os.environ, HELPER_LANG=h.LANG)
        argv = [term, "--", "sh", "-c", cmd] if term == "gnome-terminal" else [term, "-e", "sh", "-c", cmd]
        import subprocess
        subprocess.Popen(argv, env=env, start_new_session=True)
        self.set_status(T('This runs in a terminal.'), False)

    def run_action(self, aid, args, free=False):
        if self.busy:
            return
        if aid and h.ACTIONS[aid]["term"]:
            return self.in_terminal(args if free else [h.ACTIONS[aid]["names"][0], *args])
        self.busy = True
        self.set_status(T(h.LABELS[aid]) if aid else T('Please wait, working...'), True)

        def work():
            try:
                if free:
                    if not h.dispatch(args):
                        h.ui.msg(h.T('I don\'t understand: "{q}"', q=" ".join(args)))
                else:
                    h.ACTIONS[aid]["fn"](args)
            except Exception:
                h.ui.msg(T('An error occurred:') + "\n\n" + traceback.format_exc(limit=3))
            finally:
                GLib.idle_add(self.done)
        threading.Thread(target=work, daemon=True).start()

    def done(self):
        self.busy = False
        self.set_status(T('Ready.'), False)
        return False

    def on_search(self, entry):
        words = entry.get_text().split()
        if not words:
            return
        entry.set_text("")
        self.run_action(h.resolve(words), words, free=True)


def start(module):
    global h
    h = module
    # Deklare domèn gettext « helper » nan nivo C tou, pou GTK (GtkBuilder, Glade) jwenn tradiksyon yo
    try:
        locale.setlocale(locale.LC_ALL, "")
        locale.bindtextdomain("helper", h.LOCALEDIR or "/usr/share/locale")
        locale.textdomain("helper")
    except (locale.Error, AttributeError):
        pass
    app = App()
    h.ui = GtkUI(app)
    Gtk.main()
