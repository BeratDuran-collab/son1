from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FrontendAssetTests(unittest.TestCase):
    def test_zeta_assets_and_legacy_component_bridge_exist(self):
        for directory in ("zeta_component", "zeta_player"):
            self.assertTrue((ROOT / directory / "index.html").is_file(), directory)
        self.assertTrue((ROOT / "zeta_component" / "logo.png").is_file())
        helper = (ROOT / "zeta_component_v2.py").read_text(encoding="utf-8")
        assistant = (ROOT / "zeta_assistant.py").read_text(encoding="utf-8")
        self.assertIn("import streamlit.components.v1 as components", helper)
        self.assertIn("components.declare_component", helper)
        self.assertIn("spektral_zeta_main_v6", helper)
        self.assertIn("_MAIN_COMPONENT = components.declare_component", helper)
        self.assertNotIn("@st.cache_resource", helper)
        self.assertNotIn('width="stretch"', helper)
        self.assertIn("spektral_zeta_player_v5", helper)
        self.assertIn("_PLAYER_COMPONENT = components.declare_component", helper)
        self.assertIn("render_main", assistant)
        self.assertIn("render_player", assistant)

    def test_visual_stimulus_experiment_is_removed(self):
        self.assertFalse((ROOT / "sections" / "experiment.py").exists())
        self.assertFalse((ROOT / "tests" / "test_experiment_demo.py").exists())
        self.assertNotIn("sections.experiment", (ROOT / "app.py").read_text(encoding="utf-8"))
        for filename in ("app.py", "ui_state.py", "layout.py", "zeta_nlu.py", "zeta_assistant.py"):
            source = (ROOT / filename).read_text(encoding="utf-8")
            self.assertNotIn("Görsel Uyaran Deneyi", source, filename)
            self.assertNotIn("set_stimulus", source, filename)

    def test_zeta_voice_input_and_output_fallbacks_are_present(self):
        source = (ROOT / "zeta_component" / "index.html").read_text(encoding="utf-8")
        player = (ROOT / "zeta_player" / "index.html").read_text(encoding="utf-8")
        helper = (ROOT / "zeta_component_v2.py").read_text(encoding="utf-8")
        self.assertIn("new MediaRecorder(stream", source)
        self.assertIn("function enterAwake(", source)
        self.assertIn("function closeMic()", source)
        self.assertIn("updateSpeechCapture(rms)", source)
        self.assertIn("type:'voice_audio'", source)
        self.assertIn("window.parent.postMessage", source)
        self.assertIn("streamlit:componentReady", source)
        self.assertIn("components.declare_component", helper)
        self.assertNotIn("window.SpeechRecognition", source)
        self.assertNotIn("webkitSpeechRecognition", source)
        self.assertNotIn("r.start(boostTrack)", source)
        voice_service = (ROOT / "voice_service.py").read_text(encoding="utf-8")
        self.assertIn("/v1/speech-to-text", voice_service)
        self.assertIn('"language_code":"tur"', voice_service)
        self.assertIn("speechSynthesis.speak(utterance)", player)
        self.assertIn("audio.play()", player)

    def test_zeta_uses_browser_speech_fallback_for_plan_limited_library_voices(self):
        source = (ROOT / "zeta_assistant.py").read_text(encoding="utf-8")
        self.assertIn("plan_limited_library_voice", source)
        self.assertIn("zeta_voice_fallback_notice", source)
        self.assertIn("cihazın Türkçe tarayıcı sesiyle okunacak", source)
        self.assertIn("speechSynthesis.speak(utterance)", (ROOT / "zeta_player" / "index.html").read_text(encoding="utf-8"))

    def test_top_navigation_uses_callbacks_for_reliable_page_switching(self):
        source = (ROOT / "layout.py").read_text(encoding="utf-8")
        self.assertIn("def _set_page(page: str)", source)
        self.assertIn('st.session_state["cfg"] = current_cfg', source)
        self.assertIn("on_click=_set_page", source)
        self.assertIn("args=(pages[0],)", source)
        self.assertIn("args=(page,)", source)
        self.assertNotIn("st.rerun()", source[source.index("def render_top_navigation"):source.index("def render_footer")])

    def test_sensitive_widget_state_is_cleared_on_logout(self):
        layout_source = (ROOT / "layout.py").read_text(encoding="utf-8")
        auth_source = (ROOT / "auth.py").read_text(encoding="utf-8")
        zeta_source = (ROOT / "zeta_assistant.py").read_text(encoding="utf-8")
        self.assertIn("def render_top_navigation", layout_source)
        self.assertIn("def logout()", auth_source)
        self.assertIn('"refresh_token", "subject_records", "record_seq", "stream_buffer"', auth_source)
        self.assertIn('"user_elevenlabs_api_key", "user_elevenlabs_voice_id"', auth_source)
        self.assertIn('Streamlit Secrets veya ortam değişkenlerinden okunur', zeta_source)
        self.assertNotIn('st.text_input("ElevenLabs API Key"', zeta_source)
        self.assertNotIn('st.text_input("Voice ID"', zeta_source)


if __name__ == "__main__":
    unittest.main()
