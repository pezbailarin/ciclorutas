# Adapted from onelap-fit-export, Copyright (c) 2026 renovy, MIT; see LICENSE-onelap.txt.
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
onelap-fit-export — Export your own OnelapFit / Geoid (Magene) rides as raw .FIT files.

Why this exists
---------------
Strava restricted its API to paid subscribers in 2026. If your bike computer
(Magene / Geoid, via the international "OnelapFit" app) uploads rides to
onelap.com, this tool pulls the original .FIT files straight from OnelapFit's
fitness backend so you can own, back up, or re-import them anywhere
(intervals.icu, Golden Cheetah, statistics-for-strava, a plain folder, ...).

It talks to the *international* backend (api-fitness.rfsvr.com), which is the
data plane for the onelap.com account. The Chinese edition (onelap.cn) is a
separate service and is not supported.

Scope & ethics
--------------
This accesses *your own* account and *your own* ride data with your own
credentials. It is an interoperability / personal-data-portability tool, not a
scraper. The request-signing key below was extracted from the app's public
BuildConfig purely to speak the protocol. Use at your own risk; respect
OnelapFit's Terms of Service.

Dependencies: none. Python 3.8+ standard library only.
Config: an INI file (see config.example.ini). Nothing is hard-coded to any user.
"""
import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

# --- Protocol constants (extracted from the OnelapFit app, needed to sign requests) ---
BASE = "https://api-fitness.rfsvr.com"
APIKEY = "6b14dcd729a8234487734f50c6335995"          # BuildConfig.ApiKey — URL signature key
APP_VERSION = "1.9.1"
PLATFORM_IOS = "43"                                    # android would be "44"
USER_AGENT = "wanlu/1.9.1 (iPhone; iOS 26.5.2; Scale/3.00)"

# --- Robustness knobs ---
HTTP_RETRIES = 3          # retry transient failures (5xx / 429 / network)
HTTP_BACKOFF = 2          # exponential backoff base in seconds: 1, 2, 4, ...

# A random per-run device id. The server does not validate it, so a throwaway
# value is fine — and it avoids baking one identity into every install.
DEVICE_ID = str(uuid.uuid4())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, 'Redirect not accepted', headers, fp)

_opener = urllib.request.build_opener(NoRedirect())


def log(msg):
    print("[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def _md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _nonce():
    return base64.b64encode(os.urandom(6)).decode()


def _open(req, timeout):
    """Open a request, retrying only transient errors (network / timeout / 5xx / 429).
    4xx (other than 429) raise immediately — retrying them is pointless."""
    last = None
    for i in range(HTTP_RETRIES):
        try:
            return _opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
        if i < HTTP_RETRIES - 1:
            wait = HTTP_BACKOFF ** i
            log("Transient Onelap request failure; retrying")
            time.sleep(wait)
    raise last


def _headers(path, query, uid="0", auth=None, ctype=None, region="1"):
    """Build the signed request headers.

    Signature = md5( "{path}?" + sorted "k=v&" of {nonce,timestamp,non-empty query}
                     + "key={APIKEY}" ). The request body is NOT part of the signature.
    """
    ts = int(time.time())
    nc = _nonce()
    m = {"nonce": nc, "timestamp": str(ts)}
    for k, v in (query or {}).items():
        if v not in (None, ""):
            m[k] = str(v)
    sign_str = path + "?" + "".join("%s=%s&" % (k, m[k]) for k in sorted(m)) + "key=" + APIKEY
    h = {
        "userid": str(uid), "language": "en", "app-language": "en",
        "user-agent": USER_AGENT,
        "version": APP_VERSION, "app-version": APP_VERSION,
        "nonce": nc, "sign": _md5(sign_str), "timestamp": str(ts),
        "platform": PLATFORM_IOS, "app-name": "onelapfit",
        "deviceid": DEVICE_ID,  # random per-run; not validated server-side
        "timezone": "UTC", "accept": "*/*", "onelap-region": str(region),
    }
    if auth:
        h["authorization"] = auth
    if ctype:
        h["content-type"] = ctype
    return h


def login(account, password):
    """Return (token, uid, region). Password is sent as md5 hex (the app's scheme).

    Accounts live on regional nodes (the login response carries a "region"
    field, e.g. 2 = EU). Subsequent requests must send a matching
    onelap-region header — with the wrong region the ride list endpoint
    returns 200 with an empty "days", as if the account had no rides."""
    body = json.dumps({"account": account, "password": _md5(password)}).encode()
    h = _headers("/api/v1/app/login", {}, ctype="application/json")
    req = urllib.request.Request(BASE + "/api/v1/app/login", data=body, headers=h, method="POST")
    with _open(req, timeout=30) as response:
        j = json.loads(response.read(4 * 1024 * 1024 + 1))
    if j.get("code") != 200:
        raise RuntimeError("Onelap login failed")
    d = j["data"]
    return d["token"], str(d["userinfo"]["uid"]), str(d.get("region", 1))


def list_activities(uid, token, start_time, region="1"):
    """List rides since start_time (unix). Returns [(fileKey, fileAddr), ...]."""
    now = int(time.time())
    fits = []

    def get_page(page):
        q = {"data_type": "all", "source": "all",
             "start_time": str(start_time), "end_time": str(now), "p": str(page)}
        h = _headers("/api/v1/app/record/riding/list", q, uid, token, region=region)
        url = BASE + "/api/v1/app/record/riding/list?" + urllib.parse.urlencode(q)
        with _open(urllib.request.Request(url, headers=h), timeout=30) as response:
            j = json.loads(response.read(4 * 1024 * 1024 + 1))
        if j.get("code") != 200:
            raise RuntimeError("Onelap listing failed")
        return j["data"]

    def collect(d):
        days = d.get("days")
        # The backend serializes an empty map as [] (JSON array), not {}.
        if not isinstance(days, dict):
            return
        for day in days.values():
            for a in day.get("info", []):
                fk, fa = a.get("fileKey"), a.get("fileAddr")
                if fk and fa:
                    fits.append((fk, fa))

    data = get_page(1)
    collect(data)
    pages = int(data.get("page_count", 1))
    if not 0 <= pages <= 10000: raise ValueError("Invalid page count")
    for p in range(2, pages + 1):
        collect(get_page(p))
    return fits


def download_fit(file_addr):
    """Download a .FIT via its presigned OSS URL, validating integrity.
    Checks the .FIT signature and the header-declared length (catches truncation)."""
    # The signed object URL comes from the authenticated service, not the browser.
    # Never forward account authorization headers to object storage.
    u = urllib.parse.urlsplit(file_addr)
    if u.scheme != 'https' or not u.hostname or u.username or u.password or u.port not in (None,443):
        raise ValueError('Invalid download URL')
    import socket, ipaddress
    if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)):
        raise ValueError('Invalid storage address')
    from limits import MAX_ACTIVITY_BYTES
    req = urllib.request.Request(file_addr, headers={"User-Agent": USER_AGENT})
    with _open(req, timeout=60) as response:
        content = response.read(MAX_ACTIVITY_BYTES+1)
    validate_fit(content)
    return content


def validate_fit(content):
    from limits import MAX_ACTIVITY_BYTES
    if not 14 <= len(content) <= MAX_ACTIVITY_BYTES or content[8:12] != b'.FIT' or content[0] not in (12,14):
        raise ValueError('Invalid FIT header')
    if len(content) != content[0] + int.from_bytes(content[4:8], 'little') + 2:
        raise ValueError('Invalid FIT length')
    # FIT CRC-16 (polynomial 0xA001, initial value zero).
    # Header with a valid CRC has remainder zero, so the complete file must too.
    crc = 0
    table = (0x0000,0xCC01,0xD801,0x1400,0xF001,0x3C00,0x2800,0xE401,0xA001,0x6C00,0x7800,0xB401,0x5000,0x9C01,0x8801,0x4400)
    for b in content:
        crc = (crc >> 4) ^ table[(crc ^ b) & 15]
        crc = (crc >> 4) ^ table[(crc ^ (b >> 4)) & 15]
    if crc: raise ValueError('Invalid FIT CRC')


def roadbook_gpx(uid, token, region, raw, *, save=False):
    """International roadbook protocol, per onelapfit-sync (MIT).
    Never retry a save: a lost response does not imply a failed creation.
    """
    if not 0 < len(raw) <= 20 * 1024 * 1024:
        raise ValueError('GPX supera el límite de OnelapFit (20 MiB)')
    path = '/api/v1/app/roadbook/gpx/' + ('save' if save else 'preview')
    req = urllib.request.Request(BASE + path, data=raw,
        headers=_headers(path, {}, uid, token, 'application/xml;charset=UTF-8', region), method='POST')
    with (_opener.open(req, timeout=30) if save else _open(req, timeout=30)) as response:
        body = response.read(8 * 1024 * 1024 + 1)
    if len(body) > 8 * 1024 * 1024:
        raise RuntimeError('Respuesta Onelap demasiado grande')
    result = json.loads(body)
    if not isinstance(result, dict) or result.get('code') != 200 or not isinstance(result.get('data'), dict):
        raise RuntimeError('OnelapFit no confirmó la operación')
    data = result['data']
    if not save:
        return data
    nid = data.get('nid')
    if type(nid) not in (int, str) or not str(nid).strip() or len(str(nid)) > 128 or str(nid) == '0':
        raise RuntimeError('OnelapFit no devolvió identificador')
    return str(nid)
