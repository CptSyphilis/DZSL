import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dzsl.core.uri import validate_host
from dzsl.http import RequestError, get_json
from dzsl.services.a2s import A2SError, query_info, query_mods


def measure_ping(ip, timeout=1.5):
    if not ip:
        return None
    try:
        ip = validate_host(ip)
        result = subprocess.run(
            ["ping", "-c", "1", "-W", str(max(1, int(timeout))), "--", ip],
            capture_output=True,
            text=True,
            timeout=timeout + 1,
        )
        if result.returncode != 0:
            return None
        match = re.search(r"time[=<]([\d.]+)\s*ms", result.stdout)
        if match:
            return int(float(match.group(1)))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return None


STEAM_ADDR_URL = "https://api.steampowered.com/ISteamApps/GetServersAtAddress/v1/"
STEAM_TTL = 30
_steam = {}
_steam_lock = threading.Lock()


def _steam_gameports(ip):
    with _steam_lock:
        hit = _steam.get(ip)
        if hit and time.monotonic() - hit[0] < STEAM_TTL:
            return hit[1]
    try:
        payload = get_json(STEAM_ADDR_URL, params={"addr": ip}, timeout=6)["response"]
    except (RequestError, ValueError, KeyError, TypeError):
        return None
    if not payload.get("success"):
        return None
    ports = {int(s.get("gameport") or 0) for s in payload.get("servers") or [] if s.get("appid") == 221100}
    with _steam_lock:
        _steam[ip] = (time.monotonic(), ports)
    return ports


def steam_registered(ip, game_port):
    ports = _steam_gameports(ip)
    if ports is None:
        return None
    return int(game_port or 0) in ports


LIVE_TTL = 300
_live = {}


def _live_key(server):
    return server_ip(server), str(server.get("gamePort") or server.get("port") or "")


def apply_live(servers):
    now = time.monotonic()
    for server in servers:
        hit = _live.get(_live_key(server))
        if hit and now - hit[0] < LIVE_TTL:
            server["players"], server["queue"] = hit[1], hit[2]


def server_ip(server):
    return server.get("ip") or server.get("endpoint", {}).get("ip")


def _ping_server(server, ip):
    qport = server.get("queryPort")
    if qport:
        info = None
        for _ in range(2):
            try:
                info = query_info(ip, qport, timeout=1.5)
                break
            except A2SError:
                continue
        if info is None:
            registered = steam_registered(ip, server.get("gamePort") or server.get("port"))
            server["no_response"] = registered is not True
            server["host_down"] = registered is False
            return measure_ping(ip)
        server["no_response"] = False
        server["host_down"] = False
        if server.get("modded") and not server.get("mods"):
            try:
                info["mods"] = query_mods(ip, qport, timeout=1.5)
            except A2SError:
                pass
        return info
    return measure_ping(ip)


def ping_servers(servers, max_workers=16, limit=80):
    targets = []
    seen = set()
    for server in servers:
        ip = server_ip(server)
        key = (ip, server.get("queryPort", 0))
        if not ip or key in seen:
            continue
        seen.add(key)
        server["_pinged"] = True
        targets.append((server, ip))
        if len(targets) >= limit:
            break

    if not targets:
        return

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_ping_server, server, ip): server for server, ip in targets}
        for future in as_completed(futures):
            server = futures[future]
            try:
                result = future.result()
            except Exception:
                result = None
            if isinstance(result, dict):
                server["ping"] = result["ping"]
                server["players"] = result["players"]
                server["queue"] = result.get("queue", 0)
                _live[_live_key(server)] = (time.monotonic(), server["players"], server["queue"])
                if result.get("mods"):
                    server["mods"] = result["mods"]
            else:
                server["ping"] = result
