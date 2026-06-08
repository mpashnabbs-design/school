"""AI provider configs and fallback chain from .env."""
from __future__ import annotations

import os
from dataclasses import dataclass

from django.conf import settings

PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    'apifreellm': {
        'base_url': 'https://apifreellm.com/api/v1',
        'model': 'apifreellm',
    },
    'openrouter': {
        'base_url': 'https://openrouter.ai/api/v1',
        'model': 'cognitivecomputations/dolphin-mistral-24b-venice-edition:free',
    },
    'puter': {
        'base_url': 'https://api.puter.com/puterai/openai/v1',
        'model': 'claude-sonnet-4-6',
    },
    'openai': {
        'base_url': 'https://api.openai.com/v1',
        'model': 'gpt-4o-mini',
    },
}


@dataclass(frozen=True)
class AIProviderConfig:
    label: str
    provider: str
    api_key: str
    base_url: str
    model: str
    timeout: int

    @property
    def usable(self) -> bool:
        if self.provider == 'apifreellm':
            return True
        return bool(self.api_key)


def _defaults(provider: str) -> tuple[str, str]:
    row = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS['openai'])
    return row['base_url'], row['model']


def _config_from_parts(
    *,
    label: str,
    provider: str,
    api_key: str = '',
    base_url: str = '',
    model: str = '',
    timeout: int | None = None,
) -> AIProviderConfig | None:
    provider = (provider or '').strip().lower()
    if not provider or provider == 'puter':
        return None
    default_base, default_model = _defaults(provider)
    return AIProviderConfig(
        label=label,
        provider=provider,
        api_key=(api_key or '').strip(),
        base_url=(base_url or default_base).rstrip('/'),
        model=(model or default_model).strip(),
        timeout=int(timeout or settings.AI_TIMEOUT),
    )


def _parse_compact_chain(raw: str) -> list[AIProviderConfig]:
    """Format: provider|key|base|model;provider2|key2||model2"""
    out: list[AIProviderConfig] = []
    for idx, entry in enumerate(raw.split(';'), start=1):
        entry = entry.strip()
        if not entry:
            continue
        parts = [p.strip() for p in entry.split('|')]
        provider = parts[0] if parts else ''
        api_key = parts[1] if len(parts) > 1 else ''
        base_url = parts[2] if len(parts) > 2 else ''
        model = parts[3] if len(parts) > 3 else ''
        cfg = _config_from_parts(
            label=f'backup-chain-{idx}',
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            model=model,
        )
        if cfg and cfg.usable:
            out.append(cfg)
    return out


def _parse_numbered_backups() -> list[AIProviderConfig]:
    out: list[AIProviderConfig] = []
    for i in range(1, 6):
        provider = os.getenv(f'AI_BACKUP_{i}_PROVIDER', '').strip()
        if not provider:
            continue
        cfg = _config_from_parts(
            label=f'backup-{i}',
            provider=provider,
            api_key=os.getenv(f'AI_BACKUP_{i}_API_KEY', ''),
            base_url=os.getenv(f'AI_BACKUP_{i}_BASE_URL', ''),
            model=os.getenv(f'AI_BACKUP_{i}_MODEL', ''),
            timeout=int(os.getenv(f'AI_BACKUP_{i}_TIMEOUT', '') or settings.AI_TIMEOUT),
        )
        if cfg and cfg.usable:
            out.append(cfg)
    return out


def _primary_config() -> AIProviderConfig:
    provider = settings.AI_PROVIDER.lower()
    default_base, default_model = _defaults(provider)
    return AIProviderConfig(
        label='primary',
        provider=provider,
        api_key=settings.AI_API_KEY,
        base_url=settings.AI_BASE_URL.rstrip('/'),
        model=settings.AI_MODEL,
        timeout=settings.AI_TIMEOUT,
    )


def _dedupe_chain(chain: list[AIProviderConfig]) -> list[AIProviderConfig]:
    seen: set[tuple[str, str, str, str]] = set()
    out: list[AIProviderConfig] = []
    for cfg in chain:
        key = (cfg.provider, cfg.api_key, cfg.base_url, cfg.model)
        if key in seen:
            continue
        seen.add(key)
        if cfg.usable:
            out.append(cfg)
    return out


def get_extractor_chain() -> list[AIProviderConfig]:
    chain = [_primary_config()]
    compact = os.getenv('AI_BACKUP_CHAIN', '').strip()
    if compact:
        chain.extend(_parse_compact_chain(compact))
    else:
        chain.extend(_parse_numbered_backups())
    return _dedupe_chain(chain)


def get_validator_chain() -> list[AIProviderConfig]:
    provider = (getattr(settings, 'AI_VALIDATOR_PROVIDER', '') or settings.AI_PROVIDER).lower()
    if getattr(settings, 'AI_VALIDATOR_API_KEY', '') or getattr(settings, 'AI_VALIDATOR_PROVIDER', ''):
        default_base, default_model = _defaults(provider)
        primary = AIProviderConfig(
            label='validator',
            provider=provider,
            api_key=getattr(settings, 'AI_VALIDATOR_API_KEY', '') or settings.AI_API_KEY,
            base_url=(
                getattr(settings, 'AI_VALIDATOR_BASE_URL', '') or settings.AI_BASE_URL
            ).rstrip('/'),
            model=getattr(settings, 'AI_VALIDATOR_MODEL', '') or settings.AI_MODEL,
            timeout=int(
                getattr(settings, 'AI_VALIDATOR_TIMEOUT', '') or settings.AI_TIMEOUT
            ),
        )
        chain = [primary] if primary.usable else []
    else:
        chain = []

    for cfg in get_extractor_chain():
        key = (cfg.provider, cfg.api_key, cfg.base_url, cfg.model)
        if not any(
            (c.provider, c.api_key, c.base_url, c.model) == key for c in chain
        ):
            chain.append(cfg)
    return _dedupe_chain(chain)
