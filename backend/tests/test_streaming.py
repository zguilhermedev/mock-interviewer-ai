import asyncio
import time

from app.fluency_summary import media_fluencia
from app.latency import resumo
from app.voice.base import Speech
from app.voice.streaming import Canal, FalaEmStreaming


class SocketFalso:
    def __init__(self):
        self.enviados = []

    async def send_json(self, data):
        self.enviados.append(data)


class VozFalsa:
    """Sintetiza com atraso maior para a primeira frase, para provar que a ordem do áudio se mantém."""

    def __init__(self, falhar=False):
        self.falhar = falhar
        self.chamadas = 0

    async def speak(self, text, persona, sessao_id):
        self.chamadas += 1
        if self.falhar:
            return None
        await asyncio.sleep(0.05 if text.startswith("Hi") else 0.0)
        return Speech(audio=text.encode(), mime="audio/mpeg", characters=len(text), provider="deepinfra-kokoro")


def _rodar(coro):
    return asyncio.run(coro)


def test_texto_ao_vivo_e_audio_na_ordem_das_frases():
    async def cenario():
        sock = SocketFalso()
        fala = FalaEmStreaming(Canal(sock), VozFalsa(), "emma", 1, time.perf_counter())
        for pedaco in ["Hi Guilherme, thanks ", "for joining today. ", "Tell me about ", "a project you led."]:
            await fala.on_token(pedaco)
        await fala.terminar(["ignorado porque houve streaming"])
        return sock.enviados, fala

    enviados, fala = _rodar(cenario())
    tokens = "".join(m["texto"] for m in enviados if m["tipo"] == "token")
    assert tokens == "Hi Guilherme, thanks for joining today. Tell me about a project you led."
    audios = [m for m in enviados if m["tipo"] == "audio"]
    assert [a["seq"] for a in audios] == [1, 2]
    import base64
    assert base64.b64decode(audios[0]["dados"]).decode().startswith("Hi Guilherme")
    assert fala.primeiro_token_ms is not None and fala.primeiro_audio_ms is not None
    assert fala.provedor_tts == "deepinfra-kokoro"


def test_sem_streaming_fala_o_texto_completo_no_fim():
    async def cenario():
        sock = SocketFalso()
        voz = VozFalsa()
        fala = FalaEmStreaming(Canal(sock), voz, "david", 1, time.perf_counter())
        await fala.terminar(["Thanks. That's all for today."])
        return sock.enviados, voz

    enviados, voz = _rodar(cenario())
    assert "".join(m["texto"] for m in enviados if m["tipo"] == "token").strip() == "Thanks. That's all for today."
    assert voz.chamadas >= 1 and any(m["tipo"] == "audio" for m in enviados)


def test_tts_fora_avisa_uma_vez_e_para_de_tentar_no_turno():
    async def cenario():
        sock = SocketFalso()
        canal = Canal(sock)
        voz = VozFalsa(falhar=True)
        fala = FalaEmStreaming(canal, voz, "david", 1, time.perf_counter())
        await fala.on_token("First sentence is here. ")
        await asyncio.sleep(0.01)
        await fala.on_token("Second sentence is here. Third one too. ")
        await fala.terminar([])
        # Segundo turno na mesma conexão: não repete o aviso.
        fala2 = FalaEmStreaming(canal, voz, "david", 1, time.perf_counter())
        await fala2.on_token("Another turn sentence. ")
        await fala2.terminar([])
        return sock.enviados

    enviados = _rodar(cenario())
    assert sum(1 for m in enviados if m["tipo"] == "aviso") == 1
    assert not any(m["tipo"] == "audio" for m in enviados)


def test_sem_voz_so_texto():
    async def cenario():
        sock = SocketFalso()
        fala = FalaEmStreaming(Canal(sock), None, "david", 1, time.perf_counter())
        await fala.on_token("Only text here. ")
        await fala.terminar([])
        return sock.enviados

    assert [m["tipo"] for m in _rodar(cenario())] == ["token"]


def test_resumo_de_latencia():
    linhas = [{"stt_ms": 400, "primeiro_token_ms": 900, "primeiro_audio_ms": ms, "total_ms": ms + 2000}
              for ms in (1500, 2500, 3000, 4000)] + [{"stt_ms": None, "primeiro_token_ms": 800,
                                                       "primeiro_audio_ms": None, "total_ms": 1200}]
    r = resumo(linhas)
    assert r["turnos"] == 5
    assert r["primeiro_audio_ms"] == {"mediana": 2750, "p90": 4000}
    assert r["dentro_da_meta"] == 0.75
    assert r["stt_ms"]["mediana"] == 400


def test_resumo_de_latencia_vazio():
    assert resumo([])["primeiro_audio_ms"] is None


def test_media_fluencia_ponderada_pela_duracao():
    turnos = [{"duracao_s": 60, "palavras_por_minuto": 120, "fillers_por_minuto": 2, "pausas_longas": 1},
              {"duracao_s": 30, "palavras_por_minuto": 90, "fillers_por_minuto": 8, "pausas_longas": 3},
              {"duracao_s": None, "palavras_por_minuto": None}]
    m = media_fluencia(turnos)
    assert m == {"respostas_faladas": 2, "minutos_falados": 1.5, "palavras_por_minuto": 110.0,
                 "fillers_por_minuto": 4.0, "pausas_longas": 4}
    assert media_fluencia([{"duracao_s": None}]) is None


def test_aviso_de_tts_diz_o_motivo_e_volta_a_avisar_depois_que_a_voz_voltou():
    class VozInstavel(VozFalsa):
        def __init__(self):
            super().__init__()
            self.ultima_falha_tts = "DeepInfra: sem saldo na conta"
            self.respostas = [None, "ok", None]

        async def speak(self, text, persona, sessao_id):
            r = self.respostas.pop(0)
            return None if r is None else Speech(audio=b"x", mime="audio/mpeg", characters=1, provider="local")

    async def cenario():
        sock = SocketFalso()
        canal = Canal(sock)
        voz = VozInstavel()
        for _ in range(3):  # turno 1 falha, turno 2 fala, turno 3 falha de novo
            fala = FalaEmStreaming(canal, voz, "emma", 1, time.perf_counter())
            await fala.on_token("One sentence here. ")
            await fala.terminar([])
        return sock.enviados

    avisos = [m for m in _rodar(cenario()) if m["tipo"] == "aviso"]
    assert len(avisos) == 2
    assert avisos[0]["codigo"] == "tts" and "sem saldo" in avisos[0]["mensagem"]


def test_kokoro_local_sintetiza_uma_frase_por_vez_na_ordem():
    class VozSequencial(VozFalsa):
        sintese_sequencial = True

        def __init__(self):
            super().__init__()
            self.ativas = 0
            self.pico = 0

        async def speak(self, text, persona, sessao_id):
            self.ativas += 1
            self.pico = max(self.pico, self.ativas)
            await asyncio.sleep(0.01)
            self.ativas -= 1
            return Speech(audio=text.encode(), mime="audio/wav", characters=len(text), provider="local")

    async def cenario():
        sock = SocketFalso()
        voz = VozSequencial()
        fala = FalaEmStreaming(Canal(sock), voz, "emma", 1, time.perf_counter())
        await fala.on_token("Thank you for sharing that, Guilherme. Tell me about the migration. What went wrong? ")
        await fala.terminar([])
        return sock.enviados, voz

    enviados, voz = _rodar(cenario())
    assert voz.pico == 1
    import base64
    textos = [base64.b64decode(m["dados"]).decode() for m in enviados if m["tipo"] == "audio"]
    assert textos[0] == "Thank you for sharing that,"
    assert textos[1:] == ["Guilherme. Tell me about the migration.", "What went wrong?"]


def test_tempos_por_papel():
    from app.latency import tempos_por_papel

    linhas = [("decidir", {"ms": 900}), ("decidir", {"ms": 1100}), ("persona", {"ms": 2000}), ("analise", {}),
              (None, {"ms": 5})]
    assert tempos_por_papel(linhas) == {"decidir": 1000, "persona": 2000}
