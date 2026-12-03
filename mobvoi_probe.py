"""Bounded Mobvoi listing; optional download is called only by the strict consumer."""
import json
import re
import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from urllib.parse import urlencode
from immich_config import NoRedirect

BASE = 'https://h.mobvoi.com'
MAX_RESPONSE = 2 * 1024 * 1024
PAGE_SIZES = (10, 5, 1)
MAX_PAGES = 100
MAX_SECONDS = 65
CYCLING = {"cycling", "outdoor cycling", "outdoorcycling", "road cycling", "biking", "bicycle", "bike", "ciclismo", "ciclismo al aire libre", "mountain biking", "gravel cycling"}
OTHER = {"running", "walking", "hiking", "swimming", "treadmill", "yoga", "strength", "rowing", "elliptical", "indoorcycling", "indoor cycling", "ciclismo indoor", "carrera", "caminar", "natación", "senderismo"}

def parse_instant(raw):
    try:
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            value = raw / 1000 if abs(raw) >= 1e11 else raw
            dt = datetime.fromtimestamp(value, timezone.utc)
        elif isinstance(raw, str):
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        else:
            return None
        if dt.tzinfo is not None and 2000 <= dt.year <= 2100:
            return dt
    except (ValueError, OverflowError, OSError):
        pass
    return None


def local_day(record, zone):
    for key in ("start_at", "startTime", "start_time"):
        dt = parse_instant(record.get(key))
        if dt is not None:
            return dt.astimezone(zone).date()
    return None


def sport_kind(record):
    code = record.get('motion_code')
    if type(code) in (str,int) and str(code) == '3': return 'cycling'
    if type(code) in (str,int) and str(code) in ('1','119'): return 'other'
    names = {record[k].strip().casefold() for k in ("motionTypeName", "sportName", "sport_name", "exerciseName", "motionType", "type", "newTypeObj") if isinstance(record.get(k), str) and record[k].strip()}
    # Generic record types do not override an explicit known sport label.
    cycling = names & CYCLING
    other = names & OTHER
    if cycling and not other: return "cycling"
    if other and not cycling: return "other"
    return "unknown"


def sport_label(value):
    # Only conventional, short sport labels; never arbitrary JSON or identifiers.
    if isinstance(value, str):
        value = value.strip().casefold()
        if value in CYCLING or value in OTHER:
            return value
    return None


class ProbeError(ValueError):
    def __init__(self, stage, code, message):
        self.stage, self.code = stage, code
        super().__init__(message)


def probe(body, opener=None, consume=None):
    token, account = body.get('token'), body.get('account')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9._~-]{16,256}', token):
        raise ProbeError('entrada', 'token_format', 'Formato del token no válido. Introduce solo el valor de ww_token.')
    if not isinstance(account, str) or not re.fullmatch(r'[0-9]{1,24}', account):
        raise ProbeError('entrada', 'account_format', 'Identificador de cuenta no válido.')
    zone = ZoneInfo(os.getenv('TZ', 'Europe/Madrid'))
    today = datetime.now(zone).date()
    try:
        start = date.fromisoformat(body.get('from') or (today-timedelta(days=29)).isoformat())
        end = date.fromisoformat(body.get('to') or today.isoformat())
        if end < start or (end-start).days > 3650: raise ValueError()
    except (TypeError, ValueError):
        raise ProbeError('entrada','dates','Intervalo de fechas no válido (máximo 10 años).') from None
    opener = opener or build_opener(NoRedirect())
    deadline = time.monotonic() + MAX_SECONDS

    def get(stage, path, params, session=None):
        cookie = 'ww_token=' + token
        if session:
            cookie += '; sessionId=' + session
        req = Request(BASE + path + '?' + urlencode(params), headers={
            'Accept':'application/json, text/plain, */*', 'Accept-Language':'es,es-ES;q=0.9,en;q=0.8', 'User-Agent':'python-requests/2.32.5', 'Cookie':cookie, 'Referer':BASE+'/pages/sports'})
        try:
            with opener.open(req, timeout=min(15, max(1, deadline-time.monotonic()))) as response:
                raw = response.read(MAX_RESPONSE + 1)
        except HTTPError as exc:
            code = exc.code
            exc.close()
            detail = 'Credenciales rechazadas o caducadas' if code in (401,403) else 'Respuesta HTTP inesperada de Mobvoi'
            raise ProbeError(stage, f'http_{code}', f'{detail} ({stage}, HTTP {code}).') from None
        except (URLError, OSError) as exc:
            reason = type(getattr(exc, 'reason', exc)).__name__
            raise ProbeError(stage, 'network_'+reason, f'No se pudo conectar con Mobvoi ({stage}, {reason}).') from None
        if len(raw) > MAX_RESPONSE:
            raise ProbeError(stage, 'size', f'Respuesta demasiado grande ({stage}).')
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise ProbeError(stage, 'invalid_json', f'Mobvoi no devolvió JSON válido ({stage}).') from None
        if not isinstance(result, dict):
            raise ProbeError(stage, 'invalid_shape', f'Respuesta no válida ({stage}).')
        return result

    auth = get('sesión', '/api/mobvoiAccount/account/info/token', {'token':token, 'origin':'health'})
    inner = auth.get('data') or {}
    if not isinstance(inner, dict):
        raise ProbeError('sesión', 'invalid_shape', 'Respuesta de sesión no válida.')
    session = inner.get('sessionId') or inner.get('session_id') or auth.get('sessionId') or inner.get('ww_token') or token
    if not isinstance(session, str) or not re.fullmatch(r'[A-Za-z0-9._~-]{1,512}', session):
        raise ProbeError('sesión', 'session_format', 'Formato de sesión devuelto por Mobvoi no válido.')
    path = '/api/sportWear3/data/accounts/'+account+'/records/page/motion'
    fields, unknown_fields, sport_codes, sport_metadata = {}, {}, {}, {}
    unit_checks = dict(valid_intervals=0, missing_intervals=0, distance_integer=0, distance_at_raw_threshold=0, motion_time_matches_seconds=0, motion_time_matches_milliseconds=0)
    counts = dict(records=0, cycling=0, other_sports=0, unknown_sport=0, outside_dates=0, unknown_date=0)
    activity_rows = []
    candidates = []
    pages = 0
    complete = False
    page = 1
    size_index = 0
    seen = set()
    def collect(target, record):
        for key, value in record.items():
            if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,79}', key) and not re.search(r'token|secret|password|cookie|session|account|email',key,re.I):
                target.setdefault(key,set()).add(type(value).__name__)
    while pages < MAX_PAGES and time.monotonic() < deadline:
        size = PAGE_SIZES[size_index]
        try:
            data = get('listado', path, {'pageNo':page,'pageSize':size,'sessionId':session,'motionType':''}, session)
        except ProbeError as exc:
            if exc.code != 'size' or size_index == len(PAGE_SIZES)-1: raise
            # Page size changes page offsets; restart and reset aggregates.
            size_index += 1
            page = 1
            seen.clear()
            activity_rows.clear()
            candidates.clear()
            fields.clear(); unknown_fields.clear(); sport_codes.clear(); sport_metadata.clear()
            unit_checks = dict.fromkeys(unit_checks, 0)
            counts = dict.fromkeys(counts, 0)
            continue
        inner = data.get('data') or data
        if not isinstance(inner, dict):
            raise ProbeError('listado','invalid_shape','Mobvoi no devolvió un listado reconocible.')
        records = next((inner[k] for k in ('list','records','motions') if k in inner), None)
        if not isinstance(records,list) or any(not isinstance(r,dict) for r in records):
            raise ProbeError('listado','invalid_shape','Mobvoi no devolvió un listado de actividades reconocible.')
        pages += 1
        if not records:
            complete = True
            break
        # Detect a server repeating the same page. Never return identifiers.
        ids = tuple(str(r.get('motionId') or r.get('motion_id') or r.get('id') or r.get('recordId') or '') for r in records)
        if all(ids):
            if ids in seen: break
            seen.add(ids)
        for record in records:
            counts['records'] += 1
            day = local_day(record, zone)
            if day is None:
                counts['unknown_date'] += 1
                collect(unknown_fields, record)
                continue
            if not start <= day <= end:
                counts['outside_dates'] += 1
                continue
            # Numeric sport codes are categorical metadata, not activity identifiers.
            code = record.get('motion_code', record.get('motionType'))
            if isinstance(code, (int,str)) and not isinstance(code,bool) and re.fullmatch(r'[0-9]{1,4}',str(code)):
                sport_codes[str(code)] = sport_codes.get(str(code),0)+1
            key = str(code) if isinstance(code, (int,str)) and not isinstance(code,bool) and re.fullmatch(r'[0-9]{1,4}',str(code)) else 'unknown'
            meta = sport_metadata.setdefault(key, {'count':0,'labels':{},'intervals':0,'distance_at_raw_threshold':0})
            meta['count'] += 1
            for name in ('type','newTypeObj','motionTypeName','sportName'):
                label = sport_label(record.get(name))
                if label:
                    labels = meta['labels'].setdefault(name,{})
                    labels[label] = labels.get(label,0)+1
            begin, finish = parse_instant(record.get('start_at')), parse_instant(record.get('end_at'))
            if begin and finish and finish > begin:
                unit_checks['valid_intervals'] += 1
                meta['intervals'] += 1
                elapsed = (finish-begin).total_seconds()
                moving = record.get('total_motion_time')
                if isinstance(moving,int) and not isinstance(moving,bool) and moving > 0:
                    if abs(moving-elapsed) <= max(2,elapsed*.05): unit_checks['motion_time_matches_seconds'] += 1
                    if abs(moving/1000-elapsed) <= max(2,elapsed*.05): unit_checks['motion_time_matches_milliseconds'] += 1
            else:
                unit_checks['missing_intervals'] += 1
            distance = record.get('total_distance')
            if isinstance(distance,int) and not isinstance(distance,bool) and distance >= 0:
                unit_checks['distance_integer'] += 1
                if distance >= 15000:
                    unit_checks['distance_at_raw_threshold'] += 1
                    meta['distance_at_raw_threshold'] += 1
            activity_rows.append({'start':begin.astimezone(zone).isoformat() if begin else None,
                                  'end':finish.astimezone(zone).isoformat() if finish else None,
                                  'sport_code':key,
                                  'confirmed_cycling':type(record.get('motion_code')) in (int,str) and str(record.get('motion_code'))=='3',
                                  'distance_raw':distance if isinstance(distance,int) and not isinstance(distance,bool) and distance>=0 else None,
                                  'motion_time_raw':record.get('total_motion_time') if type(record.get('total_motion_time')) is int else None})
            candidates.append((record.get('id') or record.get('motionId') or record.get('motion_id') or record.get('recordId'), activity_rows[-1]))
            kind = sport_kind(record)
            if kind == 'cycling':
                counts['cycling'] += 1
                collect(fields, record)
            elif kind == 'other': counts['other_sports'] += 1
            else:
                counts['unknown_sport'] += 1
                collect(unknown_fields, record)
        total = inner.get('total') or inner.get('totalCount')
        if isinstance(total,int) and not isinstance(total,bool) and counts['records'] >= total:
            complete = True
            break
        if len(records) < size:
            complete = True
            break
        page += 1
    outcome = {"downloads":0}
    if consume is not None:
        def download(remote_id):
            from limits import MAX_ACTIVITY_BYTES
            req = Request(BASE+'/api/sportWear3/data/accounts/'+account+'/records/motion/tcx/download?'+urlencode({'motionId':remote_id,'sessionId':session}), headers={'Cookie':'ww_token='+token+'; sessionId='+session,'Referer':BASE+'/pages/sports','Accept':'application/octet-stream, */*','Accept-Language':'es,es-ES;q=0.9,en;q=0.8','User-Agent':'python-requests/2.32.5'})
            try:
                with opener.open(req, timeout=30) as response:
                    raw = response.read(MAX_ACTIVITY_BYTES+1)
                if len(raw)>MAX_ACTIVITY_BYTES: raise ValueError()
                return raw
            except Exception:
                raise ProbeError('descarga','tcx','No se pudo descargar el TCX.') from None
        outcome = consume(account,candidates,download)
    return {**counts, 'pages':pages, 'complete':complete, 'page_size':PAGE_SIZES[size_index],
            'fields':{k:sorted(v) for k,v in sorted(fields.items())},
            'unclassified_fields':{k:sorted(v) for k,v in sorted(unknown_fields.items())},
            'sport_codes':sport_codes, 'sport_metadata':sport_metadata, 'unit_checks':unit_checks, **outcome, 'activity_rows':activity_rows}
