from __future__ import annotations

import sys
import types
from unittest.mock import Mock, patch

# database imports config, whose only Streamlit dependency is st.secrets.
if "streamlit" not in sys.modules:
    streamlit_stub = types.ModuleType("streamlit")
    streamlit_stub.secrets = {}
    sys.modules["streamlit"] = streamlit_stub

import database


class Response:
    def __init__(self, payload=None, status_code=200, ok=True):
        self.payload = payload
        self.status_code = status_code
        self.ok = ok
        self.text = ""

    def json(self):
        return self.payload


def test_single_record_write_uses_record_id_subpath():
    record = {"Kayıt ID": "record-1", "BPM": 74.0, "EKG Örnekleri": [1.0, 2.0]}
    with patch.object(database, "_db_url", return_value="https://example.firebaseio.com"), \
         patch.object(database.requests, "request", return_value=Response()) as request:
        database.save_subject_record("uid-1", record, "token")
    args, kwargs = request.call_args
    assert args[0] == "PUT"
    assert args[1].endswith("/users/uid-1/subject_records/record-1.json")
    assert kwargs["json"]["EKG Örnekleri"] == [1.0, 2.0]


def test_bulk_sync_uses_patch_to_preserve_other_records():
    records = [{"Kayıt ID": "r1", "BPM": 72}, {"Kayıt ID": "r2", "BPM": 75}]
    with patch.object(database, "_db_url", return_value="https://example.firebaseio.com"), \
         patch.object(database.requests, "request", return_value=Response()) as request:
        database.save_subject_records("uid-1", records, "token")
    args, kwargs = request.call_args
    assert args[0] == "PATCH"
    assert args[1].endswith("/users/uid-1/subject_records.json")
    assert set(kwargs["json"]) == {"r1", "r2"}


def test_legacy_array_and_uuid_map_both_load():
    response = Response({"old-0": {"BPM": 71}, "r2": {"Kayıt ID": "r2", "BPM": 76}})
    with patch.object(database, "_get", return_value=response):
        records = database.load_subject_records("uid-1", "token")
    assert len(records) == 2
    assert {row["BPM"] for row in records} == {71, 76}
    assert all(row.get("Kayıt ID") for row in records)


def test_legacy_list_rows_keep_their_firebase_child_ids():
    response = Response([{"BPM": 72}, {"BPM": 78}])
    with patch.object(database, "_get", return_value=response):
        records = database.load_subject_records("uid-1", "token")
    assert [row["Kayıt ID"] for row in records] == ["0", "1"]


def test_legacy_numeric_keys_are_used_as_record_ids_for_safe_update():
    response = Response({"0": {"BPM": 72}, "1": {"BPM": 77}})
    with patch.object(database, "_get", return_value=response):
        records = database.load_subject_records("uid-1", "token")
    assert [row["Kayıt ID"] for row in records] == ["0", "1"]
    with patch.object(database, "_db_url", return_value="https://example.firebaseio.com"), \
         patch.object(database.requests, "request", return_value=Response()) as request:
        database.save_subject_records("uid-1", records, "token")
    assert set(request.call_args.kwargs["json"]) == {"0", "1"}
