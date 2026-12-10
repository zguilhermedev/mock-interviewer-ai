from app.learning.rules import (
    MAX_CARTOES_POR_SESSAO,
    RegraExistente,
    casar_sem_llm,
    coletar_erros,
    conteudo_cartao,
    escolher_para_cartao,
    normalizar,
)


def _erro(trecho, correcao, tipo="Tempo verbal", explicacao="Use present perfect com since."):
    return {"trecho": trecho, "correcao": correcao, "tipo": tipo, "explicacao": explicacao}


def test_normalizar_ignora_acento_pontuacao_e_espacos():
    assert normalizar("  Preposição:  'depend ON'! ") == "preposicao depend on"


def test_coletar_erros_achata_em_ordem_e_tira_repetidos():
    analises = [
        (10, {"erros": [_erro("I work here since 2020", "I've worked here since 2020")]}),
        (11, None),
        (12, {"erros": [_erro("I work here since 2020.", "I've worked here since 2020"),
                        _erro("depends of", "depends on", "Preposição", "Depend pede on.")]}),
    ]
    erros = coletar_erros(analises)
    assert [(e.turno_id, e.trecho) for e in erros] == [(10, "I work here since 2020"), (12, "depends of")]


def test_coletar_erros_descarta_correcao_igual_ao_trecho_e_campos_vazios():
    analises = [(1, {"erros": [_erro("It is fine", "it is fine."), _erro("", "x"), _erro("x", "")]})]
    assert coletar_erros(analises) == []


def test_casar_sem_llm_so_casa_regra_identica():
    existentes = [RegraExistente(id=7, tipo="Tempo verbal", regra="Use present perfect com since.", vezes=2)]
    erros = coletar_erros([(1, {"erros": [_erro("I work since 2020", "I've worked since 2020"),
                                          _erro("depends of", "depends on", "Preposição", "Depend pede on.")]})])
    assert casar_sem_llm(erros, existentes) == [(7, "Use present perfect com since."), (None, "Depend pede on.")]


def test_escolher_para_cartao_poe_reincidentes_primeiro_e_respeita_limite():
    candidatos = [(f"nova:{i}", False) for i in range(10)] + [("id:3", True)]
    escolhidas = escolher_para_cartao(candidatos)
    assert escolhidas[0] == "id:3"
    assert len(escolhidas) == MAX_CARTOES_POR_SESSAO


def test_escolher_para_cartao_nao_repete():
    assert escolher_para_cartao([("a", False), ("a", False), ("b", True)]) == ["b", "a"]


def test_conteudo_cartao():
    c = conteudo_cartao("Preposição", "Depend pede on.", "it depends of the load", "it depends on the load")
    assert c["tipo"] == "ingles" and c["modelo"] == "it depends on the load"
    assert "depends of" in c["pergunta"] and c["pontos"] == ["Depend pede on."]
