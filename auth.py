"""Firebase email/password + optional Google OAuth authentication flow."""
from __future__ import annotations
import base64, hashlib, hmac, re, secrets, time
from pathlib import Path
from urllib.parse import urlencode
import requests
import streamlit as st
from streamlit.components.v1 import declare_component
from config import secret, secret_list
from database import get_profile, update_profile, save_subject_records
from mailer import mail_configured, send_code, send_welcome

IDENTITY_URL = "https://identitytoolkit.googleapis.com/v1"
TOKEN_URL = "https://securetoken.googleapis.com/v1/token"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

ERRORS = {
    "EMAIL_EXISTS": "Bu e-posta ile zaten hesap var. Giriş yapmayı deneyin.",
    "OPERATION_NOT_ALLOWED": "Firebase Authentication içinde E-posta/Şifre giriş yöntemini etkinleştirin.",
    "INVALID_PASSWORD": "E-posta veya şifre hatalı.",
    "EMAIL_NOT_FOUND": "Bu e-posta ile kayıtlı hesap bulunamadı.",
    "INVALID_LOGIN_CREDENTIALS": "E-posta veya şifre hatalı.",
    "WEAK_PASSWORD": "Şifre en az 6 karakter olmalı.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Çok fazla deneme yapıldı. Bir süre sonra tekrar deneyin.",
    "INVALID_API_KEY": "Firebase API anahtarı geçersiz.",
    "API_KEY_INVALID": "Firebase API anahtarı geçersiz.",
    "INVALID_EMAIL": "Geçerli bir e-posta adresi girin.",
    "USER_DISABLED": "Bu hesap devre dışı bırakılmış.",
    "MISSING_PASSWORD": "Şifre girin.",
    "INVALID_ID_TOKEN": "Oturum geçersiz. Lütfen yeniden giriş yapın.",
    "TOKEN_EXPIRED": "Oturum süresi doldu. Lütfen yeniden giriş yapın.",
}


def api_key() -> str:
    key = secret("FIREBASE_API_KEY")
    if not key:
        raise RuntimeError("FIREBASE_API_KEY Streamlit Secrets bölümünde tanımlı değil.")
    return key


def _post(url: str, payload: dict, headers: dict | None = None) -> dict:
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        data = response.json() if response.content else {}
    except requests.RequestException as exc:
        raise RuntimeError("Firebase sunucusuna ulaşılamadı. İnternet bağlantısını kontrol edin.") from exc
    except ValueError:
        data = {}
    if not response.ok:
        raw = str(data.get("error", {}).get("message", "AUTH_ERROR"))
        code = raw.split(" : ")[0].strip()
        raise RuntimeError(ERRORS.get(code, f"Firebase kimlik doğrulama hatası: {raw}"))
    return data


def google_sign_in(google_id_token: str) -> dict:
    """Exchange Google Identity Services ID token for a Firebase session."""
    token = str(google_id_token or "").strip()
    if not token or len(token) > 12000:
        raise ValueError("Google oturum belirteci geçersiz.")
    request_uri = secret("APP_URL", "https://spektralnabiz.streamlit.app")
    if not request_uri.startswith(("https://", "http://localhost")):
        request_uri = "https://spektralnabiz.streamlit.app"
    post_body = urlencode({"id_token": token, "providerId": "google.com"})
    return _post(
        f"{IDENTITY_URL}/accounts:signInWithIdp?key={api_key()}",
        {"requestUri": request_uri, "postBody": post_body,
         "returnIdpCredential": True, "returnSecureToken": True},
    )


@st.cache_resource(show_spinner=False)
def _google_component(directory: str):
    folder = Path(directory).expanduser().resolve()
    if not folder.is_dir() or not (folder / "index.html").is_file():
        raise FileNotFoundError("Google giriş bileşeni bulunamadı.")
    return declare_component("spektral_google_login", path=str(folder))


def _render_google_login() -> None:
    # Accept the documented key and common aliases; keep the value in Streamlit Secrets only.
    client_id = (
        secret("GOOGLE_OAUTH_CLIENT_ID")
        or secret("GOOGLE_CLIENT_ID")
        or secret("GOOGLE_WEB_CLIENT_ID")
    )
    if not client_id:
        st.caption("Google ile giriş etkinleştirilmemiş. E-posta ve şifre ile devam edebilirsiniz.")
        return
    folder = Path(__file__).resolve().parent / "google_auth"
    try:
        component = _google_component(str(folder))
        result = component(client_id=client_id, default=None, key="spektral_google_login")
    except Exception as exc:
        st.caption(f"Google giriş arayüzü açılamadı ({type(exc).__name__}); e-posta ile giriş kullanılabilir.")
        return
    if not isinstance(result, dict) or not result.get("credential"):
        return
    event_id = str(result.get("event_id", ""))
    if not event_id or event_id == st.session_state.get("google_login_last_event"):
        return
    st.session_state.google_login_last_event = event_id
    try:
        response = google_sign_in(result["credential"])
        _finish_login(response)
        st.rerun()
    except Exception as exc:
        st.error(f"Google girişi tamamlanamadı: {exc}")


# ---------------------------------------------------------------- e-posta / şifre
def email_sign_up(email, password):
    return _post(f"{IDENTITY_URL}/accounts:signUp?key={api_key()}",
                 {"email": email, "password": password, "returnSecureToken": True})


def email_sign_in(email, password):
    return _post(f"{IDENTITY_URL}/accounts:signInWithPassword?key={api_key()}",
                 {"email": email, "password": password, "returnSecureToken": True})


def send_verification_email(id_token: str) -> None:
    _post(f"{IDENTITY_URL}/accounts:sendOobCode?key={api_key()}",
          {"requestType": "VERIFY_EMAIL", "idToken": id_token}, headers={"X-Firebase-Locale": "tr"})


def send_password_reset(email: str) -> None:
    _post(f"{IDENTITY_URL}/accounts:sendOobCode?key={api_key()}",
          {"requestType": "PASSWORD_RESET", "email": email}, headers={"X-Firebase-Locale": "tr"})


def lookup_user(id_token: str) -> dict:
    data = _post(f"{IDENTITY_URL}/accounts:lookup?key={api_key()}", {"idToken": id_token})
    users = data.get("users") or []
    if not users:
        raise RuntimeError("Kullanıcı bulunamadı.")
    return users[0]


def refresh_session(refresh_token: str) -> dict:
    try:
        response = requests.post(f"{TOKEN_URL}?key={api_key()}",
                                 data={"grant_type": "refresh_token", "refresh_token": refresh_token}, timeout=15)
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise RuntimeError("Oturum yenilenemedi.") from exc
    if not response.ok:
        raise RuntimeError("Oturum süresi doldu. Lütfen yeniden giriş yapın.")
    return {"idToken": data["id_token"], "refreshToken": data["refresh_token"],
            "expiresIn": data.get("expires_in", "3600"), "localId": data.get("user_id", "")}


# ---------------------------------------------------------------- e-posta doğrulama kodu için imzalama yardımcıları
def _sign_key() -> bytes:
    """Require a private server secret for newly issued email-verification signatures.

    Firebase Web API keys and OAuth client IDs are public identifiers; using them as an
    HMAC key would let a client forge its own verified profile marker.
    """
    configured = secret("AUTH_SIGNING_SECRET")
    if not configured or configured.startswith("GENERATE_") or len(configured) < 32:
        raise RuntimeError(
            "E-posta koduyla doğrulama için en az 32 karakterlik özel AUTH_SIGNING_SECRET gerekir. "
            "Bu değer yoksa Firebase e-posta doğrulama bağlantısı kullanılır."
        )
    return configured.encode("utf-8")


def _legacy_sign_key() -> bytes | None:
    """Only verify signatures from the previous version; never issue new signatures with public keys."""
    legacy = secret("GOOGLE_CLIENT_SECRET") or secret("GOOGLE_WEB_CLIENT_SECRET")
    if not legacy:
        return None
    return (legacy + "|" + secret("FIREBASE_API_KEY") + "|spektral-oauth").encode("utf-8")


def _verified_signature_matches(uid: str, email: str, stored_sig: str) -> bool:
    candidates: list[bytes] = []
    try:
        candidates.append(_sign_key())
    except RuntimeError:
        pass
    legacy = _legacy_sign_key()
    if legacy and legacy not in candidates:
        candidates.append(legacy)
    for key in candidates:
        expected = _b64(hmac.new(key, f"verified|{uid}|{email.lower()}".encode(), hashlib.sha256).digest())
        if hmac.compare_digest(str(stored_sig), expected):
            return True
    return False


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


# ---------------------------------------------------------------- Gmail ile doğrulama kodu (sunucu tarafı, imzalı)
OTP_SLOT = 600          # kod 10 dk'lık dilimlerle üretilir; geçerli dilim + bir önceki kabul edilir (10–20 dk)
MAX_CODE_TRIES = 5


def _otp(uid: str, email: str, slot: int) -> str:
    digest = hmac.new(_sign_key(), f"otp|{uid}|{email.lower()}|{slot}".encode(), hashlib.sha256).hexdigest()
    return f"{int(digest[:10], 16) % 1_000_000:06d}"


def _code_valid(uid: str, email: str, code: str) -> bool:
    slot = int(time.time() // OTP_SLOT)
    return any(hmac.compare_digest(code.strip(), _otp(uid, email, sl)) for sl in (slot, slot - 1))


def _verified_sig(uid: str, email: str) -> str:
    """Sunucu sırrıyla imzalı 'doğrulandı' kaydı; istemci sırrı bilmediğinden sahte üretemez."""
    return _b64(hmac.new(_sign_key(), f"verified|{uid}|{email.lower()}".encode(), hashlib.sha256).digest())


def _verified_by_code(uid: str, email: str, token: str) -> bool:
    sig = get_profile(uid, token).get("verified_sig", "")
    return bool(sig) and _verified_signature_matches(uid, email, str(sig))


def _send_verification(res: dict) -> str:
    """Doğrulama gönderir. Gmail yapılandırıldıysa kod (resmi gönderici), değilse Firebase bağlantısı. Dönüş: 'code' | 'link'."""
    if mail_configured():
        try:
            send_code(res["email"], _otp(res["localId"], res["email"], int(time.time() // OTP_SLOT)), res.get("displayName", ""))
            return "code"
        except Exception as exc:
            st.session_state.auth_notice = f"Gmail ile kod gönderilemedi ({exc}); Firebase bağlantısı kullanılıyor."
    send_verification_email(res["idToken"])
    return "link"


# ---------------------------------------------------------------- oturum
def admin_email_allowed(email: str) -> bool:
    """Admin rolü yalnızca Secrets'te listelenen ve Firebase'de doğrulanmış e-postalara verilir."""
    return str(email or "").strip().lower() in set(secret_list("ADMIN_EMAILS"))


def _set_user(result: dict) -> None:
    email = str(result.get("email", "")).strip().lower()
    st.session_state.auth_user = {"uid": result["localId"], "email": email,
                                  "name": result.get("displayName", ""), "photo": result.get("photoUrl", ""),
                                  "is_admin": admin_email_allowed(email)}
    st.session_state.auth_token = result["idToken"]
    st.session_state.refresh_token = result.get("refreshToken", "")
    st.session_state.auth_expires_at = time.time() + max(120, int(result.get("expiresIn", 3600)) - 120)
    st.session_state.pop("auth_pending", None)


def ensure_fresh_token() -> None:
    """Firebase kimlik jetonu 1 saat geçerlidir; süresi dolmadan yenilenir (aksi halde veri tabanı çağrıları sessizce 401 verir)."""
    if not st.session_state.get("auth_user"):
        return
    if time.time() < st.session_state.get("auth_expires_at", 0):
        return
    try:
        _set_user_tokens(refresh_session(st.session_state.get("refresh_token", "")))
    except RuntimeError:
        synced = logout()
        notice = "Oturum süresi doldu. Lütfen yeniden giriş yapın."
        if not synced:
            notice += " Firebase'e ulaşamayan EKG kayıtları aynı UID için yerel bekleyen kayıt olarak korundu."
        st.session_state.auth_notice = notice
        st.rerun()


def _set_user_tokens(result: dict) -> None:
    st.session_state.auth_token = result["idToken"]
    st.session_state.refresh_token = result["refreshToken"]
    st.session_state.auth_expires_at = time.time() + max(120, int(result.get("expiresIn", 3600)) - 120)


def logout() -> bool:
    """Çıkıştan önce bekleyen EKG kayıtlarını buluta yazar; başarısızsa UID bazında korur."""
    user = st.session_state.get("auth_user") or {}
    uid = str(user.get("uid") or "")
    records = st.session_state.get("subject_records", [])
    pending = bool(st.session_state.get("records_sync_pending"))
    synced = True

    if pending and uid and isinstance(records, list) and records:
        try:
            save_subject_records(
                uid,
                [row for row in records if isinstance(row, dict)],
                st.session_state.get("auth_token"),
            )
        except Exception as exc:
            synced = False
            pending_map = st.session_state.get("pending_subject_records_by_uid", {})
            if not isinstance(pending_map, dict):
                pending_map = {}
            pending_map[uid] = [dict(row) for row in records if isinstance(row, dict)]
            st.session_state["pending_subject_records_by_uid"] = pending_map
            notice = (
                "Bazı EKG kayıtları Firebase'e gönderilemedi. Kayıtlar bu tarayıcı oturumunda "
                "hesabınızla ilişkilendirilerek korundu; aynı hesapla yeniden girişte otomatik eşitleme denenecek. "
                f"Ayrıntı: {str(exc)[:180]}"
            )
        else:
            pending_map = st.session_state.get("pending_subject_records_by_uid", {})
            if isinstance(pending_map, dict):
                pending_map.pop(uid, None)
    else:
        notice = ""

    for key in list(st.session_state.keys()):
        if key.startswith("auth_") or key in (
            "refresh_token", "subject_records", "record_seq", "stream_buffer",
            "last_seq_seen", "last_payload", "last_packet_fingerprint",
            "frequency_lab_experiment", "frequency_lab_phase", "records_sync_pending",
            "subject_records_owner_uid", "subject_records_loaded", "subject_records_load_failed",
            "subject_records_retry_at", "records_save_retry_at",
            "phys_change_alert_latched",
            "zeta_self_report_text", "zeta_self_report_result",
            "history_selected_index", "compare_record_a", "compare_record_b", "compare_group",
            "emotion_map_group", "emotion_map_source",
            "user_elevenlabs_api_key", "user_elevenlabs_voice_id",
            "zeta_voice_api_input", "zeta_voice_id_input",
            "sn_spotify_user_token", "sn_spotify_owner_uid",
            "sn_spotify_firebase_token", "sn_spotify_restore_checked_uid",
        ):
            st.session_state.pop(key, None)

    if not synced:
        st.session_state["auth_notice"] = notice
    return synced


def _welcome_once(uid: str, email: str, name: str, token: str) -> None:
    """Doğrulanmış ilk girişte, yapılandırıldıysa Gmail SMTP ile hoş geldiniz e-postası gönderir."""
    if not mail_configured():
        return
    try:
        if get_profile(uid, token).get("welcomed"):
            return
        send_welcome(email, name, secret("APP_URL"))
        update_profile(uid, token, {"welcomed": True, "welcomed_at": int(time.time())})
    except Exception as exc:   # e-posta hatası girişi engellememeli
        st.session_state.auth_notice = f"Hoş geldiniz e-postası gönderilemedi: {exc}"


def _finish_login(result: dict) -> bool:
    """E-posta doğrulanmışsa oturumu açar; değilse doğrulama ekranına yönlendirir. True = oturum açıldı."""
    email = result.get("email", "")
    verified = result.get("emailVerified")
    if verified is None or not result.get("photoUrl"):
        info = lookup_user(result["idToken"])
        verified = bool(info.get("emailVerified")) if verified is None else verified
        result.setdefault("displayName", info.get("displayName", ""))
        result["photoUrl"] = result.get("photoUrl") or info.get("photoUrl", "")
    if not verified:
        verified = _verified_by_code(result["localId"], email, result["idToken"])
    if verified:
        _set_user(result)
        _welcome_once(result["localId"], email, result.get("displayName", ""), result["idToken"])
        return True
    pend = st.session_state.get("auth_pending") or {}
    st.session_state.auth_pending = {"email": email, "result": result, "sent_at": pend.get("sent_at", 0),
                                     "mode": pend.get("mode", ""), "tries": 0}
    return False


def _render_pending() -> None:
    pend = st.session_state.auth_pending
    res = pend["result"]
    if not pend.get("mode"):                          # ilk gösterimde doğrulamayı otomatik gönder
        try:
            pend["mode"], pend["sent_at"] = _send_verification(res), time.time()
        except Exception as exc:
            pend["mode"] = "link"
            st.error(str(exc))
    code_mode = pend["mode"] == "code"
    how = ("adresine <b>6 haneli bir doğrulama kodu</b> gönderildi. Kodu aşağıya girin." if code_mode else
           "adresine bir <b>doğrulama bağlantısı</b> gönderildi. Bağlantıya tıkladıktan sonra aşağıdaki düğmeye basın.")
    safe_email = escape(str(pend.get("email", "")))
    st.markdown(f"""<div class="auth-shell"><div class="auth-kicker">S P E K T R A L&nbsp; N A B I Z</div>
    <div class="auth-heading" style="font-family:'Cormorant Garamond',Georgia,serif!important;font-style:normal!important;font-weight:400!important;">E-postanızı doğrulayın</div>
    <div class="auth-sub"><b>{safe_email}</b> {how}<br>Gelen kutusunda yoksa Spam/Önemsiz klasörünü kontrol edin.</div></div>""",
                unsafe_allow_html=True)
    if st.session_state.get("auth_notice"):
        st.warning(st.session_state.pop("auth_notice"))
    _, center, _ = st.columns([1.3, 1.0, 1.3])
    with center:
        with st.container(border=True):
            if code_mode:
                code = st.text_input("Doğrulama kodu", max_chars=6, key="verify_code", placeholder="123456")
                if st.button("Doğrula", type="primary", width="stretch", key="verify_code_btn"):
                    pend["tries"] = pend.get("tries", 0) + 1
                    if pend["tries"] > MAX_CODE_TRIES:
                        st.error("Çok fazla hatalı deneme. Yeni kod isteyin.")
                    elif _code_valid(res["localId"], pend["email"], code):
                        try:
                            update_profile(res["localId"], res["idToken"], {"verified_sig": _verified_sig(res["localId"], pend["email"]),
                                                                          "verified_at": int(time.time())})
                        except Exception as exc:
                            st.error(f"Doğrulama kaydedilemedi: {exc}")
                        else:
                            _set_user(res)
                            _welcome_once(res["localId"], pend["email"], res.get("displayName", ""), res["idToken"])
                            st.rerun()
                    else:
                        st.error("Kod hatalı veya süresi dolmuş.")
            else:
                if st.button("Doğruladım, devam et", type="primary", width="stretch", key="verify_continue"):
                    try:
                        if lookup_user(res["idToken"]).get("emailVerified"):
                            fresh = {**res, **refresh_session(res["refreshToken"])}
                            _set_user(fresh)
                            _welcome_once(res["localId"], res.get("email", ""), res.get("displayName", ""), fresh["idToken"])
                            st.rerun()
                        else:
                            st.warning("E-posta henüz doğrulanmadı. Bağlantıya tıkladığınızdan emin olun ve birkaç saniye sonra tekrar deneyin.")
                    except Exception as exc:
                        st.error(str(exc))
            wait = int(60 - (time.time() - pend.get("sent_at", 0)))
            if st.button("Yeniden gönder" + (f" ({wait} sn)" if wait > 0 else ""), width="stretch",
                         disabled=wait > 0, key="verify_resend"):
                try:
                    pend["mode"], pend["sent_at"], pend["tries"] = _send_verification(res), time.time(), 0
                    st.success("Doğrulama yeniden gönderildi.")
                except Exception as exc:
                    st.error(str(exc))
            if st.button("Başka bir hesapla giriş yap", width="stretch", key="verify_cancel"):
                st.session_state.pop("auth_pending", None)
                st.rerun()


def render_auth_gate():
    # Google OAuth is optional; absent configuration keeps email/password fully usable.
    if st.session_state.get("auth_user"):
        # Secrets'teki admin izni değiştirildiyse eski oturumun rolü bir sonraki çalıştırmada yenilenir.
        current = st.session_state.auth_user
        current["is_admin"] = admin_email_allowed(current.get("email", ""))
        return True
    if st.session_state.get("auth_notice"):
        st.warning(st.session_state.pop("auth_notice"))
    if st.session_state.get("auth_pending"):
        _render_pending()
        return False

    st.markdown("""
    <div class="auth-shell">
      <div class="auth-kicker">S P E K T R A L&nbsp; N A B I Z</div>
      <div class="auth-heading" style="font-family:'Cormorant Garamond',Georgia,serif!important;font-style:normal!important;font-weight:400!important;">Hoş geldiniz</div>
      <div class="auth-sub">Araştırma alanınıza güvenli şekilde devam edin.</div>
    </div>
    """, unsafe_allow_html=True)
    _, center, _ = st.columns([1.3, 1.0, 1.3])
    with center:
        with st.container(border=True):
            st.divider()
            tab1, tab2, tab3 = st.tabs(["Giriş yap", "Hesap oluştur", "Admin"])
            with tab1:
                email = st.text_input("E-posta", key="login_email", placeholder="ornek@eposta.com")
                password = st.text_input("Şifre", type="password", key="login_password")
                if st.button("Giriş yap", type="primary", width="stretch", key="login_submit"):
                    if not email.strip() or not password:
                        st.warning("E-posta ve şifre alanlarını doldurun.")
                    else:
                        try:
                            _finish_login(email_sign_in(email.strip().lower(), password))
                            st.rerun()        # oturum açıldıysa uygulamayı, değilse doğrulama ekranını göster
                        except Exception as exc:
                            st.error(str(exc))
                with st.expander("Şifremi unuttum"):
                    reset_mail = st.text_input("Kayıtlı e-posta", key="reset_email")
                    if st.button("Sıfırlama bağlantısı gönder", key="reset_submit", width="stretch"):
                        if not EMAIL_RE.match(reset_mail.strip()):
                            st.warning("Geçerli bir e-posta adresi girin.")
                        else:
                            try:
                                send_password_reset(reset_mail.strip().lower())
                                st.success("Bu adres kayıtlıysa şifre sıfırlama bağlantısı gönderildi.")
                            except Exception as exc:
                                st.error(str(exc))
            with tab2:
                new_email = st.text_input("E-posta adresi", key="signup_email", placeholder="ornek@eposta.com")
                new_password = st.text_input("Şifre (en az 6 karakter)", type="password", key="signup_password")
                st.caption("Hesabınızı kullanabilmek için e-posta adresinize gönderilen kodla (veya bağlantıyla) adresinizi doğrulamanız gerekir.")
                if st.button("Hesap oluştur", type="primary", width="stretch", key="signup_submit"):
                    if len(new_password) < 6:
                        st.warning("Şifre en az 6 karakter olmalı.")
                    elif not EMAIL_RE.match(new_email.strip()):
                        st.warning("Geçerli bir e-posta adresi girin.")
                    else:
                        try:
                            res = email_sign_up(new_email.strip().lower(), new_password)
                            st.session_state.auth_pending = {"email": res.get("email", new_email.strip()), "result": res,
                                                             "sent_at": 0, "mode": "", "tries": 0}
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
            with tab3:
                st.caption("Geliştirici hesabı, Firebase Authentication'da kayıtlı olmalı ve e-posta adresi Streamlit Secrets içindeki ADMIN_EMAILS listesinde bulunmalıdır.")
                admin_email = st.text_input("Admin e-posta adresi", key="admin_login_email", placeholder="gelistirici@ornek.com")
                admin_password = st.text_input("Admin şifresi", type="password", key="admin_login_password")
                if st.button("Giriş yap", type="primary", width="stretch", key="admin_login_submit"):
                    if not admin_email.strip() or not admin_password:
                        st.warning("Admin e-posta ve şifre alanlarını doldurun.")
                    elif not admin_email_allowed(admin_email):
                        st.error("Bu e-posta admin listesinde değil. ADMIN_EMAILS ayarını kontrol edin.")
                    else:
                        try:
                            result = email_sign_in(admin_email.strip().lower(), admin_password)
                            _finish_login(result)
                            if st.session_state.get("auth_user", {}).get("is_admin"):
                                st.rerun()
                            elif st.session_state.get("auth_pending"):
                                st.rerun()
                            else:
                                st.error("Admin oturumu doğrulanamadı.")
                        except Exception as exc:
                            st.error(str(exc))
            # Google girişi e-posta/şifre alanlarının altında, ikincil seçenek olarak gösterilir.
            _render_google_login()
            st.caption("Spektral Nabız · Araştırma ve eğitim prototipi")
    return False
