from app.interview.topic import conversa_do_tema, diretriz_followup, perguntas_do_tema

MSGS = [
    {"papel": "entrevistador", "texto": "Hi! Tell me about yourself."},
    {"papel": "candidato", "texto": "I'm a backend engineer."},
    {"papel": "entrevistador", "texto": "Why do you want to leave your current job?"},
    {"papel": "candidato", "texto": "I want growth."},
    {"papel": "entrevistador", "texto": "Could you give me a specific example?"},
    {"papel": "candidato", "texto": "Not really."},
]


def test_conversa_e_perguntas_so_do_tema_atual():
    assert perguntas_do_tema(MSGS, 2) == ["Why do you want to leave your current job?",
                                         "Could you give me a specific example?"]
    texto = conversa_do_tema(MSGS, 2)
    assert texto.startswith("Interviewer: Why do you want") and texto.endswith("Candidate: Not really.")
    assert "Tell me about yourself" not in texto


def test_diretriz_lista_o_que_nao_repetir_e_o_angulo():
    d = diretriz_followup("what the candidate learned from the migration", perguntas_do_tema(MSGS, 2))
    assert "Ask about this specific angle: what the candidate learned from the migration." in d
    assert "- Could you give me a specific example?" in d
    assert "do NOT repeat or rephrase" in d


def test_diretriz_sem_angulo_da_opcoes():
    assert "a specific example" in diretriz_followup("", [])
