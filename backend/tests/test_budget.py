from datetime import date
from pathlib import Path

import pytest

from app.budget.guard import (
    BudgetLevel,
    can_start_session,
    evaluate,
    month_start,
    persona_model,
    prefer_local_voice,
)
from app.budget.pricing import Pricing, UnknownPriceError
from app.providers import openai_effort, openai_max_tokens, provider_for

PRECOS = Path(__file__).resolve().parents[2] / "config" / "precos.yaml"


@pytest.fixture(scope="module")
def precos() -> Pricing:
    return Pricing.load(PRECOS)


def test_custo_de_llm_com_cache(precos):
    # Sonnet 5.5: US$ 2 entrada, 10 saída, 0,10 leitura de cache (por milhão)
    custo = precos.llm_cost("claude-sonnet-5-5", input_tokens=1_000_000, output_tokens=100_000,
                            cache_read_tokens=2_000_000)
    assert custo == pytest.approx(2 + 1 + 0.2)


def test_modelo_sem_preco_falha_em_vez_de_custar_zero(precos):
    with pytest.raises(UnknownPriceError):
        precos.llm_cost("modelo-inventado", input_tokens=1, output_tokens=1)


def test_custo_de_stt_por_minuto_e_minimo_cobrado(precos):
    assert precos.stt_cost("deepgram-nova-3", 60) == pytest.approx(0.0048)
    # Groq cobra no mínimo 10 s por pedido
    assert precos.stt_cost("groq-whisper-large-v3-turbo", 2) == pytest.approx(10 / 3600 * 0.04)
    assert precos.stt_cost("local", 600) == 0


def test_custo_de_tts_por_caractere(precos):
    assert precos.tts_cost("deepinfra-kokoro", 1_000_000) == pytest.approx(0.99)
    assert precos.tts_cost("local", 5000) == 0


def test_estimativa_mensal_do_doc_cabe_no_teto(precos):
    entrevista = (precos.llm_cost("claude-sonnet-5-5", input_tokens=24_000, output_tokens=3_000,
                                  cache_read_tokens=96_000)
                  + precos.llm_cost("claude-haiku-5-5", input_tokens=60_000, output_tokens=12_000)
                  + precos.llm_cost("claude-sonnet-5-5", input_tokens=20_000, output_tokens=4_000))
    voz = precos.stt_cost("deepgram-nova-3", 430 * 60) + precos.tts_cost("deepinfra-kokoro", 160_000)
    assert 22 * entrevista + voz < 10


@pytest.mark.parametrize(("gasto", "nivel"), [
    (0, BudgetLevel.OK), (7.99, BudgetLevel.OK), (8.0, BudgetLevel.WARN), (9.99, BudgetLevel.WARN),
    (10.0, BudgetLevel.BLOCKED), (12, BudgetLevel.BLOCKED),
])
def test_niveis_do_orcamento(gasto, nivel):
    assert evaluate(gasto, 10.0, 0.8).level is nivel


def test_consequencias_de_cada_nivel():
    ok, aviso, bloqueado = evaluate(1, 10), evaluate(8.5, 10), evaluate(10, 10)
    assert persona_model(ok, "sonnet", "haiku") == "sonnet"
    assert persona_model(aviso, "sonnet", "haiku") == "haiku"
    assert not prefer_local_voice(ok) and prefer_local_voice(aviso)
    assert can_start_session(aviso) and not can_start_session(bloqueado)
    assert evaluate(3, 10).remaining == 7


def test_inicio_do_mes_no_fuso_do_usuario():
    inicio = month_start(date(2026, 12, 9), "America/Fortaleza")
    assert inicio.isoformat() == "2026-12-01T00:00:00-03:00"


def test_provedor_sai_do_nome_do_modelo():
    assert provider_for("claude-sonnet-5-5") == "anthropic"
    assert provider_for("gpt-6.1-terra") == "openai"


def test_raciocinio_da_openai_por_papel():
    assert openai_effort("persona") == "none" and openai_max_tokens("persona", 400) == 400
    # o Sol não aceita "none"; papéis com raciocínio ganham folga de tokens de saída
    assert openai_effort("avaliacao") == "medium" and openai_max_tokens("avaliacao", 4000) == 12000


def test_estimativa_mensal_com_openai_cabe_no_teto(precos):
    entrevista = (precos.llm_cost("gpt-6.1-terra", input_tokens=24_000, output_tokens=3_000, cache_read_tokens=96_000)
                  + precos.llm_cost("gpt-6-luna", input_tokens=60_000, output_tokens=20_000)
                  + precos.llm_cost("gpt-6.1-sol", input_tokens=30_000, output_tokens=10_000))
    voz = precos.stt_cost("deepgram-nova-3", 430 * 60) + precos.tts_cost("deepinfra-kokoro", 160_000)
    assert entrevista < 0.25
    assert 22 * entrevista + voz < 10
