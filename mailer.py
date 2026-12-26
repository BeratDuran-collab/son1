"""Gmail SMTP ile marka uyumlu e-posta gönderimi (Gmail Uygulama Şifresi gerektirir)."""
from __future__ import annotations
import smtplib, ssl
from email.message import EmailMessage
from html import escape
from config import secret, PROJECT_TITLE

SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 465


def mail_configured() -> bool:
    return bool(secret("SMTP_USER") and secret("SMTP_APP_PASSWORD"))


def send_mail(to: str, subject: str, html: str, text: str) -> None:
    user = secret("SMTP_USER")
    password = secret("SMTP_APP_PASSWORD").replace(" ", "")   # Google şifreyi 4'lü gruplar halinde gösterir
    if not user or not password:
        raise RuntimeError("SMTP_USER / SMTP_APP_PASSWORD tanımlı değil.")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{secret('SMTP_FROM_NAME', PROJECT_TITLE)} <{user}>"
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=15) as smtp:
        smtp.login(user, password)
        smtp.send_message(msg)


def _shell(title: str, body_html: str) -> str:
    return f"""<!doctype html><html lang="tr"><head><link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;400;500;600;700&display=swap" rel="stylesheet"></head><body style="margin:0;background:#07080a;padding:28px 12px;font-family:'Cormorant Garamond',Georgia,serif">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center">
<table role="presentation" width="560" cellspacing="0" cellpadding="0" style="max-width:560px;background:#111316;border:1px solid #7b838d;border-radius:10px">
<tr><td style="padding:26px 30px 8px;text-align:center">
<div style="letter-spacing:.38em;font-size:11px;color:#b9c0c9">S P E K T R A L &nbsp; N A B I Z</div>
<div style="height:1px;margin:16px 0;background:linear-gradient(90deg,transparent,#d9dde3,transparent)"></div>
<div style="font-family:'Cormorant Garamond',Georgia,serif;font-size:26px;color:#f1f3f5;letter-spacing:.04em">{escape(title)}</div></td></tr>
<tr><td style="padding:10px 34px 28px;color:#c9ced5;font-size:14px;line-height:1.7">{body_html}</td></tr>
<tr><td style="padding:14px 30px 22px;text-align:center;font-size:11px;color:#7d858f;border-top:1px solid #2a2e33">
TÜBİTAK 2204-A · Araştırma ve eğitim prototipi. Tıbbi tanı, teşhis veya tedavi amacı taşımaz.</td></tr>
</table></td></tr></table></body></html>"""


def send_welcome(to: str, name: str = "", app_url: str = "") -> None:
    who = escape(name or to.split("@")[0])
    link = (f'<p style="text-align:center;margin:24px 0"><a href="{escape(app_url)}" style="background:#d5d9df;color:#0b0c0e;'
            f'text-decoration:none;padding:12px 26px;border-radius:5px;letter-spacing:.08em;font-size:12px">SİTEYE GİT</a></p>') if app_url else ""
    html = _shell("Hoş geldiniz", f"<p>Merhaba {who},</p><p>E-posta adresiniz doğrulandı ve <b>Spektral Nabız</b> hesabınız hazır. "
                  "Canlı EKG akışını izleyebilir, ölçümlerinizi kaydedebilir ve sesli asistanımız <b>Zeta</b> ile siteyi yönetebilirsiniz.</p>"
                  f"{link}<p style='font-size:12px;color:#8d95a0'>Bu hesabı siz oluşturmadıysanız bu iletiyi yok sayabilirsiniz.</p>")
    text = (f"Merhaba {name or to},\n\nE-posta adresiniz doğrulandı ve Spektral Nabız hesabınız hazır.\n"
            f"{app_url}\n\nBu hesabı siz oluşturmadıysanız bu iletiyi yok sayabilirsiniz.")
    send_mail(to, "Spektral Nabız'a hoş geldiniz", html, text)


def send_code(to: str, code: str, name: str = "") -> None:
    """E-posta doğrulama kodu (6 hane)."""
    who = escape(name or to.split("@")[0])
    spaced = " ".join(code)
    html = _shell("E-posta doğrulama", f"<p>Merhaba {who},</p><p><b>Spektral Nabız</b> hesabınızı etkinleştirmek için aşağıdaki doğrulama kodunu "
                  f"siteye girin. Kod yaklaşık 20 dakika geçerlidir.</p><p style='text-align:center;margin:26px 0;font-family:Georgia,serif;"
                  f"font-size:34px;letter-spacing:.35em;color:#f4f6f8;background:#1a1d21;border:1px solid #7b838d;border-radius:8px;padding:14px 0'>{spaced}</p>"
                  "<p style='font-size:12px;color:#8d95a0'>Bu doğrulamayı siz talep etmediyseniz bu iletiyi yok sayabilirsiniz; hesabınıza erişilmez.</p>")
    text = f"Spektral Nabız doğrulama kodunuz: {code}\nKod yaklaşık 20 dakika geçerlidir. Bu işlemi siz yapmadıysanız iletiyi yok sayın."
    send_mail(to, f"Spektral Nabız doğrulama kodunuz: {code}", html, text)
