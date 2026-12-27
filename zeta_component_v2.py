"""Spektral Nabız Zeta arayüzlerini Streamlit Components v2 ile sunar.

Mevcut zeta_component/ ve zeta_player/ HTML görünümleri korunur; içerikler
uygulama içi bileşen olarak kaydedilir ve eski v1 statik asset iframe yoluna
bağımlı kalmaz.
"""
from __future__ import annotations

import base64
import io
import re
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
_COMPONENT_ROOT = ROOT / "zeta_component"
_PLAYER_ROOT = ROOT / "zeta_player"


def _read_document(path: Path) -> tuple[str, str, str]:
    """HTML belgesinden style, body ve tek uygulama scriptini çıkarır."""
    if not path.is_file():
        raise FileNotFoundError(f"Zeta bileşen dosyası bulunamadı: {path}")

    source = path.read_text(encoding="utf-8")
    style_match = re.search(r"<style\b[^>]*>(.*?)</style\s*>", source, re.I | re.S)
    body_match = re.search(r"<body\b[^>]*>(.*?)</body\s*>", source, re.I | re.S)
    script_matches = re.findall(r"<script\b[^>]*>(.*?)</script\s*>", source, re.I | re.S)

    if not style_match or not body_match or len(script_matches) != 1:
        raise ValueError(f"{path.name} beklenen tek-style/tek-script HTML yapısında değil.")

    body = body_match.group(1).strip()
    style = style_match.group(1).strip()
    script = script_matches[0].strip()
    return style, body, script


def _logo_data_uri() -> str:
    """Zeta logosunu bileşen HTML'ine gömerek göreli dosya yolunu kaldırır."""
    logo_path = _COMPONENT_ROOT / "logo.png"
    if not logo_path.is_file():
        raise FileNotFoundError(f"Zeta logosu bulunamadı: {logo_path}")

    raw = logo_path.read_bytes()
    try:
        from PIL import Image

        image = Image.open(io.BytesIO(raw)).convert("RGBA")
        buffer = io.BytesIO()
        image.save(buffer, format="WEBP", quality=92, method=6)
        raw = buffer.getvalue()
        mime = "image/webp"
    except Exception:
        mime = "image/png"

    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _main_assets() -> tuple[str, str, str]:
    style, body, script = _read_document(_COMPONENT_ROOT / "index.html")
    body = body.replace('src="logo.png"', f'src="{_logo_data_uri()}"')
    body = f'<div class="sn-zeta-root">{body}</div>'

    # Eski body kurallarını v2 Shadow DOM köküne taşı.
    style = re.sub(r"\bbody\.compact", ".sn-zeta-root.compact", style)
    style = re.sub(r"(?<![\w.-])body(?=\s*\{)", ".sn-zeta-root", style)
    style = re.sub(r"^:root(?=\s*\{)", ".sn-zeta-root", style)
    style = ":host{display:block;width:100%;min-width:0}\n" + style

    # Component v2, iframe postMessage protokolü yerine doğrudan trigger kullanır.
    script = script.replace(
        "const $ = id => document.getElementById(id);",
        "const $ = id => root.querySelector('#' + id);",
    )
    script = script.replace(
        "document.addEventListener('pointerdown', resumeAudio);",
        "root.addEventListener('pointerdown', resumeAudio, {once:true});",
    )
    script = script.replace(
        "document.removeEventListener('pointerdown', resumeAudio);",
        "root.removeEventListener('pointerdown', resumeAudio);",
    )

    protocol_start = script.find("/* ---------- STREAMLIT PROTOKOLÜ ---------- */")
    protocol_end = script.find("/* ---------- DURUM ---------- */")
    if protocol_start < 0 or protocol_end < 0 or protocol_end <= protocol_start:
        raise ValueError("Zeta ana arayüzünün Streamlit iletişim bölümü bulunamadı.")

    replacement = r'''/* ---------- STREAMLIT COMPONENTS V2 ---------- */
function send(data) {
  try {
    const api = root.__snZetaComponent;
    if (api && typeof api.setTriggerValue === 'function') {
      api.setTriggerValue('event', data);
    }
  } catch (error) {
    console.error('Zeta event gönderilemedi:', error);
  }
}

let compact = false;
function applyComponentArgs(args) {
  compact = !!(args && args.compact);
  const shell = root.querySelector('.sn-zeta-root');
  if (shell) shell.classList.toggle('compact', compact);
}
'''
    script = script[:protocol_start] + replacement + script[protocol_end:]

    # Aynı bileşen rerun sırasında tekrar kurulmaz; yalnızca argümanları güncellenir.
    script = r'''export default function(component) {
  const root = component.parentElement;
  root.__snZetaComponent = component;
  if (root.__snZetaInitialized && typeof root.__snZetaRender === 'function') {
    root.__snZetaRender(component.data || {});
    return;
  }
''' + script + r'''
  root.__snZetaRender = applyComponentArgs;
  root.__snZetaInitialized = true;
  applyComponentArgs(component.data || {});
  return () => {
    try { closeMic(); } catch (error) {}
    try { if (raf) cancelAnimationFrame(raf); } catch (error) {}
    try { if (root.__snZetaRender) root.__snZetaRender = null; } catch (error) {}
    root.__snZetaInitialized = false;
  };
}
'''

    if "window.parent.postMessage" in script or "streamlit:componentReady" in script:
        raise ValueError("Zeta ana arayüzünde eski iframe iletişim kodu kaldı.")
    if "document.getElementById" in script or "document.body" in script:
        raise ValueError("Zeta ana arayüzünde belge-global DOM seçicisi kaldı.")
    if not re.search(r"function\s+enterAwake\s*\(", script):
        raise ValueError("Zeta ana arayüzünde enterAwake işleyicisi eksik.")
    if not re.search(r"function\\s+closeMic\\s*\\(", script):
        raise ValueError("Zeta ana arayüzünde closeMic işleyicisi eksik.")
    if "window.__zeta" in script:
        raise ValueError("Zeta ana arayüzünde eski global mikrofon dışa aktarımı kaldı.")
    return body, style, script


def _player_assets() -> tuple[str, str, str]:
    style, body, script = _read_document(_PLAYER_ROOT / "index.html")
    body = f'<div class="sn-zeta-player-root">{body}</div>'
    style = re.sub(r"\bhtml\s*,\s*body", ".sn-zeta-player-root", style)
    style = re.sub(r"(?<![\w.-])body(?=\s*\{)", ".sn-zeta-player-root", style)
    style = ":host{display:block;width:100%;min-width:0}\n" + style

    script = script.replace(
        "const bar=document.getElementById('bar'), statusEl=document.getElementById('status'), action=document.getElementById('action');",
        "const bar=root.querySelector('#bar'), statusEl=root.querySelector('#status'), action=root.querySelector('#action');",
    )
    script = re.sub(
        r"function setHeight\(h\)\{.*?\}\n",
        "",
        script,
        count=1,
        flags=re.S,
    )
    script = script.replace("if(!payload){setHeight(0);return}", "if(!payload)return")
    script = script.replace(" setHeight(44);", "")

    protocol_start = script.find("window.addEventListener('message'")
    protocol_end = script.find("</script>")
    if protocol_start < 0:
        # script_matches içeriği </script> olmadan gelir; son protocol marker'ı ararız.
        protocol_end = script.find("window.parent.postMessage")
        protocol_start = script.rfind("window.addEventListener", 0, protocol_end)
    if protocol_start < 0:
        raise ValueError("Zeta oynatıcısının eski iframe iletişim bölümü bulunamadı.")

    # Oynatıcı dosyasında iletişim dinleyicisi ve componentReady bildirimi sondadır.
    # Eski iletişim dinleyicilerinden önceki ses oynatma fonksiyonlarını koru;
    # bileşen başına render çağrısı aşağıdaki V2 wrapper içinde yalnızca bir kez yapılır.
    script = script[:protocol_start]
    script = script.replace(
        "let currentId=null,lastPayload=null,audio=null,objectUrl=null,channel=null;",
        "let currentId=null,lastPayload=null,audio=null,objectUrl=null,channel=null;",
    )
    script = script.replace(
        "const bar=root.querySelector('#bar'), statusEl=root.querySelector('#status'), action=root.querySelector('#action');",
        "const bar=root.querySelector('#bar'), statusEl=root.querySelector('#status'), action=root.querySelector('#action');",
    )

    script = r'''export default function(component) {
  const root = component.parentElement;
  if (root.__snZetaPlayerInitialized && typeof root.__snZetaPlayerRender === 'function') {
    root.__snZetaPlayerRender((component.data || {}).payload || null);
    return;
  }
''' + script + r'''
  root.__snZetaPlayerRender = render;
  root.__snZetaPlayerInitialized = true;
  render((component.data || {}).payload || null);
  return () => {
    try { stopAll(); } catch (error) {}
    try { if (channel) channel.close(); } catch (error) {}
    root.__snZetaPlayerInitialized = false;
    root.__snZetaPlayerRender = null;
  };
}
'''

    if "window.parent.postMessage" in script or "streamlit:componentReady" in script:
        raise ValueError("Zeta oynatıcısında eski iframe iletişim kodu kaldı.")
    if "document.getElementById" in script:
        raise ValueError("Zeta oynatıcısında belge-global DOM seçicisi kaldı.")
    return body, style, script


@st.cache_resource(show_spinner=False)
def _register_main_component():
    html, css, js = _main_assets()
    factory = getattr(getattr(st.components, "v2", None), "component", None)
    if not callable(factory):
        raise RuntimeError("Streamlit Components v2 bulunamadı. Streamlit 1.69 veya üzeri gerekir.")
    return factory(
        name="spektral_zeta_v3",
        html=html,
        css=css,
        js=js,
    )


@st.cache_resource(show_spinner=False)
def _register_player_component():
    html, css, js = _player_assets()
    factory = getattr(getattr(st.components, "v2", None), "component", None)
    if not callable(factory):
        raise RuntimeError("Streamlit Components v2 bulunamadı. Streamlit 1.69 veya üzeri gerekir.")
    return factory(
        name="spektral_zeta_player_v2",
        html=html,
        css=css,
        js=js,
    )


def render_main(data: dict, *, compact: bool):
    component = _register_main_component()
    return component(
        data=data,
        key="zeta_component_v3",
        on_event_change=lambda: None,
        width="stretch",
        height=278 if compact else 870,
    )


def render_player(data: dict | None):
    component = _register_player_component()
    return component(
        data={"payload": data},
        key="zeta_player_v2",
        width="stretch",
        height=44,
    )
