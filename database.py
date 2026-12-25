from __future__ import annotations

import hashlib
import json
import math
import uuid
from typing import Any

import requests

from config import FIREBASE_DB_URL, secret

RECORD_KEY = "Grup Adı"
_ILLEGAL_KEY_CHARS = '.$#[]/'


def safe_key(key: str) -> str:
    cleaned = "".join(
        " " if (char in _ILLEGAL_KEY_CHARS or ord(char) < 32) else char
        for char in str(key)
    )
    return " ".join(cleaned.split()) or "alan"


def _json_safe(value: Any):
    """Firebase JSON yükünü güvenli, sonlu ve serileştirilebilir hâle getirir."""
    if isinstance(value, dict):
        return {safe_key(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    # Beklenmeyen nesneleri sessizce bozuk JSON'a dönüştürme.
    raise TypeError(f"Firebase JSON için desteklenmeyen veri türü: {type(value).__name__}")


def _http_error(response: requests.Response) -> str:
    try:
        body = response.json()
        detail = body.get("error", body) if isinstance(body, dict) else body
    except ValueError:
        detail = response.text[:200]
    hint = (
        " (Firebase kuralları bu yola yazmaya izin vermiyor olabilir)"
        if response.status_code in (401, 403)
        else ""
    )
    return f"Firebase HTTP {response.status_code}: {detail}{hint}"


def _db_url() -> str:
    url = secret("FIREBASE_DB_URL", FIREBASE_DB_URL).rstrip("/")
    if not url:
        raise RuntimeError("Firebase Realtime Database URL tanımlı değil.")
    return url


def _get(path: str, id_token: str | None, timeout: float):
    if not path.startswith("/"):
        path = "/" + path
    params = {"auth": id_token} if id_token else None
    return requests.get(_db_url() + path, params=params, timeout=timeout)


def fetch_group_data(
    group_id: str,
    uid: str | None = None,
    id_token: str | None = None,
    timeout: float = 4.0,
    allow_legacy_shared: bool = False,
):
    """ESP32'nin mevcut canlı EKG paketini Firebase'den okur."""
    if not id_token:
        return None, "Firebase kullanıcı oturumu gerekli", False

    path = "/devices/ESP32_01/live.json"
    try:
        response = _get(path, id_token, timeout)
        if response.status_code in (401, 403):
            return None, "Yetki hatası: Firebase okuma izni veya oturum kontrol edilmeli", False
        if response.status_code != 200:
            return None, f"Firebase HTTP {response.status_code}", False

        try:
            data = response.json()
        except ValueError:
            return None, "Firebase geçerli JSON döndürmedi", False

        if not isinstance(data, dict):
            return None, "ESP32 veri paketi beklenen biçimde değil", False
        if "samples" not in data:
            return None, "ESP32 henüz EKG örneği göndermedi", False
        return data, "Firebase bağlantısı aktif", True

    except requests.RequestException as exc:
        return None, f"Firebase bağlantı hatası: {type(exc).__name__}", False


def fetch_group_packets(
    group_id: str,
    uid: str | None = None,
    id_token: str | None = None,
    after_seq: int | float | None = None,
    timeout: float = 5.0,
    max_packets: int = 200,
    allow_legacy_shared: bool = False,
):
    """ESP32'nin son canlı EKG paketini alır ve tekrarları filtreler."""
    packet, status, live = fetch_group_data(
        group_id=group_id,
        uid=uid,
        id_token=id_token,
        timeout=timeout,
        allow_legacy_shared=allow_legacy_shared,
    )
    if not live or not packet:
        return [], status, False

    seq = packet.get("seq")
    if after_seq is not None and seq is not None:
        try:
            if float(seq) <= float(after_seq):
                return [], "Yeni EKG paketi bekleniyor", True
        except (TypeError, ValueError):
            pass

    return [packet], status, True


def extract_latest_packet(data):
    if not isinstance(data, dict):
        return None
    if "samples" in data:
        return data
    for key in ("son_veri", "live", "paket", "current"):
        value = data.get(key)
        if isinstance(value, dict) and "samples" in value:
            return value

    packets = [
        (str(key), value)
        for key, value in data.items()
        if isinstance(value, dict) and "samples" in value
    ]
    if not packets:
        return None

    def sort_key(item):
        packet = item[1]
        try:
            return float(packet.get("timestamp", packet.get("seq", 0))), item[0]
        except (TypeError, ValueError):
            return 0.0, item[0]

    return sorted(packets, key=sort_key)[-1][1]


def migrate_record(rec: dict) -> dict:
    """Eski kayıt anahtarlarını yeni Grup Adı alanına taşır."""
    if not isinstance(rec, dict):
        return {}
    migrated = dict(rec)
    if "Grup / Kişi" in migrated and RECORD_KEY not in migrated:
        migrated[RECORD_KEY] = migrated.pop("Grup / Kişi")
    if "Denek" in migrated and RECORD_KEY not in migrated:
        value = str(migrated.pop("Denek"))
        migrated[RECORD_KEY] = "Grup " + value[6:] if value.startswith("Denek ") else value
    return migrated


def _record_identifier(record: dict) -> str:
    """Firebase alt anahtarı olarak kullanılabilecek kalıcı kayıt kimliği."""
    current = str(record.get("Kayıt ID") or "").strip()
    if current and all(char not in current for char in _ILLEGAL_KEY_CHARS) and not any(ord(c) < 32 for c in current):
        return current
    identifier = uuid.uuid4().hex
    record["Kayıt ID"] = identifier
    return identifier


def _request_json(method: str, path: str, uid: str, id_token: str, payload=None):
    if not uid or not id_token:
        raise ValueError("Kullanıcı kimliği veya Firebase oturumu doğrulanamadı.")
    url = f"{_db_url()}/users/{uid}/{path.lstrip('/')}"
    try:
        response = requests.request(
            method,
            url,
            params={"auth": id_token},
            json=payload,
            timeout=20,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Firebase'e ulaşılamadı ({type(exc).__name__}).") from exc
    if not response.ok:
        raise RuntimeError(_http_error(response))
    try:
        return response.json()
    except ValueError:
        return None


def save_subject_record(uid: str, record: dict, id_token: str):
    """Tek EKG kaydını UID altında kendi kalıcı kimliğiyle yazar.

    Aynı kaydın tekrar gönderilmesi yeni kayıt oluşturmaz; yalnızca aynı
    kayıt kimliğini günceller. Böylece her ölçüm bütün arşivi PUT etmez.
    """
    if not isinstance(record, dict):
        raise TypeError("Ölçüm kaydı sözlük biçiminde olmalıdır.")
    record_id = _record_identifier(record)
    payload = _json_safe(record)
    return _request_json(
        "PUT",
        f"subject_records/{record_id}.json",
        uid,
        id_token,
        payload,
    )


def save_subject_records(uid: str, records: list[dict], id_token: str):
    """Arşivi silmeden birleştirir; boş liste yalnızca açık sıfırlamada siler.

    Firebase PATCH mevcut kayıt anahtarlarını korur. Bu nedenle başka bir
    sekmede eklenen ölçüm, eski bir oturumun eşitlemesiyle ezilmez.
    """
    if not uid or not id_token:
        raise ValueError("Kullanıcı kimliği doğrulanamadı.")
    if not isinstance(records, list):
        raise TypeError("Ölçüm kayıtları liste biçiminde olmalıdır.")

    if not records:
        return _request_json("DELETE", "subject_records.json", uid, id_token)

    payload = {}
    for row in records:
        if not isinstance(row, dict):
            continue
        record_id = _record_identifier(row)
        payload[record_id] = _json_safe(row)

    if not payload:
        return None

    return _request_json("PATCH", "subject_records.json", uid, id_token, payload)


def load_subject_records(uid: str, id_token: str):
    """Yalnızca oturum açmış kullanıcının kendi ölçüm arşivini yükler."""
    if not uid or not id_token:
        raise ValueError("Geçmiş raporları yüklemek için doğrulanmış kullanıcı oturumu gerekli.")
    try:
        response = _get(f"/users/{uid}/subject_records.json", id_token, 15)
    except requests.RequestException as exc:
        raise RuntimeError(f"Firebase geçmiş kayıtlarına ulaşılamadı ({type(exc).__name__}).") from exc

    if response.status_code != 200:
        raise RuntimeError(_http_error(response))
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("Firebase geçmiş kayıtları geçerli JSON biçiminde değil.") from exc

    if data is None:
        return []

    if isinstance(data, dict):
        # Firebase alt anahtarı mevcut kayıt için kanonik kimliktir. Eski
        # sayısal dizilerde de anahtar korunur; eşitleme eski satırı kopyalamaz.
        rows = []
        for key, value in data.items():
            if not isinstance(value, dict):
                continue
            row = migrate_record(value)
            safe_database_key = (
                bool(str(key))
                and not any(char in str(key) for char in _ILLEGAL_KEY_CHARS)
                and not any(ord(char) < 32 for char in str(key))
            )
            if safe_database_key:
                row["Kayıt ID"] = str(key)
            elif not row.get("Kayıt ID"):
                canonical = json.dumps(row, ensure_ascii=False, sort_keys=True, default=str)
                row["Kayıt ID"] = hashlib.sha256(
                    f"{uid}|{key}|{canonical}".encode("utf-8")
                ).hexdigest()[:32]
            rows.append(row)
    elif isinstance(data, list):
        rows = []
        for index, value in enumerate(data):
            if not isinstance(value, dict):
                continue
            row = migrate_record(value)
            row["Kayıt ID"] = str(index)
            rows.append(row)
    else:
        raise RuntimeError("Firebase geçmiş kayıtları beklenen liste/nesne biçiminde değil.")

    # Aynı kimlik birden fazla yerde bulunuyorsa en son görünen sürümü koru.
    deduplicated = {}
    for index, row in enumerate(rows):
        rid = str(row.get("Kayıt ID") or f"legacy-{index}")
        deduplicated[rid] = row

    result = list(deduplicated.values())
    result.sort(
        key=lambda row: (
            str(row.get("Kayıt Zamanı") or ""),
            int(row.get("Sıra") or 0) if str(row.get("Sıra") or "0").isdigit() else 0,
        )
    )
    return result


def get_profile(uid: str, id_token: str) -> dict:
    if not uid or not id_token:
        return {}
    try:
        response = _get(f"/users/{uid}/profile.json", id_token, 6)
        if response.status_code != 200:
            return {}
        data = response.json()
        return data if isinstance(data, dict) else {}
    except (requests.RequestException, ValueError):
        return {}


def update_profile(uid: str, id_token: str, fields: dict) -> None:
    if not uid or not id_token:
        raise ValueError("Profil güncellemesi için kullanıcı oturumu gerekli.")
    response = requests.patch(
        f"{_db_url()}/users/{uid}/profile.json",
        params={"auth": id_token},
        json=_json_safe(fields),
        timeout=8,
    )
    if not response.ok:
        raise RuntimeError(_http_error(response))

