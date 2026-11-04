import os
import re
import subprocess
import threading
import time
from dzsl.core.config import load_json, load_cfg, mod_subscribed, is_steam_running, FAVS_FILE, RECENT_FILE
from dzsl.runtime import is_flatpak, open_external_uri
from dzsl.services.dayz import same_major

def transient_window(widget):
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    w = widget
    while w:
        if isinstance(w, Gtk.Window):
            return w
        w = w.get_parent()
    app = Gtk.Application.get_default()
    if app:
        return app.get_active_window()
    return None


def clear_box(box):
    c = box.get_first_child()
    while c:
        n = c.get_next_sibling()
        box.remove(c)
        c = n


def server_key(server):
    ip = server.get("ip") or server.get("endpoint", {}).get("ip")
    port = server.get("port") or server.get("gamePort") or server.get("gameport") or server.get("endpoint", {}).get("port")
    return ip, port

def recent_map():
    out = {}
    for entry in load_json(RECENT_FILE):
        ip, port = server_key(entry)
        if ip:
            out[(ip, port)] = entry.get("joined_at")
    return out

def format_played(ts):
    if not ts:
        return ""
    try:
        delta = max(0, time.time() - float(ts))
    except (TypeError, ValueError):
        return ""
    if delta < 600:
        return "just now"
    if delta < 3600:
        return f"{int(delta // 600) * 10} min ago"
    if delta < 86400:
        h = int(delta / 3600)
        return f"{h} hour{'s' if h != 1 else ''} ago"
    if delta < 7 * 86400:
        days = int(delta / 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"
    weeks = int(delta / (7 * 86400))
    return f"{weeks} week{'s' if weeks != 1 else ''} ago"

def format_server_time(server):
    t = server.get("time")
    if not t:
        return "—"
    accel = server.get("timeAcceleration")
    suffix = f" ({accel})" if accel else ""
    return f"{t}{suffix}"

def server_tags(server):
    tags = []
    mods = server.get("mods") or []
    if mods:
        tags.append(f"{len(mods)} mods")
    ver = server.get("version", "")
    if ver:
        tags.append(f"v{ver.split('.')[0]}.{ver.split('.')[1]}" if "." in ver else f"v{ver}")
    if server.get("firstPersonOnly") or server.get("firstperson"):
        tags.append("1PP")
    if not server.get("battlEye", server.get("battleye", True)):
        tags.append("No BE")
    return tags

def mod_count(server):
    mods = server.get("mods")
    if mods:
        return len(filter_server_mods(mods))
    if server.get("modded"):
        return None
    return 0

def format_mod_count(server):
    count = mod_count(server)
    return "?" if count is None else str(count)

def server_version_mismatch(server, local_version):
    ver = server.get("version") or ""
    return bool(local_version and ver) and not same_major(ver, local_version)

def format_server_subtitle(server):
    ip = server.get("ip") or server.get("endpoint", {}).get("ip", "?")
    port = server.get("port") or server.get("gamePort") or server.get("endpoint", {}).get("port", 2302)
    return f"{ip}:{port}"

_MAP_NAMES = {
    "chernarusplus": "Chernarus",
    "chernarusplusgloom": "Chernarus Gloom",
    "chernarus2035": "Chernarus 2035",
    "chernarus": "Chernarus",
    "namalsk": "Namalsk",
    "nasdara": "Nasdara",
    "enoch": "Livonia",
    "livonia": "Livonia",
    "deerisle": "Deer Isle",
    "takistan": "Takistan",
    "takistanplus": "Takistan",
    "esseker": "Esseker",
    "banov": "Banov",
    "banovfrost": "Banov Frost",
    "sakhal": "Sakhal",
    "bitterroot": "Bitterroot",
    "pripyat": "Pripyat",
    "nhchernobyl": "NH Chernobyl",
    "alteria": "Alteria",
    "deadfall": "Deadfall",
    "exclusionzone": "Exclusion Zone",
    "exclusionzoneplus": "Exclusion Zone+",
    "lux": "Lux",
    "hashima": "Hashima",
    "chiemsee": "Chiemsee",
    "pnw": "PNW",
    "greencounty": "Green County",
    "melkart": "Melkart",
    "melkart_v2": "Melkart V2",
    "eternal": "Eternal",
    "novikostok": "Novikostok",
    "siberia": "Siberia",
    "nyheim": "Nyheim",
    "raman": "Raman",
    "thezone": "The Zone",
    "avalon": "Avalon",
    "rostow": "Rostow",
    "sahrani": "Sahrani",
    "anastara": "Anastara",
    "yiprit": "Yiprit",
    "stuartisland": "Stuart Island",
    "arsteinen": "Arsteinen",
    "arsteinen_snow": "Arsteinen Snow",
    "swansisland": "Swans Island",
    "barrington": "Barrington",
    "valning": "Valning",
    "eden": "Eden",
    "channel": "Channel",
    "onforin": "Onforin",
    "newyork": "New York",
    "sanfranciscobayarea": "San Francisco Bay",
    "bearisland": "Bear Island",
    "newisland": "New Island",
    "sarov": "Sarov",
    "iceshaft": "Ice Shaft",
    "badg_nyheim": "Badg Nyheim",
    "fenix_emptiness": "Fenix Emptiness",
    "nachtigallmap": "Nachtigall",
}

def map_display_name(m):
    raw = (m or "?").strip()
    if not raw or raw == "?":
        return "?"
    key = raw.lower().replace(" ", "").replace("_", "")
    if key in _MAP_NAMES:
        return _MAP_NAMES[key]
    for token, name in sorted(_MAP_NAMES.items(), key=lambda x: -len(x[0])):
        if token in key:
            return name
    cleaned = raw.replace("_", " ").replace("-", " ")
    return cleaned.title()

def normalize_map_name(m):
    return map_display_name(m)

MAP_HEADER_OFFICIAL = "__header_official__"
MAP_HEADER_COMMUNITY = "__header_community__"

OFFICIAL_MAP_IDS = {
    "chernarusplus",
    "chernarus",
    "enoch",
    "livonia",
    "sakhal",
    "nasdara",
}

def _map_key(raw):
    return (raw or "").strip().lower().replace(" ", "").replace("_", "")

# Servers spell one map several ways ("nasdara", "Nasdara", "{Nasdara}"); group them.
def map_id(raw):
    return re.sub(r"[\W_]+", "", (raw or "").lower())

def is_official_map(map_id):
    return _map_key(map_id) in OFFICIAL_MAP_IDS

def is_map_filter_active(map_id):
    return bool(map_id) and not str(map_id).startswith("__header_")

def is_map_header_label(label):
    return (label or "").startswith("──")

SORT_OPTIONS = [
    ("players_desc", "Players (high → low)"),
    ("players_asc", "Players (low → high)"),
    ("name_asc", "Name (A → Z)"),
    ("name_desc", "Name (Z → A)"),
    ("map_asc", "Map (A → Z)"),
    ("ping_asc", "Ping (best first)"),
    ("ping_desc", "Ping (worst first)"),
    ("time_asc", "In-game time"),
    ("played_desc", "Recently played"),
    ("version_desc", "Version (newest)"),
    ("mods_desc", "Mods (most first)"),
    ("mods_asc", "Mods (fewest first)"),
]

def parse_sort_mode(mode):
    modes = {
        "players_desc": ("players", True),
        "players_asc": ("players", False),
        "name_asc": ("name", False),
        "name_desc": ("name", True),
        "map_asc": ("map", False),
        "ping_asc": ("ping", False),
        "ping_desc": ("ping", True),
        "time_asc": ("time", False),
        "played_desc": ("played", True),
        "version_desc": ("version", True),
        "mods_desc": ("mods", True),
        "mods_asc": ("mods", False),
    }
    return modes.get(mode, ("players", True))

def sort_mode_for_key(key, reverse):
    for mode, (sort_key, sort_rev) in {
        m: parse_sort_mode(m) for m, _ in SORT_OPTIONS
    }.items():
        if sort_key == key and sort_rev == reverse:
            return mode
    return "players_desc"

def build_map_filter_options(servers):
    counts = {}
    for s in servers or []:
        mid = map_id(s.get("map"))
        if mid:
            counts[mid] = counts.get(mid, 0) + 1

    official = []
    community = []
    for mid, count in counts.items():
        opt = {"id": mid, "label": map_display_name(mid), "count": count}
        (official if is_official_map(mid) else community).append(opt)

    official.sort(key=lambda o: (-o["count"], o["label"].lower()))
    community.sort(key=lambda o: (-o["count"], o["label"].lower()))
    return official, community

def build_map_dropdown(official, community):
    labels = ["Any"]
    ids = [""]
    if official:
        labels.append("── Official maps ──")
        ids.append(MAP_HEADER_OFFICIAL)
        for o in official:
            labels.append(f"{o['label']} ({o['count']:,})")
            ids.append(o["id"])
    if community:
        labels.append("── Community maps ──")
        ids.append(MAP_HEADER_COMMUNITY)
        for o in community:
            labels.append(f"{o['label']} ({o['count']:,})")
            ids.append(o["id"])
    return labels, ids

def mod_ids_from_server(server):
    ids = []
    seen = set()
    for m in filter_server_mods(server.get("mods") or []):
        mid = str(m.get("steamWorkshopId") or m.get("id") or "").strip()
        if mid.isdigit() and mid not in seen:
            seen.add(mid)
            ids.append(mid)
    return ids

_fav_mod_cache = {}


def favorite_mod_usage(exclude=None, refresh=False):
    from dzsl.services.a2s import A2SError, query_mods
    query_ports = {}
    if refresh:
        from dzsl.ui.servers import _filter_state
        query_ports = {server_key(s): s.get("queryPort") for s in _filter_state.get("servers") or []}
    usage = {}
    unknown = []
    for fav in load_json(FAVS_FILE):
        key = server_key(fav)
        if exclude and key == exclude:
            continue
        mods = fav.get("mods") or _fav_mod_cache.get(key)
        qport = fav.get("queryPort") or query_ports.get(key)
        if refresh and not mods and qport:
            try:
                mods = query_mods(key[0], qport, timeout=2)
                _fav_mod_cache[key] = mods
            except (A2SError, OSError, ValueError):
                pass
        if mods is None or (not mods and fav.get("modded")):
            unknown.append(fav.get("name") or key[0])
            continue
        for mid in mod_ids_from_server({"mods": mods}):
            usage.setdefault(mid, []).append(fav.get("name") or key[0])
    return usage, unknown


def favorite_mod_ids(exclude=None, refresh=False):
    return set(favorite_mod_usage(exclude, refresh)[0])

def subscribed_mod_ids_from_server(server, cfg=None):
    cfg = cfg or load_cfg()
    return [mid for mid in mod_ids_from_server(server) if mod_subscribed(cfg, mid)]

def forward_steam_uri(uri):
    if not isinstance(uri, str) or not uri.startswith("steam://") or len(uri) > 2048:
        return False
    if any(char in uri for char in ("\r", "\n", "\0")):
        return False
    if is_flatpak():
        return open_external_uri(uri)
    remote = os.path.expanduser(
        "~/.steam/root/ubuntu12_32/steam-runtime/amd64/usr/bin/steam-runtime-steam-remote"
    )
    handlers = []
    handlers.append(["steam", uri])
    steam_bin = os.path.expanduser("~/.steam/root/ubuntu12_32/steam")
    if os.path.isfile(steam_bin):
        handlers.append([steam_bin, uri])
    if os.path.isfile(remote):
        handlers.append([remote, uri])
    handlers.append(["flatpak", "run", "--branch=stable", "--arch=x86_64", "--command=steam", "com.valvesoftware.Steam", uri])
    for cmd in handlers:
        if not cmd:
            continue
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"[DZSL] steam uri -> {' '.join(cmd[:1])}: {uri}", flush=True)
            return True
        except OSError:
            continue
    return False

def unsubscribe_mod_ids(mod_ids, cfg=None):
    import shutil
    import sys
    from dzsl.core.config import workshop_dirs, load_cfg
    ids = list(dict.fromkeys(
        str(mid).strip() for mid in mod_ids if str(mid).strip().isdigit()
    ))
    if not ids:
        return [], "No valid Workshop mod IDs were provided."
    try:
        result = subprocess.run(
            [sys.executable, "-m", "dzsl.steam.api", "unsubscribe", *ids],
            capture_output=True,
            text=True,
            timeout=max(30, len(ids) * 2),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], str(exc)
    if result.returncode != 0:
        error = (result.stderr or result.stdout or "Steam rejected the unsubscribe request").strip()
        return [], error.splitlines()[-1]

    dirs = workshop_dirs(cfg or load_cfg())
    for mid in ids:
        for wd in dirs:
            path = os.path.join(wd, mid)
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
    return ids, ""

def prompt_unsubscribe_server_mods(parent, server, set_status=None):
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw, GLib

    cfg = load_cfg()
    all_ids = mod_ids_from_server(server)
    if not all_ids:
        if set_status:
            set_status("No workshop mods listed for this server.")
        return

    ids = subscribed_mod_ids_from_server(server, cfg)
    if not ids:
        if set_status:
            set_status("You are not subscribed to any of this server's mods.")
        return

    keep = favorite_mod_ids(exclude=server_key(server))
    kept = [mid for mid in ids if mid in keep]
    ids = [mid for mid in ids if mid not in keep]
    if not ids:
        if set_status:
            set_status(f"Nothing to remove: your favourite servers use all {len(kept)} of this server's mods.")
        return

    name = server.get("name", "This server")
    steam_up = is_steam_running()

    win = transient_window(parent)
    if not win:
        if set_status:
            set_status("Could not open dialog — window not ready.")
        return

    d = Adw.MessageDialog(transient_for=win)
    d.set_heading("Unsubscribe server mods?")
    body = f"Unsubscribe from {len(ids)} subscribed workshop mod(s) for:\n{name}"
    if kept:
        body += f"\n\nKeeping {len(kept)} mod(s) that your favourite servers also use."
    if steam_up:
        body += "\n\nRequires Steam to be running and logged in."
    else:
        body += "\n\nSteam is not running — start Steam first, then try again."
    d.set_body(body)
    d.add_response("cancel", "Cancel")
    if steam_up:
        d.add_response("unsub", "Unsubscribe")
        d.set_response_appearance("unsub", Adw.ResponseAppearance.DESTRUCTIVE)
    d.set_default_response("cancel")
    d.set_close_response("cancel")

    def on_response(dialog, response):
        dialog.destroy()
        if response != "unsub":
            return
        if not is_steam_running():
            if set_status:
                set_status("Steam is not running — start Steam and try again.")
            return
        if set_status:
            set_status(f"Unsubscribing from {len(ids)} mod(s)…")

        from dzsl.lifecycle import cancel_active_downloads
        app = win.get_application()
        if app:
            cancel_active_downloads(app)

        def work():
            # Favourites saved without a mod list get asked now, so their mods stay too.
            safe_ids = [mid for mid in ids if mid not in favorite_mod_ids(server_key(server), refresh=True)]
            if not safe_ids:
                GLib.idle_add(set_status or (lambda _m: None), "Nothing removed: your favourite servers use these mods.")
                return
            removed, error = unsubscribe_mod_ids(safe_ids, cfg)
            if set_status:
                if error:
                    GLib.idle_add(set_status, f"Steam unsubscribe failed: {error}")
                else:
                    GLib.idle_add(set_status, f"Unsubscribed from {len(removed)} mod(s) for {name}")

        threading.Thread(target=work, daemon=True).start()

    d.connect("response", on_response)
    d.present()

def filter_server_mods(mods):
    out = []
    for m in mods or []:
        name = (m.get("name") or "").strip()
        mid = m.get("steamWorkshopId") or m.get("id")
        low = name.lower()
        if low in ("battleeye on", "battleeye off", "battleye on", "battleye off"):
            continue
        if not name and not mid:
            continue
        out.append(m)
    return out
