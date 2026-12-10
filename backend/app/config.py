"""Configuração lida do ambiente (.env). Ver docs/configuracao.md."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> raiz do repositório (no contêiner: /app)
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore",
                                      protected_namespaces=())

    # Chaves de API (o LLM sai do nome do modelo: claude-* usa a Anthropic, o resto a OpenAI)
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    deepgram_api_key: str | None = None
    deepinfra_api_key: str | None = None
    groq_api_key: str | None = None

    # Voz
    stt_provider: Literal["deepgram", "groq", "local"] = "deepgram"
    tts_provider: Literal["deepinfra", "local"] = "local"
    kokoro_base_url: str = "http://kokoro:8880/v1"
    whisper_server_url: str = "http://host.docker.internal:8080"
    stt_termos_tecnicos: bool = True  # keyterm da Deepgram com config/termos_tecnicos.txt (+US$ 0,0013/min)
    stt_termos_extras: str = ""  # nomes seus, separados por vírgula (empresas, projetos)
    deepinfra_tts_base_url: str = "https://api.deepinfra.com/v1"
    deepinfra_tts_model: str = "hexgrad/Kokoro-82M"
    voz_emma: str = "af_heart"
    voz_david: str = "am_michael"
    voz_sarah: str = "af_sarah"
    voz_velocidade: float = 0.9

    # Modelos
    model_persona: str = "gpt-6.1-terra"
    model_avaliacao: str = "gpt-6.1-sol"
    model_rapido: str = "gpt-6-luna"

    # Orçamento
    monthly_budget_usd: float = 10.0
    budget_warn_fraction: float = 0.8
    timezone: str = "America/Fortaleza"

    # Infraestrutura
    database_url: str = "postgresql+psycopg://tutor:tutor@localhost:5433/tutor"
    checkpointer: Literal["postgres", "memory"] = "postgres"
    prompts_dir: Path = REPO_ROOT / "prompts"
    config_dir: Path = REPO_ROOT / "config"
    data_dir: Path = REPO_ROOT / "data"

    @property
    def checkpointer_dsn(self) -> str:
        """DSN no formato do psycopg (sem o "+psycopg" do SQLAlchemy), para o checkpointer do LangGraph."""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
