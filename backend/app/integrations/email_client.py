"""Adapter gửi email cảnh báo qua HTTP Email API (Brevo, Google Apps Script, Resend)."""

from __future__ import annotations

from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import BaseModel

from app.config import Settings, get_settings

DEFAULT_BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
DEFAULT_RESEND_API_URL = "https://api.resend.com/emails"
SUPPORTED_EMAIL_PROVIDERS = frozenset({"brevo", "apps_script", "resend"})
ALLOWED_APPS_SCRIPT_REDIRECT_HOSTS = frozenset(
    {"script.google.com", "script.googleusercontent.com"}
)
ALLOWED_APPS_SCRIPT_REDIRECT_CODES = frozenset({301, 302, 303})
MAX_APPS_SCRIPT_REDIRECTS = 5


class EmailSendResult(BaseModel):
    """Kết quả chuẩn hóa sau mỗi lần gửi email cảnh báo."""

    sent: bool
    provider: str
    detail: str


def send_email_alert(
    subject: str,
    html_body: str,
    to_email: str | None = None,
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
) -> EmailSendResult:
    """Gửi email cảnh báo đồng bộ qua HTTP API mà không làm lộ khóa bí mật."""
    s = settings if settings is not None else get_settings()
    provider = s.EMAIL_PROVIDER.strip().lower() or "none"
    recipient = (to_email or s.EMAIL_ALERT_TO).strip()

    if provider == "none":
        return EmailSendResult(
            sent=False,
            provider="none",
            detail="Chức năng gửi email đang tắt.",
        )

    if provider not in SUPPORTED_EMAIL_PROVIDERS:
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Nhà cung cấp email không được hỗ trợ.",
        )

    if not s.EMAIL_API_KEY.strip():
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Chưa cấu hình khóa API gửi email.",
        )

    if not recipient:
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Chưa cấu hình địa chỉ email người nhận.",
        )

    if provider == "apps_script" and not s.EMAIL_API_URL.strip():
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Chưa cấu hình địa chỉ Web App cho Google Apps Script.",
        )

    try:
        if provider == "brevo":
            url = s.EMAIL_API_URL.strip() or DEFAULT_BREVO_API_URL
            headers = {
                "api-key": s.EMAIL_API_KEY,
                "accept": "application/json",
                "content-type": "application/json",
            }
            payload = {
                "sender": {"email": s.EMAIL_FROM},
                "to": [{"email": recipient}],
                "subject": subject,
                "htmlContent": html_body,
            }
            with httpx.Client(
                timeout=s.EMAIL_TIMEOUT_SECONDS,
                transport=transport,
                follow_redirects=False,
            ) as client:
                response = client.post(url, headers=headers, json=payload)

            if 200 <= response.status_code < 300:
                return EmailSendResult(
                    sent=True,
                    provider=provider,
                    detail="sent",
                )
            return EmailSendResult(
                sent=False,
                provider=provider,
                detail=f"Dịch vụ Brevo từ chối yêu cầu gửi email (HTTP {response.status_code}).",
            )

        if provider == "apps_script":
            url = s.EMAIL_API_URL.strip()
            payload = {
                "token": s.EMAIL_API_KEY,
                "to": recipient,
                "subject": subject,
                "htmlBody": html_body,
            }
            with httpx.Client(
                timeout=s.EMAIL_TIMEOUT_SECONDS,
                transport=transport,
                follow_redirects=False,
            ) as client:
                response = client.post(url, json=payload)
                redirects = 0
                while response.status_code in ALLOWED_APPS_SCRIPT_REDIRECT_CODES:
                    if redirects >= MAX_APPS_SCRIPT_REDIRECTS:
                        return EmailSendResult(
                            sent=False,
                            provider=provider,
                            detail="Google Apps Script chuyển hướng quá số lần cho phép.",
                        )
                    location = response.headers.get("location", "").strip()
                    if not location:
                        return EmailSendResult(
                            sent=False,
                            provider=provider,
                            detail="Google Apps Script chuyển hướng nhưng thiếu đích Location.",
                        )
                    next_url = urljoin(str(response.request.url), location)
                    parsed_next = urlsplit(next_url)
                    hostname = (parsed_next.hostname or "").lower()
                    if (
                        parsed_next.scheme.lower() != "https"
                        or hostname not in ALLOWED_APPS_SCRIPT_REDIRECT_HOSTS
                    ):
                        return EmailSendResult(
                            sent=False,
                            provider=provider,
                            detail="Google Apps Script chuyển hướng tới địa chỉ không được phép.",
                        )
                    response = client.get(next_url)
                    redirects += 1

                if response.status_code in {307, 308}:
                    return EmailSendResult(
                        sent=False,
                        provider=provider,
                        detail=(
                            "Từ chối chuyển hướng không an toàn từ Google Apps Script "
                            f"(HTTP {response.status_code})."
                        ),
                    )

            if not (200 <= response.status_code < 300):
                return EmailSendResult(
                    sent=False,
                    provider=provider,
                    detail=(
                        "Google Apps Script phản hồi lỗi khi gửi email "
                        f"(HTTP {response.status_code})."
                    ),
                )
            try:
                body = response.json()
            except ValueError:
                return EmailSendResult(
                    sent=False,
                    provider=provider,
                    detail="Google Apps Script trả về nội dung không phải JSON hợp lệ.",
                )
            if isinstance(body, dict) and (
                body.get("ok") is True or body.get("success") is True
            ):
                return EmailSendResult(
                    sent=True,
                    provider=provider,
                    detail="Đã gửi email cảnh báo qua Google Apps Script.",
                )
            return EmailSendResult(
                sent=False,
                provider=provider,
                detail="Google Apps Script không xác nhận gửi email thành công.",
            )

        # provider == "resend"
        url = s.EMAIL_API_URL.strip() or DEFAULT_RESEND_API_URL
        headers = {
            "Authorization": f"Bearer {s.EMAIL_API_KEY}",
            "content-type": "application/json",
        }
        payload = {
            "from": s.EMAIL_FROM,
            "to": [recipient],
            "subject": subject,
            "html": html_body,
        }
        with httpx.Client(
            timeout=s.EMAIL_TIMEOUT_SECONDS,
            transport=transport,
            follow_redirects=False,
        ) as client:
            response = client.post(url, headers=headers, json=payload)

        if 200 <= response.status_code < 300:
            return EmailSendResult(
                sent=True,
                provider=provider,
                detail="sent",
            )
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail=f"Dịch vụ Resend từ chối yêu cầu gửi email (HTTP {response.status_code}).",
        )
    except httpx.TimeoutException:
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Hết thời gian chờ khi kết nối dịch vụ gửi email.",
        )
    except httpx.HTTPError:
        return EmailSendResult(
            sent=False,
            provider=provider,
            detail="Không thể kết nối tới dịch vụ gửi email.",
        )
