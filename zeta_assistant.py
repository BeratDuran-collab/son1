"""Zeta: sesli komut arayüzü, komut yürütme ve sesli yanıt sistemi.

Akış:
1. Tarayıcı bileşeni konuşmayı metne dönüştürür.
2. process_event() gelen komutu işler.
3. zeta_nlu ile komutun amacı belirlenir.
4. execute() ilgili uygulama ayarını veya işlemi yürütür.
5. say() sesli yanıtı kuyruğa ekler.
6. render_player() yanıtı ElevenLabs ile oluşturulan ses olarak oynatır.

ElevenLabs API anahtarı ve Voice ID yalnızca sunucu tarafındaki
Streamlit Secrets veya ortam değişkenlerinden okunur.
Kullanıcı arayüzünden API anahtarı ya da Voice ID alınmaz.
"""

from __future__ import annotations

import base64
import json
import time
import uuid
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

import content
import team
import zeta_nlu

from config import secret
from recommendations import recommend, metric_speech
from voice_service import (
    synthesize_turkish,
    voice_config,
    transcribe_audio_base64,
)


# ------------------------------------------------------------------
# Dosya yolları
# ------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent

ANTHEM_FILE = ROOT / "assets" / "audio" / "tony_stark.mp3"

ZETA_COMPONENT_DIR = ROOT / "zeta_component"
ZETA_PLAYER_DIR = ROOT / "zeta_player"


# ------------------------------------------------------------------
# Genel yardımcılar
# ------------------------------------------------------------------

def _session_value(key: str, default=None):
    """Session State içinden güvenli değer okur."""
    return st.session_state.get(key, default)


def _ensure_cfg() -> dict:
    """Uygulama ayar sözlüğünü güvenli biçimde hazırlar."""

    cfg = st.session_state.get("cfg")

    if not isinstance(cfg, dict):
        cfg = {}

    defaults = {
        "test_mode": False,
        "auto_sync": False,
        "smooth": True,
        "page": "Analiz",
        "poll_interval": 3,
        "fs": 100,
        "stimulus": "Dinlenme (Baseline)",
        "group_id": "",
        "record_name": "",
    }

    for key, value in defaults.items():
        cfg.setdefault(key, value)

    st.session_state["cfg"] = cfg

    return cfg


def _error_text(exc: Exception, limit: int = 240) -> str:
    """Hata mesajını güvenli ve kısa biçimde hazırlar."""
    return f"{type(exc).__name__}: {str(exc)[:limit]}"


# ------------------------------------------------------------------
# Streamlit bileşen kaydı
# ------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def _registered_component(name: str, directory: str):
    """Bileşeni mutlak dizin yolu ile kaydeder."""

    folder = Path(directory).expanduser().resolve()
    entry = folder / "index.html"

    if not folder.is_dir():
        raise FileNotFoundError(
            f"{name} bileşen klasörü bulunamadı: {folder}"
        )

    if not entry.is_file():
        raise FileNotFoundError(
            f"{name} bileşeninin index.html dosyası bulunamadı: {entry}"
        )

    return declare_component(
        name,
        path=str(folder),
    )


def _get_component(name: str, directory: Path):
    """Bileşen kaydı başarısız olursa uygulamanın tamamını durdurmaz."""

    try:
        component = _registered_component(
            name,
            str(directory.resolve()),
        )

        st.session_state.pop(
            f"component_error_{name}",
            None,
        )

        return component

    except Exception as exc:
        st.session_state[f"component_error_{name}"] = (
            _error_text(exc)
        )

        return None


# ------------------------------------------------------------------
# Sabit yanıtlar
# ------------------------------------------------------------------

UNKNOWN_REPLY = (
    "Ne yapmak istediğinizi tam eşleştiremedim. "
    "İsteğinizi başka kelimelerle söyleyebilir veya yazabilirsiniz."
)

ACK = "Komut algılandı."

PHRASES = {
    "test_on": "Mevcut test sinyalini başlatıyorum.",
    "test_off": "Test sinyalini durduruyorum.",
    "sync_on": "Canlı akışı otomatik yenilemeye alıyorum.",
    "sync_off": "Otomatik yenilemeyi kapatıyorum.",
    "smooth_on": "Yumuşatmayı açıyorum.",
    "smooth_off": "Yumuşatmayı kapatıyorum.",
    "fetch_now": "Veriyi şimdi çekiyorum.",
    "help": content.ZETA_HELP,
    "greet": "Merhaba, sizi dinliyorum.",
}


# ------------------------------------------------------------------
# Konuşma kuyruğu
# ------------------------------------------------------------------

def say(
    text: str,
    tone_hz: int | None = None,
    kind: str = "speak",
) -> None:
    """Zeta'nın sesli yanıtını oturum kuyruğuna ekler."""

    text = str(text or "")

    st.session_state["zeta_say"] = {
        "id": uuid.uuid4().hex[:12],
        "text": text,
        "tone": tone_hz,
        "kind": kind,
        "payload": None,
    }

    st.session_state.pop(
        "zeta_voice_error",
        None,
    )

    if kind == "anthem":
        st.session_state["zeta_last_reply"] = (
            "♪ Ses kaydı çalınıyor"
        )

    elif kind == "speak":
        st.session_state["zeta_last_reply"] = text

        st.session_state["zeta_last_spoken"] = {
            "text": text,
            "tone": tone_hz,
        }

        history = st.session_state.setdefault(
            "zeta_history",
            [],
        )

        if not isinstance(history, list):
            history = []
            st.session_state["zeta_history"] = history

        history.append({
            "t": time.strftime("%H:%M:%S"),
            "heard": st.session_state.get("zeta_heard", ""),
            "reply": text,
        })

        del history[:-8]


@st.cache_resource(show_spinner=False)
def _anthem_b64() -> str:
    """Proje ses kaydını Base64 biçiminde döndürür."""

    if not ANTHEM_FILE.is_file():
        raise FileNotFoundError(
            f"Ses dosyası bulunamadı: {ANTHEM_FILE}"
        )

    return base64.b64encode(
        ANTHEM_FILE.read_bytes()
    ).decode("ascii")


def _player_payload(say_obj: dict) -> dict:
    """Ses oynatıcı bileşeni için ses ve metin verisini hazırlar."""

    audio_b64 = ""
    error = ""

    kind = say_obj.get("kind", "speak")
    text = str(say_obj.get("text", ""))

    if kind == "stop":
        return {
            "id": say_obj.get("id", uuid.uuid4().hex),
            "kind": "stop",
            "text": "",
            "audio": "",
            "error": "",
        }

    if kind == "anthem":
        try:
            audio_b64 = _anthem_b64()

        except Exception as exc:
            error = (
                "Ses dosyası okunamadı: "
                f"{type(exc).__name__}"
            )

    elif kind == "speak" and text:
        try:
            audio_bytes = synthesize_turkish(text)

            if not isinstance(audio_bytes, (bytes, bytearray)):
                raise TypeError(
                    "Ses servisi geçerli bir ses dosyası döndürmedi."
                )

            if not audio_bytes:
                raise ValueError(
                    "Ses servisi boş bir ses dosyası döndürdü."
                )

            audio_b64 = base64.b64encode(
                audio_bytes
            ).decode("ascii")

        except Exception as exc:
            error = _error_text(exc, 300)

    if error:
        st.session_state["zeta_voice_error"] = error

    return {
        "id": say_obj.get("id", uuid.uuid4().hex),
        "text": text,
        "audio": audio_b64,
        "tone": say_obj.get("tone"),
        "kind": kind,
        "error": error,
    }


def render_player() -> None:
    """Zeta'nın ses yanıtını oynatıcı bileşenine gönderir."""

    say_obj = st.session_state.get("zeta_say")
    payload = None

    if isinstance(say_obj, dict):
        if say_obj.get("payload") is None:
            say_obj["payload"] = _player_payload(say_obj)

        payload = say_obj["payload"]

    component = _get_component(
        "spektral_zeta_player",
        ZETA_PLAYER_DIR,
    )

    if component is not None:
        try:
            component(
                payload=payload,
                key="zeta_player",
            )
            return

        except Exception as exc:
            st.session_state[
                "component_error_spektral_zeta_player"
            ] = _error_text(exc, 200)

    # Oynatıcı bileşeni yüklenemezse temel ses oynatıcı yedeği.
    if payload and payload.get("audio"):
        try:
            audio_bytes = base64.b64decode(
                payload["audio"],
                validate=True,
            )

            st.audio(
                audio_bytes,
                format="audio/mpeg",
            )

        except (ValueError, base64.binascii.Error):
            st.caption(
                "Zeta ses çıktısı bu tarayıcıda oynatılamadı."
            )

    elif payload and payload.get("text"):
        st.caption(
            "Zeta yanıtı: " + str(payload["text"])
        )


# ------------------------------------------------------------------
# Zeta tarayıcı bileşeni
# ------------------------------------------------------------------

def _text_command_fallback(form_key: str):
    """Ses bileşeni kullanılamadığında yazılı komut alanını gösterir."""

    with st.form(
        form_key,
        clear_on_submit=True,
    ):
        command = st.text_input(
            "Zeta'ya komut verin",
            placeholder="Örn. canlı EKG verisini analiz et",
        )

        submitted = st.form_submit_button("Gönder")

    if submitted and command.strip():
        clean_command = command.strip()

        return {
            "type": "command",
            "command": clean_command,
            "alternatives": [clean_command],
            "heard": clean_command,
            "event_id": uuid.uuid4().hex,
        }

    return None


def render_zeta(compact: bool):
    """Mikrofon ve animasyon bileşenini oluşturur."""

    local_stt_enabled = (
        str(secret("ZETA_LOCAL_STT", "false")).lower()
        in ("1", "true", "yes", "on")
    )

    component = _get_component(
        "spektral_zeta",
        ZETA_COMPONENT_DIR,
    )

    if component is None:
        st.info(
            "Zeta sesli arayüzü bu ortamda başlatılamadı. "
            "Metin komutları kullanılabilir."
        )

        return _text_command_fallback(
            "zeta_component_fallback"
        )

    try:
        event = component(
            key="zeta_component",
            default=None,
            compact=bool(compact),
            local_stt_enabled=local_stt_enabled,
        )

        return event if isinstance(event, dict) else None

    except Exception as exc:
        st.session_state[
            "component_error_spektral_zeta"
        ] = _error_text(exc, 200)

        st.info(
            "Zeta sesli arayüzü bu oturumda yüklenemedi. "
            "Metin komutları kullanılabilir."
        )

        return _text_command_fallback(
            "zeta_component_runtime_fallback"
        )


# ------------------------------------------------------------------
# Gelen sesli veya yazılı komutları işleme
# ------------------------------------------------------------------

def process_event(event: dict | None) -> bool:
    """Tarayıcı metnini veya isteğe bağlı yerel ses kaydını işler."""

    if not isinstance(event, dict):
        return False

    event_type = event.get("type")

    if event_type not in ("command", "voice_audio"):
        return False

    event_id = str(
        event.get("event_id", "")
    ).strip()

    if not event_id:
        return False

    if event_id == st.session_state.get("zeta_last_event"):
        return False

    st.session_state["zeta_last_event"] = event_id

    if event_type == "voice_audio":
        try:
            transcript, note = transcribe_audio_base64(
                event.get("audio", ""),
                event.get("mime", "audio/webm"),
            )

        except Exception as exc:
            say(
                "Ses kaydı çözümlenirken bir hata oluştu. "
                "Lütfen tekrar deneyin."
            )
            st.session_state["zeta_voice_error"] = _error_text(exc)
            return True

        if transcript:
            st.session_state["zeta_heard"] = transcript

            run_command(
                [transcript],
                heard=transcript,
            )

        else:
            say(
                note
                or (
                    "Konuşma çözümlenemedi. "
                    "Lütfen tekrar deneyin veya yazıyla komut verin."
                )
            )

        return True

    raw_alternatives = event.get("alternatives") or [
        event.get("command", "")
    ]

    if not isinstance(raw_alternatives, list):
        raw_alternatives = [event.get("command", "")]

    alternatives = [
        item.strip()
        for item in raw_alternatives
        if isinstance(item, str) and item.strip()
    ]

    heard = str(
        event.get("heard")
        or (alternatives[0] if alternatives else "")
    ).strip()

    if not alternatives and heard:
        alternatives = [heard]

    if not alternatives:
        return False

    run_command(
        alternatives,
        heard=heard,
    )

    return True


def run_command(
    alternatives: list[str],
    heard: str = "",
) -> None:
    """Komut alternatiflerini değerlendirir ve uygun işlemi başlatır."""

    alternatives = [
        item.strip()
        for item in alternatives
        if isinstance(item, str) and item.strip()
    ]

    if not alternatives:
        say(UNKNOWN_REPLY)
        return

    st.session_state["zeta_heard"] = heard or alternatives[0]

    awaiting = st.session_state.get("zeta_confirm")

    intent = zeta_nlu.best_of(
        alternatives,
        awaiting_confirm=bool(awaiting),
    )

    if intent.name == "unknown":
        intent = _llm_fallback(alternatives[0]) or intent

    if awaiting and not intent.name.startswith("confirm_"):
        st.session_state.pop("zeta_confirm", None)
        awaiting = None

    voice_question = _is_natural_question(alternatives[0])

    if voice_question and (
        intent.name == "unknown"
        or intent.name in (
            "explain_frequencies",
            "explain_pipeline",
        )
    ):
        _answer_voice_question(alternatives[0])
        return

    execute(intent, awaiting)


def _is_natural_question(text: str) -> bool:
    """Doğal dildeki bilgi sorularını komut sınıflandırmasından ayırır."""

    from zeta_research import should_research

    clean = " ".join(str(text or "").split())

    if not clean:
        return False

    lower = clean.lower()

    if lower.startswith((
        "zeta",
        "başlat",
        "durdur",
        "kapat",
        "aç",
    )):
        return False

    return should_research(clean) or len(clean.split()) >= 6


def _answer_voice_question(question: str) -> None:
    """Sesli bilgi sorusunu Zeta'nın araştırma ve sohbet altyapısına iletir."""

    from zeta_context import (
        build_session_context,
        should_attach_context,
    )
    from zeta_knowledge import retrieve_project_knowledge
    from zeta_research import (
        search_sources,
        should_research,
    )
    from zeta_chat_service import stream_anthropic_reply

    history = st.session_state.get(
        "zeta_voice_messages",
        [],
    )

    if not isinstance(history, list):
        history = []

    history = [
        item
        for item in history[-8:]
        if isinstance(item, dict)
        and item.get("role") in ("user", "assistant")
    ]

    history.append({
        "role": "user",
        "content": str(question)[:3000],
    })

    # İlgisiz sesli sorulara katılımcı EKG/HRV verileri eklenmez.
    context = (
        build_session_context(st.session_state)
        if should_attach_context(question)
        else ""
    )

    try:
        project_notes = retrieve_project_knowledge(question)

        if project_notes:
            context += "\n\n" + str(project_notes)

    except Exception:
        pass

    sources = []
    research_note = ""

    if should_research(question):
        try:
            sources, research_note = search_sources(question)

        except Exception as exc:
            research_note = (
                "Canlı araştırma bu sefer tamamlanamadı "
                f"({type(exc).__name__})."
            )

    try:
        answer = "".join(
            stream_anthropic_reply(
                history,
                context=context,
                sources=sources,
            )
        ).strip()

    except Exception:
        answer = (
            "Zeta şu anda bu soruya yanıt oluşturamadı. "
            "Lütfen aynı soruyu Zeta Sohbet alanına yazın."
        )

    if not answer:
        answer = "Yanıt üretilemedi. Lütfen tekrar deneyin."

    history.append({
        "role": "assistant",
        "content": answer[:14000],
    })

    st.session_state["zeta_voice_messages"] = history[-10:]

    st.session_state["zeta_voice_qa"] = {
        "question": str(question)[:500],
        "answer": answer[:14000],
        "sources": (
            sources[:8]
            if isinstance(sources, list)
            else []
        ),
        "research_note": research_note,
    }

    # Uzun yanıtların ilk paragrafı seslendirilir.
    first_paragraph = (
        answer.split("\n\n", 1)[0]
        .replace("#", "")
        .strip()
    )

    if len(first_paragraph) > 420:
        speech = (
            first_paragraph[:417].rsplit(" ", 1)[0] + "…"
        )
    else:
        speech = first_paragraph

    say(
        speech
        or "Sorunuzun ayrıntılı yanıtını ekranda gösterdim."
    )


# ------------------------------------------------------------------
# Komut eylemleri
# ------------------------------------------------------------------

def _reply(action_phrase: str) -> None:
    say(f"{ACK} {action_phrase}")


def execute(
    intent: zeta_nlu.Intent,
    awaiting: dict | None = None,
) -> None:
    """Tanımlanmış Zeta komutlarını uygulama oturumunda yürütür."""

    cfg = _ensure_cfg()

    name = intent.name
    params = intent.params or {}

    if name == "unknown":
        say(UNKNOWN_REPLY)

    elif name in PHRASES and name not in ("help", "greet"):

        if name == "test_on":
            cfg["test_mode"] = True
            cfg["page"] = "Analiz"

            st.session_state["connection_status"] = (
                "Dahili test sinyali etkin"
            )

        elif name == "test_off":
            cfg["test_mode"] = False
            st.session_state["stream_buffer"] = []

            st.session_state["connection_status"] = (
                "Test sinyali durduruldu"
            )

        elif name == "sync_on":
            cfg["auto_sync"] = True

        elif name == "sync_off":
            cfg["auto_sync"] = False

        elif name == "smooth_on":
            cfg["smooth"] = True

        elif name == "smooth_off":
            cfg["smooth"] = False

        elif name == "fetch_now":
            cfg["page"] = "Analiz"
            st.session_state["do_fetch"] = True

        _reply(PHRASES[name])

    elif name == "test_toggle":
        cfg["test_mode"] = not cfg["test_mode"]
        cfg["page"] = "Analiz"

        if not cfg["test_mode"]:
            st.session_state["stream_buffer"] = []

        _reply(
            "Test sinyalini başlatıyorum."
            if cfg["test_mode"]
            else "Test sinyalini durduruyorum."
        )

    elif name == "help":
        _reply(content.ZETA_HELP)

    elif name == "greet":
        say(PHRASES["greet"])

    elif name == "navigate":
        page = params.get("page")

        if page not in zeta_nlu.PAGES:
            say("Bu sayfa adı tanınmadı.")
            return

        cfg["page"] = page
        _reply(f"{page} bölümünü açıyorum.")

    elif name == "set_poll":
        try:
            value = int(params["value"])
        except (KeyError, TypeError, ValueError):
            say("Yenileme aralığı geçersiz.")
            return

        if not 1 <= value <= 10:
            say("Yenileme aralığı 1 ile 10 saniye arasında olmalı.")
            return

        cfg["poll_interval"] = value

        _reply(
            f"Yenileme aralığını {value} saniye yapıyorum."
        )

    elif name == "set_fs":
        try:
            value = float(params["value"])
        except (KeyError, TypeError, ValueError):
            say("Örnekleme frekansı geçersiz.")
            return

        if not 20 <= value <= 2000:
            say("Örnekleme frekansı 20 ile 2000 hertz arasında olmalı.")
            return

        cfg["fs"] = value

        _reply(
            f"Örnekleme frekansını {int(value)} hertz yapıyorum."
        )

    elif name == "set_stimulus":
        value = params.get("value")

        if value not in zeta_nlu.STIMULI:
            say("Deney aşaması tanınmadı.")
            return

        cfg["stimulus"] = value
        cfg["page"] = "Analiz"

        _reply(
            f"Deney aşamasını {value} olarak ayarlıyorum."
        )

    elif name == "set_path":
        from ui_state import clean_group_id

        group_id = clean_group_id(
            params.get("value", "")
        )

        cfg["group_id"] = group_id

        _reply(
            f"ESP32 veri yolunu {group_id} olarak ayarlıyorum."
        )

    elif name == "set_name":
        value = str(params.get("value", "")).strip()

        if not value:
            say("Grup adı boş bırakılamaz.")
            return

        cfg["record_name"] = value
        cfg["page"] = "Analiz"

        _reply(
            f"Grup adını {value} olarak kaydediyorum."
        )

    elif name in (
        "analyze",
        "recommend",
        "metric",
        "finish",
        "play_tone",
    ):
        cfg["page"] = "Analiz"

        st.session_state["zeta_deferred"] = {
            "kind": name,
            **params,
        }

    elif name == "play_anthem":
        say("", kind="anthem")

    elif name == "explain_team":
        reply_text = (
            team.person_speech(params.get("text", ""))
            or team.team_speech()
        )

        say(f"{ACK} {reply_text}")

    elif name == "download_hint":
        cfg["page"] = "Akıllı EKG Geçmişi"

        _reply(
            "Raporlar bölümünü açıyorum. "
            "CSV raporunu indir düğmesi tablonun altında."
        )

    elif name == "reset_records":
        st.session_state["zeta_confirm"] = {
            "action": "reset_records",
        }

        say(
            "Tüm ölçüm kayıtları silinecek. "
            "Onaylıyor musunuz? Evet ya da hayır diyebilirsiniz."
        )

    elif name == "logout":
        st.session_state["zeta_confirm"] = {
            "action": "logout",
        }

        say(
            "Oturumu kapatacağım. "
            "Onaylıyor musunuz? Evet ya da hayır diyebilirsiniz."
        )

    elif name == "confirm_yes" and awaiting:
        st.session_state.pop("zeta_confirm", None)

        if awaiting.get("action") == "reset_records":
            st.session_state["zeta_persist_reset"] = True
            _reply("Tüm ölçüm kayıtlarını siliyorum.")

        elif awaiting.get("action") == "logout":
            st.session_state["zeta_do_logout"] = True
            _reply("Oturumu kapatıyorum.")

        else:
            say("Onaylanacak işlem bulunamadı.")

    elif name == "confirm_no":
        st.session_state.pop("zeta_confirm", None)
        say("Tamam, işlemi iptal ettim.")

    elif name == "repeat":
        last = st.session_state.get("zeta_last_spoken")

        if last:
            say(
                last.get("text", ""),
                last.get("tone"),
            )
        else:
            say("Henüz tekrar edecek bir şey söylemedim.")

    elif name == "stop_speaking":
        say("", kind="stop")

    elif name.startswith("explain_"):
        _explain(name, params)

    else:
        say(UNKNOWN_REPLY)


def _explain(name: str, params: dict) -> None:
    """Proje ve Zeta hakkındaki sabit açıklamaları seslendirir."""

    if name == "explain_self":
        say(f"{ACK} {content.ZETA_SELF}")

    elif name == "explain_site":
        say(f"{ACK} {content.ZETA_SITE}")

    elif name == "explain_both":
        say(f"{ACK} {content.ZETA_BOTH}")

    elif name == "explain_purpose":
        say(f"{ACK} {content.ZETA_PURPOSE}")

    elif name == "explain_run":
        say(f"{ACK} {content.ZETA_RUN}")

    elif name == "explain_pipeline":
        say(f"{ACK} {content.ZETA_PIPELINE}")

    elif name == "explain_frequencies":
        hz = params.get("hz")
        frequency = content.FREQ_BY_HZ.get(hz)

        if frequency:
            say(
                f"{ACK} {hz} hertz için: "
                f"{frequency['claim']} "
                f"Bilimsel durum: {frequency['science']} "
                f"Projedeki rolü: {frequency['role']}"
            )

        else:
            say(
                f"{ACK} {content.FREQUENCY_GENERAL}"
            )

            _ensure_cfg()["page"] = "Frekans Rehberi"


# ------------------------------------------------------------------
# Analiz sayfasından gelen ertelenmiş komutlar
# ------------------------------------------------------------------

def resolve_deferred(
    metrics: dict,
    finish_callback,
) -> None:
    """Analiz sonucu hazır olduğunda ertelenmiş komutu tamamlar."""

    deferred = st.session_state.pop(
        "zeta_deferred",
        None,
    )

    if not isinstance(deferred, dict):
        return

    kind = deferred.get("kind")
    valid = bool(metrics.get("is_valid"))

    recommendation = recommend(metrics)

    if kind == "analyze":
        if not valid:
            say(
                f"{ACK} Veriyi analiz ediyorum. "
                f"Ölçüm geçerli değil: {metrics.get('quality')}. "
                "Test sinyalini açabilir veya sensör verisini bekleyebilirsiniz."
            )

        else:
            if (
                metrics.get("hrv_valid")
                and metrics.get("rmssd_ms") is not None
            ):
                hrv = (
                    f" SDNN {metrics['sdnn_ms']:.0f}, "
                    f"RMSSD {metrics['rmssd_ms']:.0f} milisaniye."
                )

            else:
                hrv = (
                    " Kayıt süresi kısa olduğu için "
                    "değişkenlik değerleri raporlanmadı."
                )

            say(
                f"{ACK} Veriyi analiz ediyorum. "
                f"Kalp hızı dakikada {metrics['bpm']:.0f} atım."
                f"{hrv}"
            )

    elif kind == "metric":
        say(
            f"{ACK} "
            + metric_speech(
                metrics,
                deferred.get("which", "bpm"),
            )
        )

    elif kind == "recommend":
        if recommendation:
            spoken = recommendation.speech_part(
                deferred.get("part", "brief")
            )

        else:
            spoken = (
                "Geçerli bir ölçüm olmadığı için öneri üretemiyorum: "
                f"{metrics.get('quality')}."
            )

        say(f"{ACK} {spoken}")

    elif kind == "play_tone":
        hz = deferred.get("hz") or (
            recommendation.hz if recommendation else None
        )

        if hz:
            try:
                hz = int(hz)
            except (TypeError, ValueError):
                hz = None

        if hz and 1 <= hz <= 20000:
            say(
                f"{ACK} {hz} hertz deneysel tonu "
                "düşük ses seviyesinde çalıyorum. "
                "Rahatsızlık hissederseniz durdurun.",
                tone_hz=hz,
            )

        else:
            say(
                f"{ACK} Önce geçerli bir ölçüm gerekli; "
                "sonra size uygun frekansı çalabilirim."
            )

    elif kind == "finish":
        try:
            result = finish_callback()

            if isinstance(result, tuple) and len(result) >= 2:
                ok, message = result[0], result[1]
                say(f"{ACK} {message}")

            else:
                say(f"{ACK} İşlem tamamlandı.")

        except Exception as exc:
            say(
                "İşlem tamamlanamadı. "
                f"Hata türü: {type(exc).__name__}."
            )


# ------------------------------------------------------------------
# Yazılı komut ve durum arayüzü
# ------------------------------------------------------------------

def render_status_ui() -> None:
    """Zeta'nın komut geçmişini, yanıtlarını ve ses durumunu gösterir."""

    heard = st.session_state.get("zeta_heard")
    reply = st.session_state.get("zeta_last_reply")

    if heard:
        st.caption(f"Duyulan: “{heard}”")

    if reply:
        st.info(reply)

    voice_qa = st.session_state.get("zeta_voice_qa")

    if (
        isinstance(voice_qa, dict)
        and voice_qa.get("answer")
    ):
        with st.expander(
            "Zeta'nın sesli soruya verdiği ayrıntılı yanıt",
            expanded=True,
        ):
            st.markdown(
                str(voice_qa.get("answer", ""))
            )

            sources = voice_qa.get("sources", [])

            if isinstance(sources, list):
                for index, source in enumerate(
                    sources[:8],
                    1,
                ):
                    if not isinstance(source, dict):
                        continue

                    url = str(source.get("url", ""))

                    if url.startswith(("https://", "http://")):
                        title = str(
                            source.get("title") or "Kaynak"
                        )

                        st.markdown(
                            f"[{index}] [{title}]({url})"
                        )

                        st.caption(
                            "Yayın tarihi: "
                            f"{source.get('published') or 'belirtilmemiş'}"
                        )

            if voice_qa.get("research_note"):
                st.caption(
                    str(voice_qa["research_note"])
                )

    if st.session_state.get("zeta_confirm"):
        st.warning(
            "Zeta onay bekliyor: “evet” veya “hayır” deyin."
        )

    voice_error = st.session_state.get("zeta_voice_error")

    if voice_error:
        st.warning(
            "ElevenLabs ses üretimi başarısız oldu. "
            "Sunucu ses ayarlarını kontrol edin."
        )

        st.caption(str(voice_error))

    with st.expander("Zeta · komut ve ses durumu"):
        with st.form(
            "zeta_text_form",
            clear_on_submit=True,
        ):
            command = st.text_input(
                "Komut",
                placeholder=(
                    "Örn. mevcut test sinyali modunu aktifleştir"
                ),
            )

            submitted = st.form_submit_button(
                "Komutu çalıştır"
            )

        if submitted and command.strip():
            run_command(
                [command.strip()],
                heard=command.strip(),
            )

            st.rerun()

        # Kullanıcıdan API Key veya Voice ID istenmez.
        # Bu bilgiler yalnızca sunucu tarafındaki Secrets'tan okunur.
        try:
            voice_status = voice_config()

            has_key = bool(
                voice_status.get("has_key")
            )

            has_voice_id = bool(
                voice_status.get("has_voice_id")
            )

            model = str(
                voice_status.get("model") or "varsayılan"
            )

            st.write(
                "**ElevenLabs:** "
                f"{'✔ API anahtarı tanımlı' if has_key else '✘ API anahtarı bulunamadı'}"
                " · "
                f"{'✔ Ses kimliği tanımlı' if has_voice_id else '✘ Ses kimliği bulunamadı'}"
                f" · Model `{model}`"
            )

        except Exception as exc:
            st.caption(
                "Ses yapılandırması okunamadı: "
                f"{type(exc).__name__}"
            )

        if st.button(
            "Ses testi yap",
            key="zeta_voice_test",
        ):
            st.session_state.pop(
                "zeta_voice_error",
                None,
            )

            say(
                "Merhaba, ben Zeta. Ses sistemim çalışıyor."
            )

            st.rerun()

        history = st.session_state.get(
            "zeta_history",
            [],
        )

        if isinstance(history, list):
            for item in reversed(history):
                if not isinstance(item, dict):
                    continue

                st.caption(
                    f"{item.get('t', '')} · "
                    f"“{item.get('heard', '')}” → "
                    f"{str(item.get('reply', ''))[:140]}"
                )


# ------------------------------------------------------------------
# İsteğe bağlı LLM komut sınıflandırma yedeği
# ------------------------------------------------------------------

_LLM_SYSTEM = (
    "Sen Türkçe bir uygulama komutu yorumlayıcısısın. "
    "Kullanıcının doğal cümlesindeki niyeti aşağıdaki güvenli "
    "eylem kümesine eşle. Yalnızca tek JSON nesnesi üret; "
    "başka metin ekleme. "
    'Şema: {"intent":string,"params":object}. '
    "Niyetler: test_on, test_off, sync_on, sync_off, "
    "smooth_on, smooth_off, fetch_now, analyze, recommend, "
    "metric, finish, help, explain_self, explain_site, "
    "explain_both, explain_purpose, explain_run, "
    "explain_pipeline, explain_frequencies, navigate, "
    "set_poll, set_fs, set_stimulus, set_path, set_name, unknown. "
    "navigate params.page yalnızca: Analiz, Akıllı EKG Geçmişi, "
    "Ölçüm Karşılaştırma, Duygu–EKG İlişki Haritası, Frekans Laboratuvarı, "
    "Dosyadan EKG Analizi, Donanım & Ön İşleme, Frekans Rehberi, "
    "Proje & Bilimsel Notlar, Görsel Uyaran Deneyi, Zeta Sohbet. "
    "set_poll params.value 1-10 tam sayı; "
    "set_fs params.value 20-2000 sayı. "
    "set_stimulus params.value yalnızca: Dinlenme (Baseline), "
    "Aşama — Sakin Doğa, Aşama — Odak / Görev, "
    "Aşama — Yüksek Tempo. "
    "set_path ve set_name için value kısa metin olmalı. "
    "metric params.which yalnızca bpm, sdnn, rmssd. "
    "recommend params.part brief, full, breathing veya tips olabilir. "
    "Veri silme veya oturum kapatma gibi yıkıcı istekleri "
    "sınıflandırma; unknown döndür. "
    "Bilgi sorularını komut sanma. Emin değilsen unknown döndür."
)


_ALLOWED = {
    "test_on",
    "test_off",
    "sync_on",
    "sync_off",
    "smooth_on",
    "smooth_off",
    "fetch_now",
    "analyze",
    "recommend",
    "metric",
    "finish",
    "help",
    "explain_self",
    "explain_site",
    "explain_both",
    "explain_purpose",
    "explain_run",
    "explain_pipeline",
    "explain_frequencies",
    "navigate",
    "set_poll",
    "set_fs",
    "set_stimulus",
    "set_path",
    "set_name",
}


def _validate_llm_intent(data: dict, heard: str):
    """Modelden dönen komut ve parametreleri doğrular."""

    name = data.get("intent")

    params = (
        data.get("params")
        if isinstance(data.get("params"), dict)
        else {}
    )

    if name not in _ALLOWED:
        return None

    clean = {}

    if name == "navigate":
        page = params.get("page")

        if page not in zeta_nlu.PAGES:
            return None

        clean["page"] = page

    elif name == "set_poll":
        try:
            value = int(params.get("value"))
        except (TypeError, ValueError):
            return None

        if not 1 <= value <= 10:
            return None

        clean["value"] = value

    elif name == "set_fs":
        try:
            value = float(params.get("value"))
        except (TypeError, ValueError):
            return None

        if not 20 <= value <= 2000:
            return None

        clean["value"] = value

    elif name == "set_stimulus":
        value = params.get("value")

        if value not in zeta_nlu.STIMULI:
            return None

        clean["value"] = value

    elif name in ("set_path", "set_name"):
        value = str(
            params.get("value", "")
        ).strip()

        if (
            not value
            or len(value) > 48
            or any(ord(char) < 32 for char in value)
        ):
            return None

        clean["value"] = value

    elif name == "metric":
        which = str(
            params.get("which", "bpm")
        ).lower()

        if which not in ("bpm", "sdnn", "rmssd"):
            return None

        clean["which"] = which

    elif name == "recommend":
        part = str(
            params.get("part", "brief")
        ).lower()

        if part not in (
            "brief",
            "full",
            "breathing",
            "tips",
        ):
            return None

        clean["part"] = part

    return zeta_nlu.Intent(
        name,
        clean,
        0.62,
        heard,
    )


def _llm_fallback(text: str):
    """Kural tabanlı sınıflandırma başarısızsa doğrulanmış LLM yedeğini kullanır."""

    api_key = secret("ANTHROPIC_API_KEY")

    if not api_key or not text.strip():
        return None

    try:
        import requests

        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            timeout=(4, 9),
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": secret(
                    "ANTHROPIC_FAST_MODEL",
                    "claude-haiku-5-5",
                ),
                "max_tokens": 180,
                "system": _LLM_SYSTEM,
                "messages": [
                    {
                        "role": "user",
                        "content": text[:700],
                    }
                ],
            },
        )

        if not response.ok:
            return None

        response_data = response.json()

        raw = "".join(
            block.get("text", "")
            for block in response_data.get("content", [])
            if block.get("type") == "text"
        )

        left = raw.find("{")
        right = raw.rfind("}")

        if left < 0 or right <= left:
            return None

        data = json.loads(
            raw[left:right + 1]
        )

        if not isinstance(data, dict):
            return None

        return _validate_llm_intent(
            data,
            text,
        )

    except Exception:
        return None
