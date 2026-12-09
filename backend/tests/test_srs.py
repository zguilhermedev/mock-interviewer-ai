from datetime import date, timedelta

import pytest

from app.srs import EstadoCartao, avaliar, desfazer, montar_fila, proxima_caixa

HOJE = date(2026, 12, 9)


@pytest.mark.parametrize(("caixa", "nota", "esperada"), [
    (3, "errei", 1), (3, "parcial", 2), (1, "parcial", 1), (3, "bom", 4), (5, "bom", 5),
    (3, "facil", 5), (4, "facil", 5),
])
def test_proxima_caixa_segue_o_srs_original(caixa, nota, esperada):
    assert proxima_caixa(caixa, nota) == esperada


def test_avaliar_agenda_pela_caixa_e_conta_erros():
    e = EstadoCartao(caixa=2, proxima=HOJE)
    avaliar(e, "bom", HOJE)
    assert (e.caixa, e.proxima) == (3, HOJE + timedelta(days=7))
    for _ in range(3):
        avaliar(e, "errei", HOJE)
    assert e.caixa == 1 and e.erros == 3 and e.dificil


def test_desfazer_volta_caixa_data_e_erro():
    e = EstadoCartao(caixa=3, proxima=HOJE)
    avaliar(e, "errei", HOJE)
    desfazer(e)
    assert (e.caixa, e.proxima, e.erros, e.historico) == (3, HOJE, 0, [])
    with pytest.raises(ValueError):
        desfazer(e)


def test_fila_vencidos_primeiro_e_limite_de_novos():
    atrasado = EstadoCartao(caixa=2, proxima=HOJE - timedelta(days=3))
    avaliar(atrasado, "bom", HOJE - timedelta(days=10))
    atrasado.proxima = HOJE - timedelta(days=3)
    vence_hoje = EstadoCartao(caixa=1, proxima=HOJE)
    avaliar(vence_hoje, "errei", HOJE - timedelta(days=1))
    vence_hoje.proxima = HOJE
    futuro = EstadoCartao(caixa=3)
    avaliar(futuro, "bom", HOJE)
    novos = [(f"n{i}", EstadoCartao()) for i in range(6)]
    suspenso = EstadoCartao(suspenso=True)
    cartoes = [("hoje", vence_hoje), ("atrasado", atrasado), ("futuro", futuro), ("susp", suspenso), *novos]
    # "futuro" foi estudado hoje pela primeira vez: conta como novo do dia (limite 4 -> sobram 3)
    assert montar_fila(cartoes, HOJE, n=12, novos=4) == ["atrasado", "hoje", "n0", "n1", "n2"]
    assert montar_fila(cartoes, HOJE, n=1, novos=4) == ["atrasado"]
