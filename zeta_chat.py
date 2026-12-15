"""Ayrı Zeta Sohbet / otomatik araştırma görünümü."""
from __future__ import annotations

import streamlit as st

from zeta_context import build_session_context, should_attach_context
from zeta_research import search_sources, should_research
from zeta_chat_service import stream_anthropic_reply
from zeta_knowledge import retrieve_project_knowledge

STARTERS = [
    "Zeta ve Spektral Nabız platformunu tanıt.",
    "Günlük yaşam, uyku ve odak için güvenli öneriler ver.",
    "Son EKG analizimi mevcut ölçüm özetine göre değerlendir.",
]

USER_AVATAR = "🧑"
ZETA_AVATAR = "⚡"


def _avatar_for_role(role: str) -> str:
    """Streamlit chat avatar accepts only safe, stable emoji values here."""
    return USER_AVATAR if role == "user" else ZETA_AVATAR


def _clean_history(value) -> list[dict]:
    """Streamlit oturumundan gelen sohbet geçmişini güvenli ve beklenen biçime getirir."""
    if not isinstance(value, list):
        return []
    cleaned: list[dict] = []
    for item in value[-24:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        row = {"role": role, "content": content[:16000]}
        sources = item.get("sources", [])
        if role == "assistant" and isinstance(sources, list):
            row["sources"] = [s for s in sources[:10] if isinstance(s, dict)]
        cleaned.append(row)
    return cleaned


def _render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Kaynaklar · {len(sources)} bağlantı", expanded=False):
        for i, source in enumerate(sources, 1):
            if not isinstance(source, dict):
                continue
            title = str(source.get("title") or f"Kaynak {i}")[:240]
            url = str(source.get("url") or "").strip()
            snippet = str(source.get("snippet") or "")[:1200]
            published = str(source.get("published") or "Tarih belirtilmemiş")[:80]
            if url.startswith(("https://", "http://")):
                st.markdown(f"**[{i}] [{title}]({url})**")
            else:
                st.markdown(f"**[{i}] {title}**")
            st.caption(f"Yayın tarihi: {published}")
            if snippet:
                st.caption(snippet)


def _safe_reply_stream(history: list[dict], context: str, sources: list[dict]):
    """Beklenmeyen sağlayıcı/akış hatası sohbet ekranını çökertmesin."""
    try:
        yield from stream_anthropic_reply(history, context=context, sources=sources)
    except Exception as exc:  # Streamlit arayüzüne teknik traceback taşımıyoruz.
        yield (
            "Zeta yanıt akışında beklenmeyen bir hata oluştu. "
            f"Ayrıntı: {type(exc).__name__}. Sohbet geçmişiniz korundu; yeniden deneyebilirsiniz."
        )


def _answer(prompt: str) -> None:
    history = _clean_history(st.session_state.get("zeta_chat_messages", []))
    history.append({"role": "user", "content": prompt[:12000]})
    del history[:-24]
    st.session_state.zeta_chat_messages = history

    # Avoid sending participant-derived health metrics to an LLM for unrelated questions.
    context = build_session_context(st.session_state) if should_attach_context(prompt) else ""
    try:
        project_knowledge = retrieve_project_knowledge(prompt)
        if project_knowledge:
            context = context + "\n\n" + project_knowledge
    except Exception:
        # Knowledge retrieval is supplemental; it must never block an otherwise valid chat turn.
        pass
    research_required = should_research(prompt)
    sources: list[dict] = []
    research_note = "Bu soru için otomatik kaynak araştırması gerekli görülmedi."

    with st.chat_message("assistant", avatar=ZETA_AVATAR):
        status = st.status("Zeta soruyu değerlendiriyor…", expanded=False)
        with status:
            if research_required:
                st.write("Güncel ve teknik kaynaklar inceleniyor…")
                try:
                    found_sources, research_note = search_sources(prompt)
                    if isinstance(found_sources, list):
                        sources = [s for s in found_sources[:10] if isinstance(s, dict)]
                    else:
                        research_note = "Araştırma servisi beklenen kaynak biçimini döndürmedi."
                except Exception as exc:
                    research_note = f"Otomatik araştırma şu anda tamamlanamadı ({type(exc).__name__}). Yanıt, doğrulanmamış güncel bilgi iddiası içermeyecek."
                st.write(research_note)
            else:
                st.write(research_note)
            st.write("Aktif EKG oturumu ve proje bağlamı kontrol ediliyor…")
        status.update(label="Zeta yanıt hazırlıyor…", state="running", expanded=False)

        try:
            answer = st.write_stream(_safe_reply_stream(history, context, sources))
        except Exception as exc:
            answer = (
                "Zeta yanıtı ekrana aktarılırken bir hata oluştu "
                f"({type(exc).__name__}). Lütfen aynı mesajı yeniden gönderin."
            )
            st.error(answer)
        status.update(label="Zeta yanıtı hazır", state="complete", expanded=False)
        _render_sources(sources)
        with st.expander("Yanıtı kopyala", expanded=False):
            st.code(str(answer or ""), language="markdown")

    history.append({"role": "assistant", "content": str(answer or "Yanıt oluşturulamadı."), "sources": sources})
    st.session_state.zeta_chat_messages = history[-24:]


def render() -> None:
    st.markdown(
        '<div class="zeta-chat-heading"><span class="zeta-chat-kicker">ZETA INTELLIGENCE INTERFACE</span>'
        '<h2>Zeta Sohbet & Araştırma</h2>'
        '<p>Proje bilgisi, mevcut analiz bağlamı ve gerektiğinde otomatik kaynak araştırması tek bir sohbet alanında.</p></div>',
        unsafe_allow_html=True,
    )

    history = _clean_history(st.session_state.get("zeta_chat_messages", []))
    st.session_state.zeta_chat_messages = history
    controls = st.columns([1, 5])
    with controls[0]:
        if st.button("Sohbeti temizle", key="zeta_clear_chat", use_container_width=True):
            st.session_state.zeta_chat_messages = []
            st.rerun()
    with controls[1]:
        st.caption(
            "Otomatik araştırma etkin: güncellik veya kaynak doğrulaması gerektiğinde Zeta kendisi araştırma kararı verir."
        )

    # Sohbet geçmişi ve yeni yanıtlar aynı geniş, ayrı çerçevede gösterilir.
    with st.container(border=True):
        for message in history:
            avatar = _avatar_for_role(message["role"])
            with st.chat_message(message["role"], avatar=avatar):
                st.markdown(message.get("content", ""))
                if message["role"] == "assistant":
                    _render_sources(message.get("sources", []))

        st.markdown('<div class="zeta-quick-label">HIZLI BAŞLANGIÇ</div>', unsafe_allow_html=True)
        cols = st.columns(3)
        prompt_from_button = None
        for index, starter in enumerate(STARTERS):
            with cols[index]:
                if st.button(starter, key=f"zeta_starter_{index}", use_container_width=True):
                    prompt_from_button = starter

        prompt = prompt_from_button or st.chat_input("Zeta'ya bir soru yazın…")
        if prompt and prompt.strip():
            _answer(prompt.strip())
            st.rerun()
