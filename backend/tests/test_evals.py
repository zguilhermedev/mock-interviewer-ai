from app.evals.matching import avaliar_item, casam, resumir, sobreposicao


def test_sobreposicao_pelo_trecho_menor():
    assert sobreposicao("I help another", "I I help another general development to learn Go") == 1.0
    assert sobreposicao("depends of", "It depends on the load") == 1.0
    assert casam("these JavaScript microservices", "this JavaScript microservices")
    assert not casam("I teach him", "I show him how the framework works")
    assert not casam("I show him", "we use it to test")


def test_item_com_acerto_falso_positivo_e_erro_nao_achado():
    esperados = [{"trecho": "I work here since 2020"}, {"trecho": "depends of"}]
    previstos = [{"trecho": "I work here since 2020", "correcao": "I've worked here since 2020"},
                 {"trecho": "very engaged", "correcao": "highly engaged"}]
    r = avaliar_item("x", esperados, previstos)
    assert (r.previstos, r.previstos_certos, r.esperados_achados, r.denominador_recall) == (2, 1, 1, 2)
    assert r.falsos_positivos[0]["trecho"] == "very engaged"
    assert r.nao_achados == [{"trecho": "depends of"}]


def test_um_apontado_pode_cobrir_dois_esperados():
    esperados = [{"trecho": "I show him"}, {"trecho": "we use it to test"}]
    previstos = [{"trecho": "I show him how the framework we use it to test go and code works"}]
    r = avaliar_item("x", esperados, previstos)
    assert r.esperados_achados == 2 and r.previstos_certos == 1


def test_recall_limitado_a_8_por_resposta():
    esperados = [{"trecho": f"erro numero {i}"} for i in range(10)]
    previstos = [{"trecho": f"erro numero {i}"} for i in range(8)]
    r = avaliar_item("x", esperados, previstos)
    assert r.denominador_recall == 8 and r.esperados_achados == 8


def test_resumo_micro_e_respostas_sem_erro():
    rs = [avaliar_item("a", [], [{"trecho": "x y z"}]),  # corrigiu inglês certo
          avaliar_item("b", [], []),
          avaliar_item("c", [{"trecho": "depends of"}], [{"trecho": "depends of"}])]
    m = resumir(rs)
    assert m["precisao"] == 0.5 and m["recall"] == 1.0
    assert m["respostas_sem_erro"] == 2 and m["respostas_sem_erro_com_correcao"] == 1


def test_regras_da_persona():
    from app.evals.persona import checar_fala, checar_sessoes

    assert checar_fala("Thank you. Could you give me one example?") == []
    assert "2 perguntas na mesma fala" in checar_fala("Why? And how?")
    assert checar_fala(" ".join(["word"] * 70)) == ["70 palavras (limite 60)"]
    assert checar_fala(" ".join(["word"] * 70), abertura=True) == []
    assert checar_fala("Muito bem, obrigado.") == ["trecho em português"]
    r = checar_sessoes([{"sessao_id": 1, "ordem": 0, "texto": " ".join(["hi"] * 80) + "?"},
                        {"sessao_id": 1, "ordem": 2, "texto": "Why? How?"}])
    assert r["falas"] == 2 and r["dentro_das_regras"] == 0.5 and r["violacoes"][0]["ordem"] == 2
