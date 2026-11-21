"""Adapter gọi LLM API theo chuẩn OpenAI-compatible và hậu kiểm bằng Pydantic."""

from __future__ import annotations

import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

DEFAULT_SUGGESTION_STATUS = "Chờ duyệt"

T = TypeVar("T", bound=BaseModel)


class LlmIntegrationError(RuntimeError):
    """Lỗi tích hợp dịch vụ AI đã được chuẩn hóa an toàn, không lộ khóa API."""


def parse_and_validate_llm_json(raw_json: str, schema_cls: type[T]) -> T:
    """Phân tích chuỗi JSON từ LLM và kiểm tra chặt bằng khuôn Pydantic."""
    if not isinstance(raw_json, str) or not raw_json.strip():
        raise LlmIntegrationError("Phản hồi JSON từ dịch vụ AI bị rỗng.")
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise LlmIntegrationError(
            "Phản hồi từ dịch vụ AI không đúng định dạng JSON."
        ) from exc

    try:
        return schema_cls.model_validate(parsed)
    except ValidationError as exc:
        raise LlmIntegrationError(
            "Dữ liệu từ dịch vụ AI không khớp khuôn kiểm tra yêu cầu."
        ) from exc


def request_llm_json(
    system_prompt: str,
    user_prompt: str,
    schema_cls: type[T],
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
) -> T:
    """Gọi endpoint chat/completions ở chế độ JSON và xác thực kết quả bằng Pydantic."""
    s = settings if settings is not None else get_settings()
    if not s.AI_API_KEY.strip():
        raise LlmIntegrationError("Chưa cấu hình khóa API cho dịch vụ AI.")

    url = f"{s.AI_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {s.AI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": s.AI_MODEL,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        with httpx.Client(
            timeout=s.AI_TIMEOUT_SECONDS,
            transport=transport,
            follow_redirects=False,
        ) as client:
            response = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        raise LlmIntegrationError("Hết thời gian chờ khi kết nối dịch vụ AI.") from exc
    except httpx.HTTPError as exc:
        raise LlmIntegrationError("Không thể kết nối tới dịch vụ AI.") from exc

    if not (200 <= response.status_code < 300):
        raise LlmIntegrationError(
            f"Dịch vụ AI trả về lỗi phản hồi (HTTP {response.status_code})."
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise LlmIntegrationError(
            "Phản hồi từ dịch vụ AI không đọc được dưới dạng JSON."
        ) from exc

    try:
        choices = data["choices"]
        if not isinstance(choices, list) or not choices:
            raise KeyError("choices")
        content = choices[0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LlmIntegrationError(
            "Phản hồi từ dịch vụ AI thiếu nội dung kết quả hợp lệ."
        ) from exc

    return parse_and_validate_llm_json(content, schema_cls)
