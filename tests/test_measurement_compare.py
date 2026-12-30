import numpy as np

from sections.measurement_compare import (
    _record_emotion,
    _record_frequency,
    _signal,
    _signal_axis,
)


def test_record_frequency_prefers_self_report_frequency():
    row = {
        "Duyguya Göre Deneysel Frekans (Hz)": 528,
        "Önerilen Frekans (Hz)": 432,
    }
    assert _record_frequency(row) == 528


def test_record_frequency_falls_back_to_recommendation_and_rejects_invalid_values():
    assert _record_frequency({"Önerilen Frekans (Hz)": "396"}) == 396
    assert _record_frequency({"Duyguya Göre Deneysel Frekans (Hz)": -1}) is None
    assert _record_frequency({"Önerilen Frekans (Hz)": "not-a-number"}) is None


def test_record_emotion_keeps_category_and_participant_words():
    value = _record_emotion({
        "Duygu Kategorisi": "üzgün / yorgun",
        "Katılımcı Duygu Bildirimi": "Bugün biraz üzgün ve yorgunum",
    })
    assert value.startswith("üzgün / yorgun")
    assert "Bugün biraz üzgün ve yorgunum" in value


def test_signal_reads_saved_samples_and_sampling_rate():
    signal, fs = _signal({
        "EKG Örnekleri": [1, 2, float("nan"), 4],
        "EKG Örnekleme Hz": 50,
    })
    assert np.array_equal(signal, np.array([1.0, 2.0, 4.0]))
    assert fs == 50


def test_signal_handles_missing_or_malformed_samples():
    signal, fs = _signal({"EKG Örnekleri": ["bad", None], "EKG Örnekleme Hz": 0})
    assert signal.size == 0
    assert fs == 0


def test_signal_reads_firebase_numeric_dictionary_in_index_order():
    signal, fs = _signal({
        "EKG Örnekleri": {"2": 30, "0": 10, "1": 20},
        "Orijinal Örnekleme Hz": 100,
        "EKG Kayıt Stride": 2,
    })
    assert np.array_equal(signal, np.array([10.0, 20.0, 30.0]))
    assert fs == 50.0


def test_signal_reads_json_encoded_samples():
    signal, fs = _signal({
        "EKG Örnekleri": "[1, 2, 3, 4]",
        "EKG Örnekleme Hz": 100,
    })
    assert np.array_equal(signal, np.array([1.0, 2.0, 3.0, 4.0]))
    assert fs == 100.0


def test_signal_supports_alternate_sample_field_and_rate_names():
    signal, fs = _signal({
        "ecg_samples": [5, 6, 7],
        "sample_rate": 250,
    })
    assert np.array_equal(signal, np.array([5.0, 6.0, 7.0]))
    assert fs == 250.0



def test_signal_reads_nested_firebase_samples_and_sampling_rate_aliases():
    signal, fs = _signal({
        "ekg_samples": {
            "samples": {
                "2": {"value": "30"},
                "0": {"sample": "10"},
                "1": {"y": "20"},
            }
        },
        "sampling_rate": 100,
    })
    assert np.array_equal(signal, np.array([10.0, 20.0, 30.0]))
    assert fs == 100.0


def test_signal_derives_rate_from_saved_duration_when_rate_field_is_missing():
    signal, fs = _signal({
        "EKG Örnekleri": [1, 2, 3, 4, 5],
        "Kayıt Süresi (sn)": 0.04,
    })
    assert np.array_equal(signal, np.array([1.0, 2.0, 3.0, 4.0, 5.0]))
    assert fs == 100.0


def test_signal_axis_uses_sample_index_when_rate_is_unknown():
    signal, fs = _signal({"EKG Örnekleri": [10, 20, 30]})
    x_values, axis_title = _signal_axis(signal, fs)
    assert np.array_equal(x_values, np.array([0.0, 1.0, 2.0]))
    assert "örnek indeksi" in axis_title.lower()



def test_signal_parses_whitespace_delimited_samples():
    signal, fs = _signal({
        "EKG Örnekleri": "10 20 30 40",
        "EKG Örnekleme Hz": 100,
    })
    assert np.array_equal(signal, np.array([10.0, 20.0, 30.0, 40.0]))
    assert fs == 100.0
