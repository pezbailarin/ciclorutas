"""Decode the fields used by Ciclorutas once per recent FIT identity.

Consumers treat returned dictionaries as read-only. Only one file of at most
30,000 messages is retained; larger files are decoded without retaining them.
Persistent SQLite caches remain unchanged.
"""
from pathlib import Path
from threading import Lock
from activity_xml import read_xml
from fitdecode import FitReader, FitDataMessage

_RECORD = frozenset('distance position_lat position_long enhanced_altitude altitude enhanced_speed speed timestamp temperature heart_rate cadence power'.split())
_SESSION = frozenset('start_time total_distance total_timer_time total_elapsed_time total_moving_time avg_speed enhanced_avg_speed max_speed enhanced_max_speed avg_heart_rate max_heart_rate avg_cadence max_cadence total_ascent total_descent total_calories avg_power max_power'.split())
_lock = Lock()
_cached_key = None
_cached_messages = ()


def read_fit_messages(path):
    global _cached_key, _cached_messages
    path = Path(path)
    with _lock:
        st = path.stat()
        key = (str(path), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if key == _cached_key:
            return _cached_messages
        if path.suffix.lower() != ".fit":
            result = read_xml(path)
            if len(result) <= 30000: _cached_key, _cached_messages = key, result
            return result
        messages = []
        with FitReader(str(path)) as reader:
            for message in reader:
                if not isinstance(message, FitDataMessage):
                    continue
                fields = _RECORD if message.name == 'record' else _SESSION if message.name == 'session' else None
                if fields is not None:
                    messages.append((message.name, {f.name: f.value for f in message.fields if f.name in fields}))
        result = tuple(messages)
        if len(result) <= 30_000:
            _cached_key, _cached_messages = key, result
        return result
