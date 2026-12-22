from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FrontendAssetTests(unittest.TestCase):
    def test_streamlit_component_entrypoints_exist(self):
        for directory in ("zeta_component", "zeta_player", "google_auth"):
            self.assertTrue((ROOT / directory / "index.html").is_file(), directory)

    def test_all_experiment_stimulus_artwork_exists(self):
        for asset in ("baseline.svg", "calm_nature.svg", "focus_task.svg", "high_tempo.svg"):
            path = ROOT / "assets" / "stimuli" / asset
            self.assertTrue(path.is_file(), asset)
            self.assertIn("<svg", path.read_text(encoding="utf-8"))

    def test_zeta_registration_is_lazy_not_module_level(self):
        source = (ROOT / "zeta_assistant.py").read_text(encoding="utf-8")
        self.assertNotIn('_component = components.declare_component', source)
        self.assertIn('def _registered_component', source)


    def test_sensitive_widget_state_is_cleared_on_logout(self):
        layout_source = (ROOT / "layout.py").read_text(encoding="utf-8")
        auth_source = (ROOT / "auth.py").read_text(encoding="utf-8")
        zeta_source = (ROOT / "zeta_assistant.py").read_text(encoding="utf-8")
        self.assertIn('key="logout_btn", on_click=logout', layout_source)
        self.assertIn('"user_elevenlabs_api_key", "user_elevenlabs_voice_id"', auth_source)
        self.assertIn('Streamlit Secrets veya ortam değişkenlerinden okunur', zeta_source)
        self.assertNotIn('st.text_input("ElevenLabs API Key"', zeta_source)
        self.assertNotIn('st.text_input("Voice ID"', zeta_source)


if __name__ == "__main__":
    unittest.main()
