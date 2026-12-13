"""Runtime settings from the environment (never hard-coded; secrets live in .env / the vault)."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() == "true"


@dataclass(frozen=True)
class Settings:
    litellm_base_url: str
    litellm_api_key: str
    litellm_model_tier: str
    langfuse_enabled: bool
    langfuse_host: str
    langfuse_public_key: str
    langfuse_secret_key: str
    reflexion_max_rounds: int
    reflexion_token_cap: int
    advisory_enabled: bool
    credit_live: bool
    screen_entity_url: str
    autonomy_enabled: bool
    # kill-switch for the fully-autonomous agent (model decides); OFF default
    agent_autonomous: bool
    # live guideline RAG (pgvector). Empty -> guidelines disabled (offline gate cites nothing).
    database_url: str
    embed_model: str
    # live filed-accounts (INPI/RNE). Empty -> no financial factor (fixtures used offline).
    financials_url: str
    financials_token: str

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            litellm_base_url=os.getenv("LITELLM_BASE_URL", ""),
            litellm_api_key=os.getenv("LITELLM_API_KEY", ""),
            litellm_model_tier=os.getenv("LITELLM_MODEL_TIER", "tier-premium"),
            langfuse_enabled=_flag("LANGFUSE_ENABLED"),
            langfuse_host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
            langfuse_public_key=os.getenv("LANGFUSE_PUBLIC_KEY", ""),
            langfuse_secret_key=os.getenv("LANGFUSE_SECRET_KEY", ""),
            reflexion_max_rounds=int(os.getenv("REFLEXION_MAX_ROUNDS", "2")),
            reflexion_token_cap=int(os.getenv("REFLEXION_TOKEN_CAP", "6000")),
            advisory_enabled=_flag("ADVISORY_ENABLED"),
            credit_live=_flag("CREDIT_LIVE"),
            screen_entity_url=os.getenv("SCREEN_ENTITY_URL", ""),
            autonomy_enabled=_flag("AUTONOMY_ENABLED"),
            agent_autonomous=_flag("AGENT_AUTONOMOUS"),
            database_url=os.getenv("DATABASE_URL", ""),
            embed_model=os.getenv("EMBED_MODEL", "embed"),
            financials_url=os.getenv("FINANCIALS_URL", ""),
            financials_token=os.getenv("FINANCIALS_TOKEN", ""),
        )

    @property
    def has_litellm(self) -> bool:
        return bool(self.litellm_base_url)
