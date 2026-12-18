from __future__ import annotations
import requests
from config import FIREBASE_DB_URL, secret

RECORD_KEY = "Grup Adı"
_ILLEGAL_KEY_CHARS = '.$#[]/'   # Firebase anahtarlarında yasak karakterler: bunlar kaydın reddedilmesine yol açar


def safe_key(key: str) -> str:
    cleaned = "".join(" " if (c in _ILLEGAL_KEY_CHARS or ord(c) < 32) else c for c in str(key))
    return " ".join(cleaned.split()) or "alan"


def _json_safe(value):
    """Firebase'e gitmeden önce: anahtarlar temizlenir, numpy/NaN değerleri JSON uyumlu hâle getirilir."""
    if isinstance(value, dict):
        return {safe_key(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and value != value:
        return None
    return value


def _http_error(response: requests.Response) -> str:
    try:
        body = response.json()
        detail = body.get("error", body) if isinstance(body, dict) else body
    except ValueError:
        detail = response.text[:200]
    hint = " (Firebase kuralları bu yola yazmaya izin vermiyor olabilir)" if response.status_code in (401, 403) else ""
    return f"Firebase HTTP {response.status_code}: {detail}{hint}"


def _db_url() -> str:
    return secret("FIREBASE_DB_URL", FIREBASE_DB_URL).rstrip("/")


def _get(path: str, id_token: str | None, timeout: float):
    params = {"auth": id_token} if id_token else None
    return requests.get(_db_url() + path, params=params, timeout=timeout)


def fetch_group_data(
    group_id: str,
    uid: str | None = None,
    id_token: str | None = None,
    timeout: float = 4.0,
    allow_legacy_shared: bool = False
):
    """ESP32'nin canlı EKG paketini Firebase'den okur."""

    if not id_token:
        return None, "Firebase kullanıcı oturumu gerekli", False

    path = "/devices/ESP32_01/live.json"

    try:
        response = _get(path, id_token, timeout)

        if response.status_code in (401, 403):
            return None, "Yetki hatası: Firebase okuma izni veya oturum kontrol edilmeli", False

        if response.status_code != 200:
            return None, f"Firebase HTTP {response.status_code}", False

        data = response.json()

        if not isinstance(data, dict):
            return None, "ESP32 veri paketi beklenen biçimde değil", False

        if "samples" not in data:
            return None, "ESP32 henüz EKG örneği göndermedi", False

        return data, "Firebase bağlantısı aktif", True

    except (requests.RequestException, ValueError) as exc:
        return None, f"Firebase bağlantı hatası: {type(exc).__name__}", False


def fetch_group_packets(
    group_id: str,
    uid: str | None = None,
    id_token: str | None = None,
    after_seq: int | float | None = None,
    timeout: float = 5.0,
    max_packets: int = 200,
    allow_legacy_shared: bool = False
):
    """ESP32'nin son canlı EKG paketini alır ve tekrarları filtreler."""

    packet, status, live = fetch_group_data(
        group_id=group_id,
        uid=uid,
        id_token=id_token,
        timeout=timeout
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
    packets = [(str(k), v) for k, v in data.items() if isinstance(v, dict) and "samples" in v]
    if not packets:
        return None

    def sort_key(item):
        packet = item[1]
        try:
            return (float(packet.get("timestamp", packet.get("seq", 0))), item[0])
        except (TypeError, ValueError):
            return (0.0, item[0])
    return sorted(packets, key=sort_key)[-1][1]


def migrate_record(rec: dict) -> dict:
    """Eski 'Denek N' kayıtlarını 'Grup N' adlandırmasına taşır."""
    if not isinstance(rec, dict):
        return {}
    rec = dict(rec)
    if "Grup / Kişi" in rec and RECORD_KEY not in rec:      # önceki sürümün (Firebase'e yazılamayan) anahtarı
        rec[RECORD_KEY] = rec.pop("Grup / Kişi")
    if "Denek" in rec and RECORD_KEY not in rec:
        value = str(rec.pop("Denek"))
        rec[RECORD_KEY] = "Grup " + value[6:] if value.startswith("Denek ") else value
    return rec


def save_subject_records(uid: str, records: list[dict], id_token: str):
    if not uid or not id_token:
        raise ValueError("Kullanıcı kimliği doğrulanamadı.")
    try:
        response = requests.put(f"{_db_url()}/users/{uid}/subject_records.json", params={"auth": id_token},
                                json=_json_safe(records), timeout=10)
    except requests.RequestException as exc:
        raise RuntimeError(f"Firebase'e ulaşılamadı ({type(exc).__name__}).") from exc
    if not response.ok:
        raise RuntimeError(_http_error(response))
    return response.json()


def load_subject_records(uid: str, id_token: str):
    if not uid or not id_token:
        raise ValueError("Geçmiş raporları yüklemek için doğrulanmış kullanıcı oturumu gerekli.")
    try:
        response = _get(f"/users/{uid}/subject_records.json", id_token, 8)
    except requests.RequestException as exc:
        raise RuntimeError(f"Firebase geçmiş kayıtlarına ulaşılamadı ({type(exc).__name__}).") from exc
    if response.status_code != 200:
        raise RuntimeError(_http_error(response))
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("Firebase geçmiş kayıtları geçerli JSON biçiminde değil.") from exc
    if data is None:  # Firebase boş kayıt alanını JSON null olarak döndürür.
        return []
    if isinstance(data, dict):  # Firebase sayısal dizinli kayıtları sözlük olarak döndürebilir.
        data = [v for _, v in sorted(data.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0)]
    if not isinstance(data, list):
        raise RuntimeError("Firebase geçmiş kayıtları beklenen liste biçiminde değil.")
    return [migrate_record(r) for r in data if isinstance(r, dict)]


def get_profile(uid: str, id_token: str) -> dict:
    try:
        response = _get(f"/users/{uid}/profile.json", id_token, 6)
        data = response.json() if response.status_code == 200 else {}
        return data if isinstance(data, dict) else {}
    except (requests.RequestException, ValueError):
        return {}


def update_profile(uid: str, id_token: str, fields: dict) -> None:
    response = requests.patch(f"{_db_url()}/users/{uid}/profile.json", params={"auth": id_token},
                              json=_json_safe(fields), timeout=8)
    if not response.ok:
        raise RuntimeError(_http_error(response))


def save_experiment_session(uid: str, session_id: str, record: dict, id_token: str):
    """Store one pseudonymized experiment session and its bounded raw signal under its owner."""
    if not uid or not id_token:
        raise ValueError("Deney oturumunu kaydetmek için doğrulanmış kullanıcı oturumu gerekli.")
    clean_id = safe_key(session_id)
    if not clean_id or clean_id == "alan":
        raise ValueError("Deney oturumu kimliği geçersiz.")
    try:
        response = requests.put(
            f"{_db_url()}/users/{uid}/experiment_sessions/{clean_id}.json",
            params={"auth": id_token}, json=_json_safe(record), timeout=15,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Deney oturumu Firebase'e kaydedilemedi ({type(exc).__name__}).") from exc
    if not response.ok:
        raise RuntimeError(_http_error(response))
    return response.json()


def load_experiment_sessions(uid: str, id_token: str):
    """Load the current user's experiment sessions; never reads another user's namespace."""
    if not uid or not id_token:
        raise ValueError("Deney geçmişi için doğrulanmış kullanıcı oturumu gerekli.")
    try:
        response = _get(f"/users/{uid}/experiment_sessions.json", id_token, 10)
    except requests.RequestException as exc:
        raise RuntimeError(f"Deney geçmişine ulaşılamadı ({type(exc).__name__}).") from exc
    if response.status_code != 200:
        raise RuntimeError(_http_error(response))
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("Deney geçmişi geçerli JSON değil.") from exc
    if data is None:
        return []
    if isinstance(data, dict):
        rows = list(data.values())
    elif isinstance(data, list):
        rows = data
    else:
        raise RuntimeError("Deney geçmişi beklenen kayıt biçiminde değil.")
    return [row for row in rows if isinstance(row, dict)] bunlar eski kodlar değiştirilecek yerleri değiştir ve tekrar yaz
