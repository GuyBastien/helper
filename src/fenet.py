"""Fenèt grafik helper (GTK 3).
Aksyon yo se menm ak sa ki nan helper.py ; se sèlman fason pou poze kesyon yo ki chanje."""

import os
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
    "hotspot": "network-wireless-hotspot", "wifipass": "dialog-password", "publicip": "network-server",
    "speed": "utilities-system-monitor", "wallpaper": "preferences-desktop-wallpaper",
    "volume": "audio-volume-high", "brightness": "display-brightness", "screenshot": "camera-photo",
    "sleep": "system-suspend", "theme": "preferences-desktop-theme", "keyboard": "input-keyboard",
    "lock": "system-lock-screen", "update": "system-software-update", "install": "list-add",
    "remove": "list-remove", "search": "system-search", "open": "document-open", "kill": "process-stop",
    "startup": "system-run", "usb": "media-removable", "bigfiles": "drive-harddisk",
    "backup": "document-save", "clean": "edit-clear-all", "system": "computer", "battery": "battery",
    "temp": "temperature-normal", "time": "preferences-system-time", "users": "system-users",
    "firewall": "security-high", "ssh": "utilities-terminal", "errors": "dialog-warning",
    "poweroff": "system-shutdown", "reboot": "system-reboot", "language": "preferences-desktop-locale",
}
GROUP_ICONS = {"net": "network-wireless", "screen": "video-display", "apps": "applications-other",
               "files": "folder", "system": "preferences-system"}

GUI_TXT = {
    "search": ("Ekri sa ou vle fè... (egzanp : konekte wifi, firefox, volim 50)",
               "Écrivez ce que vous voulez faire... (ex. connecter wifi, firefox, volume 50)",
               "Type what you want to do... (e.g. connect wifi, firefox, volume 50)"),
    "ready": ("Pare.", "Prêt.", "Ready."),
    "busy": ("Tann yon ti moman, m ap travay...", "Un instant, je travaille...", "Please wait, working..."),
    "error": ("Gen yon erè :", "Une erreur est survenue :", "An error occurred:"),
    "in_terminal": ("Sa ap fèt nan yon tèminal.", "Cela se fait dans un terminal.", "This runs in a terminal."),
    "subtitle": ("Fè travay chak jou fasil", "Les tâches de tous les jours, en simple", "Everyday tasks made easy"),
}


def T(key, **kw):
    if key in GUI_TXT:
        s = GUI_TXT[key][h.LANGS.index(h.LANG)]
        return s.format(**kw) if kw else s
    return h.T(key, **kw)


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
        d.add_button(T("ok"), Gtk.ResponseType.OK)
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
        d.add_button(T("back"), Gtk.ResponseType.CANCEL)
        d.add_button(T("ok"), Gtk.ResponseType.OK)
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
        d.add_button(T("no"), Gtk.ResponseType.NO)
        d.add_button(T("yes"), Gtk.ResponseType.YES)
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
        d.add_button(T("back"), Gtk.ResponseType.CANCEL)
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
        d.add_button(T("back"), Gtk.ResponseType.CANCEL)
        d.add_button(T("ok"), Gtk.ResponseType.OK)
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
"""


class App:
    def __init__(self):
        self.busy = False
        self.window = Gtk.Window()
        self.window.set_default_size(860, 580)
        self.window.set_icon_name("preferences-system")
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

    def build(self, page=None):
        child = self.window.get_child()
        if child:
            self.window.remove(child)
        self.hb.set_title("Helper")
        self.hb.set_subtitle(T("subtitle"))

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text(T("search"))
        self.search.set_margin_top(10)
        self.search.set_margin_bottom(10)
        self.search.set_margin_start(14)
        self.search.set_margin_end(14)
        self.search.connect("activate", self.on_search)
        root.pack_start(self.search, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        side = Gtk.StackSidebar(stack=self.stack)
        side.set_size_request(210, -1)
        body.pack_start(side, False, False, 0)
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
                l = Gtk.Label(label=T("act_" + aid), justify=Gtk.Justification.CENTER)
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
            self.stack.add_titled(sw, g, T("grp_" + g))
            self.stack.child_set_property(sw, "icon-name", GROUP_ICONS[g])
        root.pack_start(body, True, True, 0)

        st = Gtk.Box(spacing=8)
        st.get_style_context().add_class("status")
        self.spinner = Gtk.Spinner()
        self.status = Gtk.Label(label=T("ready"), xalign=0)
        self.status.set_ellipsize(3)
        st.pack_start(self.spinner, False, False, 0)
        st.pack_start(self.status, True, True, 0)
        root.pack_start(Gtk.Separator(), False, False, 0)
        root.pack_start(st, False, False, 0)

        self.window.add(root)
        self.window.show_all()
        if page:
            self.stack.set_visible_child_name(page)
        self.search.grab_focus()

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
        cmd += f"; echo; read -r -p {shlex.quote(h.T('press_enter'))} _"
        term = next((t for t in ("x-terminal-emulator", "konsole", "gnome-terminal", "xfce4-terminal", "xterm")
                     if h.has(t)), None)
        if not term:
            return h.ui.msg(T("failed"))
        env = dict(os.environ, HELPER_LANG=h.LANG)
        argv = [term, "--", "sh", "-c", cmd] if term == "gnome-terminal" else [term, "-e", "sh", "-c", cmd]
        import subprocess
        subprocess.Popen(argv, env=env, start_new_session=True)
        self.set_status(T("in_terminal"), False)

    def run_action(self, aid, args, free=False):
        if self.busy:
            return
        if aid and h.ACTIONS[aid]["term"]:
            return self.in_terminal(args if free else [h.ACTIONS[aid]["names"][0], *args])
        self.busy = True
        self.set_status(T("act_" + aid) if aid else T("busy"), True)

        def work():
            try:
                if free:
                    if not h.dispatch(args):
                        h.ui.msg(h.T("unknown", q=" ".join(args)))
                else:
                    h.ACTIONS[aid]["fn"](args)
            except Exception:
                h.ui.msg(T("error") + "\n\n" + traceback.format_exc(limit=3))
            finally:
                GLib.idle_add(self.done)
        threading.Thread(target=work, daemon=True).start()

    def done(self):
        self.busy = False
        self.set_status(T("ready"), False)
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
    app = App()
    h.ui = GtkUI(app)
    Gtk.main()
