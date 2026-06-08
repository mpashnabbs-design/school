from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import httpx
from django.conf import settings

from ai_engine.services.ai_providers import AIProviderConfig, get_extractor_chain, get_validator_chain

logger = logging.getLogger(__name__)


class AIClientError(Exception):
    pass


def _should_failover(exc: Exception) -> bool:
    if isinstance(exc, httpx.TimeoutException):
        return True
    if isinstance(exc, httpx.ConnectError):
        return True
    msg = str(exc).lower()
    markers = (
        '429', 'rate limit', 'محدود', '502', '503', '504',
        'timeout', 'timed out', 'connection', 'connect',
        '401', 'نامعتبر', 'unauthorized',
        'overloaded', 'capacity', 'temporarily',
    )
    return any(m in msg for m in markers)


class AIClient:
    """Single-provider chat client."""

    def __init__(self, config: AIProviderConfig):
        self.config = config
        self.api_key = config.api_key
        self.base_url = config.base_url
        self.model = config.model
        self.timeout = config.timeout
        self.provider = config.provider
        self.label = config.label

    @property
    def enabled(self) -> bool:
        return self.config.usable

    def chat(self, system: str, user: str, *, temperature: float = 0.2, max_attempts: int = 4) -> str:
        if not self.enabled:
            raise AIClientError(f'{self.label}: API key تنظیم نشده.')

        if self.provider == 'apifreellm':
            return self._chat_apifreellm(system, user, max_attempts=max_attempts)
        return self._chat_openai(system, user, temperature=temperature, max_attempts=max_attempts)

    def _headers(self) -> dict[str, str]:
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }
        if self.provider == 'openrouter':
            referer = getattr(settings, 'AI_OPENROUTER_REFERER', '') or 'http://localhost:8000'
            title = getattr(settings, 'AI_OPENROUTER_TITLE', '') or 'School-Ai'
            headers['HTTP-Referer'] = referer
            headers['X-OpenRouter-Title'] = title
        return headers

    def _chat_apifreellm(self, system: str, user: str, *, max_attempts: int) -> str:
        message = (
            f'دستور سیستم:\n{system.strip()}\n\n'
            f'---\n\n'
            f'{user.strip()}'
        )
        payload = {'message': message}
        if self.model:
            payload['model'] = self.model
        url = f'{self.base_url}/chat'

        last_error: Exception | None = None
        for attempt in range(max_attempts):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(url, json=payload, headers=self._headers())
                    if response.status_code == 429 and attempt < max_attempts - 1:
                        time.sleep(21)
                        continue
                    response.raise_for_status()
                    data = response.json()
                    if not data.get('success', True):
                        raise AIClientError(
                            data.get('error') or data.get('message') or 'پاسخ AI ناموفق بود.'
                        )
                    text = (data.get('response') or '').strip()
                    if not text:
                        raise AIClientError('پاسخ خالی از ApiFreeLLM دریافت شد.')
                    return text
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning('ApiFreeLLM error [%s]: %s', self.label, exc)
                if getattr(exc, 'response', None) and exc.response.status_code == 429:
                    if attempt < max_attempts - 1:
                        time.sleep(21)
                        continue
                raise AIClientError(f'خطا در ApiFreeLLM ({self.label}): {exc}') from exc

        raise AIClientError(f'خطا در ApiFreeLLM ({self.label}): {last_error}')

    def _chat_openai(self, system: str, user: str, *, temperature: float, max_attempts: int) -> str:
        payload = {
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': user},
            ],
            'temperature': temperature,
        }
        url = f'{self.base_url}/chat/completions'

        last_error: Exception | None = None
        for attempt in range(max_attempts):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(url, json=payload, headers=self._headers())
                    if response.status_code == 401:
                        raise AIClientError(
                            f'توکن نامعتبر ({self.label}) — API key را بررسی کنید.'
                        )
                    if response.status_code == 429:
                        if attempt < max_attempts - 1:
                            retry_after = 15
                            try:
                                meta = response.json().get('error', {}).get('metadata', {})
                                retry_after = int(meta.get('retry_after_seconds') or retry_after)
                            except (TypeError, ValueError, json.JSONDecodeError):
                                pass
                            time.sleep(min(max(retry_after, 5), 60))
                            continue
                        raise AIClientError(
                            f'محدودیت نرخ 429 ({self.label}) — {self.provider}'
                        )
                    if response.status_code in {502, 503, 504} and attempt < max_attempts - 1:
                        time.sleep(8)
                        continue
                    response.raise_for_status()
                    data = response.json()
                    return data['choices'][0]['message']['content'].strip()
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning('AI API error [%s/%s]: %s', self.label, self.provider, exc)
                status = getattr(getattr(exc, 'response', None), 'status_code', None)
                if status in {429, 502, 503, 504} and attempt < max_attempts - 1:
                    time.sleep(12)
                    continue
                raise AIClientError(f'خطا در AI ({self.label}/{self.provider}): {exc}') from exc

        raise AIClientError(f'خطا در AI ({self.label}): {last_error}')

    def chat_json(self, system: str, user: str, *, max_attempts: int = 4) -> Any:
        raw = self.chat(system, user, max_attempts=max_attempts)
        raw = re.sub(r'^```(?:json)?\s*', '', raw.strip())
        raw = re.sub(r'\s*```$', '', raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r'\[[\s\S]*\]', raw)
            if match:
                return json.loads(match.group(0))
            raise AIClientError(
                'AI پاسخ JSON معتبر نداد — دوباره استخراج کنید.'
            ) from None


class FailoverAIClient:
    """Try primary AI, then backup providers on rate-limit / outage."""

    def __init__(self, chain: list[AIProviderConfig] | None = None):
        self.chain = chain or get_extractor_chain()

    @property
    def enabled(self) -> bool:
        return any(cfg.usable for cfg in self.chain)

    def _attempts_per_provider(self) -> int:
        return 2 if len(self.chain) > 1 else 4

    def chat(self, system: str, user: str, *, temperature: float = 0.2) -> str:
        if not self.enabled:
            raise AIClientError(
                'هیچ AI فعال نیست — AI_API_KEY یا AI_BACKUP_* را در .env تنظیم کنید.'
            )

        attempts = self._attempts_per_provider()
        errors: list[str] = []
        for idx, cfg in enumerate(self.chain):
            if not cfg.usable:
                continue
            client = AIClient(cfg)
            try:
                text = client.chat(system, user, temperature=temperature, max_attempts=attempts)
                if idx > 0:
                    logger.info(
                        'AI failover: using %s (%s) after %d failed provider(s)',
                        cfg.label, cfg.provider, idx,
                    )
                return text
            except Exception as exc:
                if _should_failover(exc) and idx < len(self.chain) - 1:
                    logger.warning(
                        'AI provider %s (%s) failed, trying next: %s',
                        cfg.label, cfg.provider, exc,
                    )
                    errors.append(f'{cfg.provider}: {exc}')
                    continue
                raise

        summary = ' | '.join(errors[:3]) if errors else 'نامشخص'
        raise AIClientError(
            f'همه سرویس‌های AI ناموفق شدند — {summary}. '
            'AI_BACKUP_* را در .env اضافه کنید یا چند دقیقه بعد تلاش کنید.'
        )

    def chat_json(self, system: str, user: str) -> Any:
        if not self.enabled:
            raise AIClientError('هیچ AI فعال نیست.')

        attempts = self._attempts_per_provider()
        errors: list[str] = []
        for idx, cfg in enumerate(self.chain):
            if not cfg.usable:
                continue
            client = AIClient(cfg)
            try:
                return client.chat_json(system, user, max_attempts=attempts)
            except AIClientError as exc:
                if _should_failover(exc) and idx < len(self.chain) - 1:
                    logger.warning('AI JSON failover from %s: %s', cfg.label, exc)
                    errors.append(f'{cfg.provider}: {exc}')
                    continue
                raise

        summary = ' | '.join(errors[:3]) if errors else 'نامشخص'
        raise AIClientError(f'همه AIها ناموفق: {summary}')


def get_ai_client() -> FailoverAIClient:
    return FailoverAIClient(get_extractor_chain())


def get_validator_client() -> FailoverAIClient:
    return FailoverAIClient(get_validator_chain())
