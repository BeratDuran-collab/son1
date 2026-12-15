"""Zeta: sesli komut arayüzü (tarayıcı bileşeni) + komut yürütme + sesli yanıt.

Akış: tarayıcı bileşeni konuşmayı yazıya çevirir -> `process_event` niyeti çözer (zeta_nlu) ->
`execute` arayüz ayarlarını (cfg) değiştirir -> `say` yanıtı kuyruğa alır -> `render_player` yanıtı
ElevenLabs sesi (olmazsa tarayıcı sesi) ile çalar.
"""
from __future__ import annotations
import base64, json, time, uuid
from pathlib import Path
import streamlit as st
from streamlit.components.v1 import declare_component

import content
import team
import zeta_nlu
from config import secret
from recommendations import recommend, metric_speech
from voice_service import synthesize_turkish, voice_config, transcribe_audio_base64

ROOT = Path(__file__).resolve().parent
ANTHEM_FILE = ROOT / "assets" / "audio" / "tony_stark.mp3"
ZETA_COMPONENT_DIR = ROOT / "zeta_component"
ZETA_PLAYER_DIR = ROOT / "zeta_player"

# Tek kanonik sesli asistan/motor modülü bu dosyadır. HTML klasörleri yalnızca UI bileşenidir.
@st.cache_resource(show_spinner=False)
def _registered_component(name: str, directory: str):
    """Register a local Streamlit component only when first used, with an absolute path.

    A registration failure must never abort importing the entire application. The caller
    falls back to native Streamlit controls and keeps the rest of the product available.
    """
    folder = Path(directory).expanduser().resolve()
    entry = folder / "index.html"
    if not folder.is_dir() or not entry.is_file():
        raise FileNotFoundError(f"{name} bileşeni için index.html bulunamadı: {folder}")
    return declare_component(name, path=str(folder))


def _get_component(name: str, directory: Path):
    try:
        return _registered_component(name, str(directory.resolve()))
    except Exception as exc:
        st.session_state[f"component_error_{name}"] = (
            f"{type(exc).__name__}: {str(exc)[:240]}"
        )
        return None

UNKNOWN_REPLY = "Ne yapmak istediğinizi tam eşleştiremedim. İsteğinizi başka kelimelerle söyleyebilir veya yazabilirsiniz."
ACK = "Komut algılandı."
PHRASES = {
    "test_on": "Mevcut test sinyalini başlatıyorum.", "test_off": "Test sinyalini durduruyorum.",
    "sync_on": "Canlı akışı otomatik yenilemeye alıyorum.", "sync_off": "Otomatik yenilemeyi kapatıyorum.",
    "smooth_on": "Yumuşatmayı açıyorum.", "smooth_off": "Yumuşatmayı kapatıyorum.",
    "fetch_now": "Veriyi şimdi çekiyorum.",
    "help": content.ZETA_HELP, "greet": "Merhaba, sizi dinliyorum.",
}


# ------------------------------------------------------------------ konuşma kuyruğu
def say(text: str, tone_hz: int | None = None, kind: str = "speak") -> None:
    st.session_state.zeta_say = {"id": uuid.uuid4().hex[:12], "text": text, "tone": tone_hz, "kind": kind, "payload": None}
    st.session_state.pop("zeta_voice_error", None)
    if kind == "anthem":
        st.session_state.zeta_last_reply = "♪ Ses kaydı çalınıyor"
    if kind == "speak":
        st.session_state.zeta_last_reply = text
        st.session_state.zeta_last_spoken = {"text": text, "tone": tone_hz}
        hist = st.session_state.setdefault("zeta_history", [])
        hist.append({"t": time.strftime("%H:%M:%S"), "heard": st.session_state.get("zeta_heard", ""), "reply": text})
        del hist[:-8]


@st.cache_resource(show_spinner=False)
def _anthem_b64() -> str:
    return base64.b64encode(ANTHEM_FILE.read_bytes()).decode()


def _player_payload(say_obj: dict) -> dict:
    """Ses dosyasını bir kez hazırlar; aynı Streamlit component iframe'i rerun'larda korunur."""
    audio_b64, error = "", ""
    kind = say_obj.get("kind", "speak")
    if kind == "stop":
        return {"id": say_obj["id"], "kind": "stop", "text": "", "audio": "", "error": ""}
    if kind == "anthem":
        try:
            audio_b64 = _anthem_b64()
        except OSError as exc:
            error = f"Ses dosyası okunamadı: {type(exc).__name__}"
    elif kind == "speak" and say_obj.get("text"):
        try:
            audio_b64 = base64.b64encode(synthesize_turkish(say_obj["text"])).decode()
        except Exception as exc:
            error = str(exc)
    if error:
        st.session_state.zeta_voice_error = error
    return {"id": say_obj["id"], "text": str(say_obj.get("text", "")), "audio": audio_b64,
            "tone": say_obj.get("tone"), "kind": kind, "error": error}


def render_player() -> None:
    """Kalıcı bileşen iframe'i her rerun'da aynı key ile günceller; çalan ses rerun sırasında kesilmez."""
    say_obj = st.session_state.get("zeta_say")
    payload = None
    if say_obj:
        if say_obj.get("payload") is None:
            say_obj["payload"] = _player_payload(say_obj)
        payload = say_obj["payload"]
    component = _get_component("spektral_zeta_player", ZETA_PLAYER_DIR)
    if component is not None:
        try:
            component(payload=payload, key="zeta_player")
            return
        except Exception as exc:
            st.session_state["component_error_spektral_zeta_player"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    if payload and payload.get("audio"):
        try:
            st.audio(base64.b64decode(payload["audio"], validate=True), format="audio/mpeg")
        except (ValueError, base64.binascii.Error):
            st.caption("Zeta ses çıktısı bu tarayıcıda oynatılamadı.")
    elif payload and payload.get("text"):
        st.caption("Zeta yanıtı: " + str(payload["text"]))


# ------------------------------------------------------------------ bileşen
def render_zeta(compact: bool):
    """Mikrofon/animasyon bileşenini çizer; yerel STT yalnızca açıkça etkinleştirilirse kullanılır."""
    local_stt_enabled = secret("ZETA_LOCAL_STT", "false").lower() in ("1", "true", "yes", "on")
    component = _get_component("spektral_zeta", ZETA_COMPONENT_DIR)
    if component is None:
        st.info("Zeta sesli arayüzü bu ortamda başlatılamadı. Metin komutları kullanılabilir.")
        with st.form("zeta_component_fallback", clear_on_submit=True):
            command = st.text_input("Zeta'ya komut verin", placeholder="Örn. canlı EKG verisini analiz et")
            submitted = st.form_submit_button("Gönder")
        if submitted and command.strip():
            return {"type": "command", "command": command.strip(),
                    "alternatives": [command.strip()], "heard": command.strip(),
                    "event_id": uuid.uuid4().hex}
        return None
    try:
        event = component(key="zeta_component", default=None, compact=bool(compact),
                          local_stt_enabled=local_stt_enabled)
        return event if isinstance(event, dict) else None
    except Exception as exc:
        st.session_state["component_error_spektral_zeta"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        st.info("Zeta sesli arayüzü bu oturumda yüklenemedi. Metin komutları kullanılabilir.")
        with st.form("zeta_component_runtime_fallback", clear_on_submit=True):
            command = st.text_input("Zeta'ya komut verin", placeholder="Örn. canlı EKG verisini analiz et")
            submitted = st.form_submit_button("Gönder")
        if submitted and command.strip():
            return {"type": "command", "command": command.strip(),
                    "alternatives": [command.strip()], "heard": command.strip(),
                    "event_id": uuid.uuid4().hex}
        return None


def process_event(event: dict | None) -> bool:
    """Tarayıcı metnini veya isteğe bağlı yerel Whisper kaydını işler."""
    if not isinstance(event, dict):
        return False
    event_type = event.get("type")
    if event_type not in ("command", "voice_audio"):
        return False
    eid = str(event.get("event_id", ""))
    if not eid or eid == st.session_state.get("zeta_last_event"):
        return False
    st.session_state.zeta_last_event = eid

    if event_type == "voice_audio":
        transcript, note = transcribe_audio_base64(event.get("audio", ""), event.get("mime", "audio/webm"))
        if transcript:
            st.session_state.zeta_heard = transcript
            run_command([transcript], heard=transcript)
        else:
            say(note or "Konuşma çözümlenemedi. Lütfen tekrar deneyin veya yazıyla komut verin.")
        return True

    alts = [a for a in (event.get("alternatives") or [event.get("command", "")]) if isinstance(a, str) and a.strip()]
    run_command(alts or [""], heard=str(event.get("heard") or (alts[0] if alts else "")))
    return True


def run_command(alternatives: list[str], heard: str = "") -> None:
    st.session_state.zeta_heard = heard
    awaiting = st.session_state.get("zeta_confirm")
    intent = zeta_nlu.best_of(alternatives, awaiting_confirm=bool(awaiting))
    if intent.name == "unknown":
        intent = _llm_fallback(alternatives[0]) or intent
    if awaiting and not intent.name.startswith("confirm_"):
        st.session_state.pop("zeta_confirm", None)      # başka bir komut: bekleyen onayı iptal et
        awaiting = None
    voice_question = _is_natural_question(alternatives[0])
    if voice_question and (intent.name == "unknown" or intent.name in ("explain_frequencies", "explain_pipeline")):
        _answer_voice_question(alternatives[0])
        return
    execute(intent, awaiting)


def _is_natural_question(text: str) -> bool:
    """Natural voice questions bypass the strict actuator classifier and reach Zeta chat."""
    from zeta_research import should_research
    clean = " ".join(str(text or "").split())
    return should_research(clean) or (len(clean.split()) >= 6 and not clean.lower().startswith(("zeta", "başlat", "durdur", "kapat", "aç")))


def _answer_voice_question(question: str) -> None:
    """Answer a spoken natural-language question with the same research/chat stack as Zeta chat."""
    from zeta_context import build_session_context, should_attach_context
    from zeta_knowledge import retrieve_project_knowledge
    from zeta_research import search_sources, should_research
    from zeta_chat_service import stream_anthropic_reply

    history = st.session_state.get("zeta_voice_messages", [])
    if not isinstance(history, list):
        history = []
    history = [m for m in history[-8:] if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    history.append({"role": "user", "content": str(question)[:3000]})
    # Do not attach participant-derived EKG/HRV values to unrelated voice questions.
    context = build_session_context(st.session_state) if should_attach_context(question) else ""
    try:
        project_notes = retrieve_project_knowledge(question)
        if project_notes:
            context += "\n\n" + project_notes
    except Exception:
        pass
    sources, research_note = [], ""
    if should_research(question):
        try:
            sources, research_note = search_sources(question)
        except Exception as exc:
            research_note = f"Canlı araştırma bu sefer tamamlanamadı ({type(exc).__name__})."
    try:
        answer = "".join(stream_anthropic_reply(history, context=context, sources=sources)).strip()
    except Exception:
        answer = "Zeta şu anda bu soruya yanıt oluşturamadı. Lütfen aynı soruyu Zeta Sohbet alanına yazın."
    if not answer:
        answer = "Yanıt üretilemedi. Lütfen tekrar deneyin."
    history.append({"role": "assistant", "content": answer[:14000]})
    st.session_state.zeta_voice_messages = history[-10:]
    st.session_state.zeta_voice_qa = {"question": str(question)[:500], "answer": answer[:14000],
                                      "sources": sources[:8] if isinstance(sources, list) else [],
                                      "research_note": research_note}
    # Voice response is a concise spoken lead; the complete explanation remains visible in the UI.
    first_paragraph = answer.split("\n\n", 1)[0].replace("#", "").strip()
    speech = first_paragraph if len(first_paragraph) <= 420 else first_paragraph[:417].rsplit(" ", 1)[0] + "…"
    say(speech or "Sorunuzun ayrıntılı yanıtını ekranda gösterdim.")


# ------------------------------------------------------------------ eylemler
def _reply(action_phrase: str) -> None:
    say(f"{ACK} {action_phrase}")


def execute(intent: zeta_nlu.Intent, awaiting: dict | None = None) -> None:
    cfg = st.session_state.cfg
    n, p = intent.name, intent.params

    if n == "unknown":
        say(UNKNOWN_REPLY)
    elif n in PHRASES and n not in ("help", "greet"):
        if n == "test_on":
            cfg["test_mode"] = True
            cfg["page"] = "Analiz"
            st.session_state.connection_status = "Dahili test sinyali etkin"
        elif n == "test_off":
            cfg["test_mode"] = False
            st.session_state.stream_buffer = []
            st.session_state.connection_status = "Test sinyali durduruldu"
        elif n == "sync_on":
            cfg["auto_sync"] = True
        elif n == "sync_off":
            cfg["auto_sync"] = False
        elif n == "smooth_on":
            cfg["smooth"] = True
        elif n == "smooth_off":
            cfg["smooth"] = False
        elif n == "fetch_now":
            cfg["page"] = "Analiz"
            st.session_state.do_fetch = True
        _reply(PHRASES[n])
    elif n == "test_toggle":
        cfg["test_mode"] = not cfg["test_mode"]
        cfg["page"] = "Analiz"
        if not cfg["test_mode"]:
            st.session_state.stream_buffer = []
        _reply("Test sinyalini başlatıyorum." if cfg["test_mode"] else "Test sinyalini durduruyorum.")
    elif n == "help":
        _reply(content.ZETA_HELP)
    elif n == "greet":
        say(PHRASES["greet"])
    elif n == "navigate":
        cfg["page"] = p["page"]
        _reply(f"{p['page']} bölümünü açıyorum.")
    elif n == "set_poll":
        cfg["poll_interval"] = int(p["value"])
        _reply(f"Yenileme aralığını {int(p['value'])} saniye yapıyorum.")
    elif n == "set_fs":
        cfg["fs"] = float(p["value"])
        _reply(f"Örnekleme frekansını {int(p['value'])} hertz yapıyorum.")
    elif n == "set_stimulus":
        cfg["stimulus"] = p["value"]
        cfg["page"] = "Analiz"
        _reply(f"Deney aşamasını {p['value']} olarak ayarlıyorum.")
    elif n == "set_path":
        from ui_state import clean_group_id
        cfg["group_id"] = clean_group_id(p["value"])
        _reply(f"ESP32 veri yolunu {cfg['group_id']} olarak ayarlıyorum.")
    elif n == "set_name":
        cfg["record_name"] = p["value"]
        cfg["page"] = "Analiz"
        _reply(f"Grup adını {p['value']} olarak kaydediyorum.")
    elif n in ("analyze", "recommend", "metric", "finish", "play_tone"):
        cfg["page"] = "Analiz"
        st.session_state.zeta_deferred = {"kind": n, **p}
    elif n == "play_anthem":
        say("", kind="anthem")               # Zeta konuşmaz; yalnızca kayıt çalınır
    elif n == "explain_team":
        _reply_text = team.person_speech(p.get("text", "")) or team.team_speech()
        say(f"{ACK} {_reply_text}")
    elif n == "download_hint":
        cfg["page"] = "Geçmiş / Raporlar"
        _reply("Raporlar bölümünü açıyorum. CSV raporunu indir düğmesi tablonun altında.")
    elif n == "reset_records":
        st.session_state.zeta_confirm = {"action": "reset_records"}
        say("Tüm ölçüm kayıtları silinecek. Onaylıyor musunuz? Evet ya da hayır diyebilirsiniz.")
    elif n == "logout":
        st.session_state.zeta_confirm = {"action": "logout"}
        say("Oturumu kapatacağım. Onaylıyor musunuz? Evet ya da hayır diyebilirsiniz.")
    elif n == "confirm_yes" and awaiting:
        st.session_state.pop("zeta_confirm", None)
        if awaiting["action"] == "reset_records":
            st.session_state.zeta_persist_reset = True
            _reply("Tüm ölçüm kayıtlarını siliyorum.")
        else:
            st.session_state.zeta_do_logout = True
            _reply("Oturumu kapatıyorum.")
    elif n == "confirm_no":
        st.session_state.pop("zeta_confirm", None)
        say("Tamam, işlemi iptal ettim.")
    elif n == "repeat":
        last = st.session_state.get("zeta_last_spoken")
        say(last["text"], last.get("tone")) if last else say("Henüz tekrar edecek bir şey söylemedim.")
    elif n == "stop_speaking":
        say("", kind="stop")
    elif n.startswith("explain_"):
        _explain(n, p)
    else:
        say(UNKNOWN_REPLY)


def _explain(n: str, p: dict) -> None:
    if n == "explain_self":
        say(f"{ACK} {content.ZETA_SELF}")
    elif n == "explain_site":
        say(f"{ACK} {content.ZETA_SITE}")
    elif n == "explain_both":
        say(f"{ACK} {content.ZETA_BOTH}")
    elif n == "explain_purpose":
        say(f"{ACK} {content.ZETA_PURPOSE}")
    elif n == "explain_run":
        say(f"{ACK} {content.ZETA_RUN}")
    elif n == "explain_pipeline":
        say(f"{ACK} {content.ZETA_PIPELINE}")
    elif n == "explain_frequencies":
        hz = p.get("hz")
        f = content.FREQ_BY_HZ.get(hz)
        if f:
            say(f"{ACK} {hz} hertz için: {f['claim']} Bilimsel durum: {f['science']} Projedeki rolü: {f['role']}")
        else:
            say(f"{ACK} {content.FREQUENCY_GENERAL}")
            st.session_state.cfg["page"] = "Frekans Rehberi"


def resolve_deferred(metrics: dict, finish_callback) -> None:
    """Analiz sayfasında ölçüm hesaplandıktan sonra, sonuca bağlı komutları (analiz, öneri, kaydet, frekans çal) tamamlar."""
    d = st.session_state.pop("zeta_deferred", None)
    if not d:
        return
    kind, valid = d["kind"], bool(metrics.get("is_valid"))
    reco = recommend(metrics)
    if kind == "analyze":
        if not valid:
            say(f"{ACK} Veriyi analiz ediyorum. Ölçüm geçerli değil: {metrics.get('quality')}. Test sinyalini açabilir veya sensör verisini bekleyebilirsiniz.")
        else:
            hrv = (f" SDNN {metrics['sdnn_ms']:.0f}, RMSSD {metrics['rmssd_ms']:.0f} milisaniye." if metrics.get("hrv_valid") and metrics.get("rmssd_ms") is not None
                   else " Kayıt süresi kısa olduğu için değişkenlik değerleri raporlanmadı.")
            say(f"{ACK} Veriyi analiz ediyorum. Kalp hızı dakikada {metrics['bpm']:.0f} atım.{hrv}")
    elif kind == "metric":
        say(f"{ACK} " + metric_speech(metrics, d.get("which", "bpm")))
    elif kind == "recommend":
        say(f"{ACK} " + (reco.speech_part(d.get("part", "brief")) if reco else
            f"Geçerli bir ölçüm olmadığı için öneri üretemiyorum: {metrics.get('quality')}."))
    elif kind == "play_tone":
        hz = d.get("hz") or (reco.hz if reco else None)
        if hz:
            say(f"{ACK} {int(hz)} hertz deneysel tonu düşük ses seviyesinde çalıyorum. Rahatsızlık hissederseniz durdurun.", tone_hz=int(hz))
        else:
            say(f"{ACK} Önce geçerli bir ölçüm gerekli; sonra size uygun frekansı çalabilirim.")
    elif kind == "finish":
        ok, msg = finish_callback()
        say(f"{ACK} {msg}")


# ------------------------------------------------------------------ yazıyla komut + durum arayüzü
def _clear_voice_settings() -> None:
    """Clear secrets and their widget values from a pre-rerun callback."""
    for key in ("user_elevenlabs_api_key", "user_elevenlabs_voice_id",
                "zeta_voice_api_input", "zeta_voice_id_input"):
        st.session_state.pop(key, None)


def render_status_ui() -> None:
    heard = st.session_state.get("zeta_heard")
    reply = st.session_state.get("zeta_last_reply")
    if heard:
        st.caption(f"Duyulan: “{heard}”")
    if reply:
        st.info(reply)
    voice_qa = st.session_state.get("zeta_voice_qa")
    if isinstance(voice_qa, dict) and voice_qa.get("answer"):
        with st.expander("Zeta'nın sesli soruya verdiği ayrıntılı yanıt", expanded=True):
            st.markdown(str(voice_qa.get("answer", "")))
            for index, source in enumerate(voice_qa.get("sources", [])[:8], 1):
                if isinstance(source, dict) and str(source.get("url", "")).startswith(("https://", "http://")):
                    st.markdown(f"[{index}] [{source.get('title') or 'Kaynak'}]({source['url']})")
                    st.caption(f"Yayın tarihi: {source.get('published') or 'belirtilmemiş'}")
            if voice_qa.get("research_note"):
                st.caption(voice_qa["research_note"])
    if st.session_state.get("zeta_confirm"):
        st.warning("Zeta onay bekliyor: “evet” veya “hayır” deyin.")
    err = st.session_state.get("zeta_voice_error")
    if err:
        st.caption("ElevenLabs sesi kullanılamadı, tarayıcı sesi devrede: " + err)
    with st.expander("Zeta · komut ve ses ayarları"):
        with st.form("zeta_text_form", clear_on_submit=True):
            text = st.text_input("Komut", placeholder="ör. mevcut test sinyali modunu aktifleştir")
            if st.form_submit_button("Komutu çalıştır") and text.strip():
                run_command([text], heard=text)
                st.rerun()
        with st.form("zeta_voice_settings", clear_on_submit=False):
            api_override = st.text_input("ElevenLabs API anahtarı (yalnızca bu oturumda)",
                                         type="password", key="zeta_voice_api_input",
                                         placeholder="API anahtarınızı buraya girin")
            voice_override = st.text_input("ElevenLabs Voice ID (isteğe bağlı)",
                                           key="zeta_voice_id_input",
                                           placeholder="ElevenLabs Voices bölümündeki ID")
            apply_voice = st.form_submit_button("Ses ayarlarını uygula", use_container_width=True)
        if apply_voice:
            if api_override.strip():
                st.session_state.user_elevenlabs_api_key = api_override.strip()
            if voice_override.strip():
                st.session_state.user_elevenlabs_voice_id = voice_override.strip()
            st.success("Ses ayarları bu oturum için etkinleştirildi. Anahtar veri tabanına kaydedilmez.")
            st.rerun()
        st.button("Bu oturumdaki ses anahtarını temizle", key="zeta_voice_clear",
                  on_click=_clear_voice_settings)
        vc = voice_config()
        st.write(f"**ElevenLabs:** API anahtarı {'✔ tanımlı' if vc['has_key'] else '✘ yok'} · "
                 f"Ses kimliği {'✔ tanımlı' if vc['has_voice_id'] else '✘ yok (yedek ses kullanılıyor)'} · model `{vc['model']}`")
        if st.button("Ses testi yap", key="zeta_voice_test"):
            st.session_state.pop("zeta_voice_error", None)
            say("Merhaba, ben Zeta. Ses sistemim çalışıyor.")
            st.rerun()
        for item in reversed(st.session_state.get("zeta_history", [])):
            st.caption(f"{item['t']} · “{item['heard']}” → {item['reply'][:140]}")


# ------------------------------------------------------------------ isteğe bağlı LLM yedeği
_LLM_SYSTEM = (
    "Sen Türkçe bir uygulama komutu yorumlayıcısısın. Kullanıcının doğal cümlesindeki niyeti aşağıdaki güvenli "
    "eylem kümesine eşle. Yalnızca tek JSON nesnesi üret; başka metin ekleme. "
    "Şema: {\"intent\":string,\"params\":object}. "
    "Niyetler: test_on, test_off, sync_on, sync_off, smooth_on, smooth_off, fetch_now, analyze, recommend, "
    "metric, finish, help, explain_self, explain_site, explain_both, explain_purpose, explain_run, "
    "explain_pipeline, explain_frequencies, navigate, set_poll, set_fs, set_stimulus, set_path, set_name, unknown. "
    "navigate params.page yalnızca: Analiz, Geçmiş / Raporlar, Dosyadan EKG Analizi, Donanım & Ön İşleme, "
    "Frekans Rehberi, Proje & Bilimsel Notlar, Görsel Uyaran Deneyi, Zeta Sohbet. set_poll params.value 1-10 tam sayı; set_fs params.value 20-2000 sayı; "
    "set_stimulus params.value yalnızca: Dinlenme (Baseline), Aşama — Sakin Doğa, Aşama — Odak / Görev, "
    "Aşama — Yüksek Tempo. set_path ve set_name için value kısa metin olmalı. metric params.which yalnızca bpm, sdnn, rmssd. "
    "recommend params.part brief, full, breathing veya tips olabilir. Veri silme veya oturum kapatma gibi yıkıcı istekleri "
    "sınıflandırma; unknown döndür. Bilgi sorularını komut sanma. Emin değilsen unknown döndür."
)
_ALLOWED = {"test_on", "test_off", "sync_on", "sync_off", "smooth_on", "smooth_off", "fetch_now", "analyze", "recommend",
            "metric", "finish", "help", "explain_self", "explain_site", "explain_both", "explain_purpose", "explain_run",
            "explain_pipeline", "explain_frequencies", "navigate", "set_poll", "set_fs", "set_stimulus", "set_path", "set_name"}


def _validate_llm_intent(data: dict, heard: str):
    """Validate each model-returned action and parameter before changing the session state."""
    name = data.get("intent")
    params = data.get("params") if isinstance(data.get("params"), dict) else {}
    if name not in _ALLOWED:
        return None
    clean = {}
    if name == "navigate":
        page = params.get("page")
        if page not in zeta_nlu.PAGES: return None
        clean["page"] = page
    elif name == "set_poll":
        try: value = int(params.get("value"))
        except (TypeError, ValueError): return None
        if not 1 <= value <= 10: return None
        clean["value"] = value
    elif name == "set_fs":
        try: value = float(params.get("value"))
        except (TypeError, ValueError): return None
        if not 20 <= value <= 2000: return None
        clean["value"] = value
    elif name == "set_stimulus":
        value = params.get("value")
        if value not in zeta_nlu.STIMULI: return None
        clean["value"] = value
    elif name in ("set_path", "set_name"):
        value = str(params.get("value", "")).strip()
        if not value or len(value) > 48 or any(ord(ch) < 32 for ch in value): return None
        clean["value"] = value
    elif name == "metric":
        which = str(params.get("which", "bpm")).lower()
        if which not in ("bpm", "sdnn", "rmssd"): return None
        clean["which"] = which
    elif name == "recommend":
        part = str(params.get("part", "brief")).lower()
        if part not in ("brief", "full", "breathing", "tips"): return None
        clean["part"] = part
    return zeta_nlu.Intent(name, clean, 0.62, heard)


def _llm_fallback(text: str):
    """Use the language model only after rule parsing fails, then validate its JSON strictly."""
    key = secret("ANTHROPIC_API_KEY")
    if not key or not text.strip():
        return None
    try:
        import requests
        response = requests.post(
            "https://api.anthropic.com/v1/messages", timeout=(4, 9),
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": secret("ANTHROPIC_FAST_MODEL", "claude-haiku-5-5"), "max_tokens": 180,
                  "system": _LLM_SYSTEM, "messages": [{"role": "user", "content": text[:700]}]},
        )
        if not response.ok:
            return None
        raw = "".join(block.get("text", "") for block in response.json().get("content", []) if block.get("type") == "text")
        left, right = raw.find("{"), raw.rfind("}")
        if left < 0 or right <= left:
            return None
        data = json.loads(raw[left:right + 1])
        return _validate_llm_intent(data, text) if isinstance(data, dict) else None
    except Exception:
        return None

