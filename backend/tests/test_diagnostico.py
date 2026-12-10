from app.voice.diagnostico import motivo, resumir_falha


def test_motivos_comuns():
    assert motivo('TTS deepinfra-kokoro respondeu 402: {"detail":{"error":"You need positive balance"}}') == \
        "sem saldo na conta"
    assert motivo("TTS local indisponível em http://host.docker.internal:8880/v1/audio/speech: All connection "
                  "attempts failed") == "desligado ou fora do ar"
    assert motivo("401 Unauthorized") == "chave recusada"
    assert motivo("ReadTimeout") == "não respondeu a tempo"


def test_resumo_com_nomes_amigaveis():
    erros = {"deepinfra-kokoro": "respondeu 402: positive balance", "local": "All connection attempts failed"}
    assert resumir_falha("tts", erros) == "DeepInfra: sem saldo na conta; Kokoro local: desligado ou fora do ar"
    assert resumir_falha("stt", {"local": "connection refused"}) == "whisper-server local: desligado ou fora do ar"
    assert resumir_falha("tts", {}) == "nenhum provedor configurado no .env"
