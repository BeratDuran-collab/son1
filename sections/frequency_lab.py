"""Deneysel frekans laboratuvarı ve öncesi/sonrası ölçüm eşleştirmesi."""
from __future__ import annotations

import html
import json
import math
import uuid

import streamlit as st
import streamlit.components.v1 as components


FREQUENCIES = {
    "Gergin / öfkeli": {"hz": 174, "note": "Düşük frekanslı deneysel ses uyaranı.", "id": "stress"},
    "Kaygılı / endişeli": {"hz": 396, "note": "Deney protokolünde kullanılan ses uyaranı.", "id": "anxiety"},
    "Odaklanmış": {"hz": 741, "note": "Odak koşulu için tanımlanmış deneysel ses uyaranı.", "id": "focus"},
    "Mutlu / enerjik": {"hz": 639, "note": "Olumlu duygu bildirimi için tanımlanmış deneysel ses uyaranı.", "id": "positive"},
    "Üzgün / yorgun": {"hz": 528, "note": "Düşük enerji bildirimi için tanımlanmış deneysel ses uyaranı.", "id": "low_energy"},
    "Sakin / rahat": {"hz": 432, "note": "Sakinlik bildirimi için tanımlanmış deneysel ses uyaranı.", "id": "calm"},
}


def _tone_player_html(frequency: int, label: str) -> str:
    """Kullanıcı tıklamasıyla çalışan, yumuşak açılıp kapanan Web Audio tonu."""
    safe_label = html.escape(label)
    frequency = int(frequency)
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{{--silver:#dce3eb;--mid:#9aa6b5;--dark:#0b0e12}}
*{{box-sizing:border-box}}
body{{margin:0;background:transparent;color:#e8edf3;font-family:Cormorant Garamond,Arial,sans-serif}}
.player{{position:relative;overflow:hidden;border:1px solid #778391;border-radius:13px;padding:17px 18px;background:linear-gradient(145deg,#272d35 0%,#11161d 56%,#20262e 100%);box-shadow:inset 0 1px 0 #ffffff28,0 12px 28px #0007}}
.player:before{{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(112deg,transparent 15%,#ffffff12 33%,transparent 48%);transform:translateX(-100%);animation:sheen 7s ease-in-out infinite}}
.head{{display:flex;justify-content:space-between;align-items:center;gap:12px;position:relative}}
.kicker{{font-size:9px;letter-spacing:.22em;color:#9daaba;text-transform:uppercase}}
.hz{{font-size:26px;font-weight:500;letter-spacing:.05em;background:linear-gradient(180deg,#fff,#aeb8c5 62%,#7e8998);-webkit-background-clip:text;background-clip:text;color:transparent}}
.wave{{display:flex;align-items:center;justify-content:center;gap:4px;height:40px;margin:12px 0 13px;position:relative}}
.wave i{{display:block;width:3px;height:8px;border-radius:4px;background:linear-gradient(180deg,#f2f5f8,#8190a3);opacity:.72;transition:height .28s ease}}
.player.playing .wave i{{animation:wave 900ms ease-in-out infinite alternate}}
.wave i:nth-child(3n){{animation-delay:-.2s}}.wave i:nth-child(4n){{animation-delay:-.45s}}.wave i:nth-child(5n){{animation-delay:-.65s}}
.controls{{display:flex;align-items:center;gap:12px;position:relative}}
button{{border:1px solid #e6ebf1;border-radius:8px;background:linear-gradient(145deg,#edf1f5,#9aa5b2 75%,#707b89);color:#10151b;font:600 12px Cormorant Garamond,Arial,sans-serif;padding:10px 16px;cursor:pointer;min-width:144px;transition:transform .2s ease,filter .2s ease,box-shadow .2s ease;box-shadow:inset 0 1px 0 #fff,0 5px 13px #0006}}
button:hover{{transform:translateY(-1px);filter:brightness(1.08);box-shadow:inset 0 1px 0 #fff,0 8px 18px #0008}}
button:active{{transform:translateY(0)}}
.status{{font-size:10px;color:#abb5c2;line-height:1.5}}
small{{display:block;position:relative;color:#818c99;font-size:9px;letter-spacing:.04em;margin-top:10px}}
@keyframes wave{{from{{height:5px;opacity:.55}}to{{height:32px;opacity:1}}}}
@keyframes sheen{{0%,65%{{transform:translateX(-110%)}}100%{{transform:translateX(130%)}}}}
@media(prefers-reduced-motion:reduce){{*,*:before{{animation:none!important;transition:none!important}}}}
</style>
</head>
<body>
<div class="player" id="player">
 <div class="head"><div><div class="kicker">SPEKTRAL NABIZ · EXPERIMENTAL TONE</div><div class="hz">{frequency} Hz</div></div><div class="kicker">{safe_label}</div></div>
 <div class="wave" aria-hidden="true">{''.join('<i></i>' for _ in range(25))}</div>
 <div class="controls"><button id="toggle" type="button">Frekansı dinlet</button><span class="status" id="status">Ses yalnızca düğmeye basıldığında başlar.</span></div>
 <small>Ses seviyesi düşük tutulur. İstediğiniz an durdurabilirsiniz; cihazınızın sesini de düşük seviyeden başlatın.</small>
</div>
<script>
'use strict';
const frequency={frequency};
const player=document.getElementById('player');
const button=document.getElementById('toggle');
const status=document.getElementById('status');
let context=null, oscillator=null, gain=null, stopTimer=null, playing=false;
function stopTone(){{
 if(!playing)return;
 playing=false; player.classList.remove('playing'); button.textContent='Tekrar dinlet'; status.textContent='Ses durduruldu.';
 if(stopTimer){{clearTimeout(stopTimer);stopTimer=null;}}
 if(context&&gain&&oscillator){{
  const now=context.currentTime;
  try{{gain.gain.cancelScheduledValues(now);gain.gain.setTargetAtTime(0.0001,now,0.16);oscillator.stop(now+0.75);}}catch(e){{}}
  const oldContext=context; context=null; oscillator=null; gain=null;
  setTimeout(()=>{{try{{oldContext.close()}}catch(e){{}}}},900);
 }}
}}
async function playTone(){{
 try{{
  const AudioContextClass=window.AudioContext||window.webkitAudioContext;
  if(!AudioContextClass)throw new Error('Tarayıcı Web Audio desteği sunmuyor.');
  context=new AudioContextClass();
  await context.resume();
  oscillator=context.createOscillator();gain=context.createGain();
  oscillator.type='sine';oscillator.frequency.setValueAtTime(frequency,context.currentTime);
  gain.gain.setValueAtTime(0.0001,context.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.035,context.currentTime+0.8);
  oscillator.connect(gain);gain.connect(context.destination);oscillator.start();
  playing=true;player.classList.add('playing');button.textContent='Durdur';status.textContent='Deneysel ton çalıyor · 10 saniye';
  stopTimer=setTimeout(stopTone,10000);
 }}catch(error){{status.textContent='Ses başlatılamadı: '+(error&&error.message?error.message:'tarayıcı hatası');button.textContent='Yeniden dene';}}
}}
button.addEventListener('click',()=>{{if(playing)stopTone();else playTone();}});
window.addEventListener('pagehide',stopTone);
</script>
</body>
</html>"""


def _restore_active_experiment(records: list[dict]) -> dict | None:
    """Sayfa yenilense bile öncesi kaydı bulunan ve sonrası henüz kaydedilmemiş oturumu sürdürür."""
    sessions: dict[str, dict[str, object]] = {}
    for row in records:
        if not isinstance(row, dict):
            continue
        session_id = row.get("Frekans Deney Oturum ID")
        if not session_id:
            continue
        bucket = sessions.setdefault(str(session_id), {"before": False, "after": False, "row": row})
        phase = row.get("Deney Aşaması")
        if phase == "Öncesi":
            bucket["before"] = True
            bucket["row"] = row
        elif phase == "Sonrası":
            bucket["after"] = True

    for session_id, bucket in reversed(list(sessions.items())):
        row = bucket["row"]
        if bucket["before"] and not bucket["after"]:
            label = str(row.get("Frekans Deney Kategorisi") or "")
            try:
                hz = int(row.get("Deneysel Frekans (Hz)"))
            except (TypeError, ValueError):
                continue
            if label in FREQUENCIES and hz == int(FREQUENCIES[label]["hz"]):
                return {"session_id": session_id, "label": label, "hz": hz, "phase": "Sonrası"}
    return None


def _format_number(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "—"
    return f"{number:.1f}" if math.isfinite(number) else "—"


def _render_session_summary(experiment: dict, records: list[dict]) -> None:
    if not experiment:
        return
    session_id = experiment.get("session_id")
    related = [r for r in records if r.get("Frekans Deney Oturum ID") == session_id]
    before = next((r for r in reversed(related) if r.get("Deney Aşaması") == "Öncesi"), None)
    after = next((r for r in reversed(related) if r.get("Deney Aşaması") == "Sonrası"), None)

    st.markdown("### Aktif deney oturumu")
    st.caption(f"Oturum kodu: {str(session_id)[:12]} · {experiment.get('label')} · {experiment.get('hz')} Hz")
    before_col, after_col = st.columns(2)
    with before_col:
        st.markdown("**Öncesi ölçüm**")
        if before:
            st.write(f"BPM: {_format_number(before.get('BPM'))} · RMSSD: {_format_number(before.get('RMSSD (ms)'))} ms")
            st.caption(str(before.get("Kayıt Zamanı", "")))
        else:
            st.caption("Henüz öncesi ölçümü kaydedilmedi.")
    with after_col:
        st.markdown("**Sonrası ölçüm**")
        if after:
            st.write(f"BPM: {_format_number(after.get('BPM'))} · RMSSD: {_format_number(after.get('RMSSD (ms)'))} ms")
            st.caption(str(after.get("Kayıt Zamanı", "")))
        else:
            st.caption("Henüz sonrası ölçümü kaydedilmedi.")

    if before and after:
        st.markdown("**Öncesi → sonrası değişimi**")
        for label, key, suffix in (("BPM", "BPM", ""), ("SDNN", "SDNN (ms)", " ms"), ("RMSSD", "RMSSD (ms)", " ms")):
            try:
                delta = float(after.get(key)) - float(before.get(key))
                if math.isfinite(delta):
                    st.write(f"{label}: {delta:+.1f}{suffix}")
            except (TypeError, ValueError, OverflowError):
                st.write(f"{label}: karşılaştırılamıyor")
        st.caption("Bu farklar betimleyicidir; tek bir oturum, frekansın etkisini veya nedenselliği kanıtlamaz.")


def render() -> None:
    st.markdown("## Frekans Laboratuvarı")
    st.caption("Duygu bildirimiyle eşleşen deneysel ses tonlarını dinleyin ve aynı oturum için öncesi/sonrası EKG ölçümleri kaydedin.")

    records = [r for r in st.session_state.get("subject_records", []) if isinstance(r, dict)]
    if "frequency_lab_experiment" not in st.session_state:
        st.session_state["frequency_lab_experiment"] = None
    active_experiment = st.session_state.get("frequency_lab_experiment")
    if not isinstance(active_experiment, dict):
        active_experiment = _restore_active_experiment(records)
        if active_experiment:
            st.session_state["frequency_lab_experiment"] = active_experiment
            st.session_state["frequency_lab_phase"] = "Sonrası"
            st.info("Eksik kalan bir frekans deney oturumu bulundu; Öncesi kaydınızdan devam edebilirsiniz.")
    active_label = active_experiment.get("label") if isinstance(active_experiment, dict) else None
    category_locked = active_label in FREQUENCIES
    if category_locked:
        # Aktif deneyin frekansı yanlışlıkla başka kategoriye çevrilmesin.
        st.session_state["frequency_lab_category"] = active_label

    selected_label = st.selectbox(
        "Deneysel kategori",
        list(FREQUENCIES),
        key="frequency_lab_category",
        disabled=category_locked,
    )
    selected = FREQUENCIES[selected_label]
    frequency = int(selected["hz"])

    st.markdown(
        f'<div class="sn-frequency-readout"><span>SEÇİLİ DENEYSEL FREKANS</span><strong>{frequency} <small>Hz</small></strong><p>{html.escape(selected["note"])}</p></div>',
        unsafe_allow_html=True,
    )

    components.html(_tone_player_html(frequency, selected_label), height=190, scrolling=False)

    st.info("Dinletilen ton, tarayıcının Web Audio sistemiyle üretilen saf sinüs dalgasıdır. Kullanıcı tıklaması olmadan ses başlatılmaz. Frekans eşleştirmeleri araştırma amaçlıdır; belirli bir duyguyu değiştirdiği veya tedavi ettiği kanıtlanmış değildir.")

    if "frequency_lab_phase" not in st.session_state:
        st.session_state["frequency_lab_phase"] = "Öncesi"

    if st.button("Bu frekans için yeni deney oturumu başlat", type="primary", width="stretch", key="frequency_lab_start"):
        experiment = {
            "session_id": uuid.uuid4().hex,
            "label": selected_label,
            "hz": frequency,
            "phase": "Öncesi",
        }
        st.session_state["frequency_lab_experiment"] = experiment
        st.session_state["frequency_lab_phase"] = "Öncesi"
        st.success("Deney oturumu oluşturuldu. Önce 'Öncesi' ölçümünü kaydedin.")

    experiment = st.session_state.get("frequency_lab_experiment")
    if experiment:
        st.markdown("### Deney aşaması")
        if experiment.get("label") != selected_label or int(experiment.get("hz", -1)) != frequency:
            st.warning(f"Aktif oturum {experiment.get('label')} · {experiment.get('hz')} Hz ile başlatılmış. Yeni kategoriyle çalışmak için yeni oturum başlatın.")
        phase = st.radio(
            "Analiz sayfasında kaydedilecek sonraki ölçüm",
            ["Öncesi", "Sonrası"],
            horizontal=True,
            key="frequency_lab_phase",
        )
        experiment["phase"] = phase
        st.session_state["frequency_lab_experiment"] = experiment
        st.markdown(
            f'<div class="sn-phase-status"><span>SONRAKİ ÖLÇÜM ETİKETİ</span><b>{html.escape(phase)}</b><small>Bu oturum koduyla kaydedilecek geçerli ölçümler otomatik etiketlenir.</small></div>',
            unsafe_allow_html=True,
        )
        st.write("1. Öncesi aşamasında, tonu dinlemeden önce Analiz sayfasında bir ölçüm kaydedin.\n2. Aşama seçimini Sonrası yapın.\n3. Tonu dinletin ve benzer koşullarda ikinci ölçümü kaydedin.")
        _render_session_summary(experiment, records)
        if st.button("Aktif deney oturumunu kapat", key="frequency_lab_close"):
            st.session_state["frequency_lab_experiment"] = None
            st.success("Deney oturumu kapatıldı. Önceki kayıtlar korunur.")
            st.rerun()
    else:
        st.caption("Henüz aktif bir deney oturumu yok. Bir frekans seçip oturum başlattığınızda sonraki kayıtlar öncesi/sonrası olarak etiketlenebilir.")

    st.markdown("### Deney protokolü ve kategori tablosu")
    table_rows = [
        {"Katılımcı duygu bildirimi": label, "Deneysel frekans": f"{data['hz']} Hz", "Not": data["note"]}
        for label, data in FREQUENCIES.items()
    ]
    st.dataframe(table_rows, width="stretch", hide_index=True)
    st.caption("Ölçümlerin karşılaştırılabilir olması için öncesi ve sonrası aşamalarında oturma pozisyonu, kayıt süresi, elektrot yerleşimi ve ortam koşullarını mümkün olduğunca aynı tutun. Bu arayüz bir tıbbi uygulama değildir.")
