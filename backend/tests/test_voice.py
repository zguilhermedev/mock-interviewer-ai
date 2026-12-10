import asyncio

import pytest

from app.voice.base import ProviderError, Speech, Transcript, Word
from app.voice.fallback import AllProvidersFailedError, FallbackSTT, FallbackTTS, ordered
from app.voice.metrics import fluency
from app.voice.stt_deepgram import parse_response as parse_deepgram
from app.voice.stt_groq import parse_response as parse_groq
from app.voice.stt_whispercpp import parse_response as parse_whisper
from app.voice.text import SentenceBuffer, split_sentences


class FakeSTT:
    def __init__(self, name, falha=False):
        self.name, self.falha, self.chamadas = name, falha, 0

    async def transcribe(self, audio, mime):
        self.chamadas += 1
        if self.falha:
            raise ProviderError("fora do ar")
        return Transcript(text="ok", duration_s=1.0, provider=self.name)


class FakeTTS:
    def __init__(self, name, falha=False):
        self.name, self.falha = name, falha

    async def synthesize(self, text, voice, speed=1.0):
        if self.falha:
            raise ConnectionError("recusado")
        return Speech(audio=b"mp3", mime="audio/mpeg", characters=len(text), provider=self.name)


def test_fallback_stt_pula_o_que_falha():
    local, nuvem = FakeSTT("local", falha=True), FakeSTT("deepgram-nova-3")
    t = asyncio.run(FallbackSTT([local, nuvem]).transcribe(b"x", "audio/webm"))
    assert t.provider == "deepgram-nova-3" and local.chamadas == 1


def test_fallback_tts_junta_os_erros_quando_todos_falham():
    with pytest.raises(AllProvidersFailedError) as e:
        asyncio.run(FallbackTTS([FakeTTS("local", True), FakeTTS("deepinfra-kokoro", True)]).synthesize("hi", "af"))
    assert set(e.value.errors) == {"local", "deepinfra-kokoro"}


def test_ordem_dos_provedores():
    assert ordered(["deepgram", "groq", "local"], "groq") == ["groq", "deepgram", "local"]
    assert ordered(["deepgram", "groq", "local"], "deepgram", prefer_local=True) == ["local", "deepgram", "groq"]


def test_frases_saem_assim_que_fecham():
    buf = SentenceBuffer()
    assert buf.feed("Thanks for joining today. Could you tell") == ["Thanks for joining today."]
    assert buf.feed(" me about your role? I see") == ["Could you tell me about your role?"]
    assert buf.flush() == "I see"


def test_frases_nao_cortam_abreviacoes_nem_decimais():
    texto = "We spoke with Dr. Smith about it. Latency went from 3.5 seconds to 1.2 seconds. Great!"
    assert split_sentences(texto) == [
        "We spoke with Dr. Smith about it.", "Latency went from 3.5 seconds to 1.2 seconds.", "Great!"]


def test_fluencia_com_timestamps():
    palavras = [Word("So", 0.0, 0.3), Word("uh", 0.4, 0.6), Word("we", 2.0, 2.2), Word("migrated", 2.3, 2.9),
                Word("um", 3.0, 3.2), Word("the", 3.3, 3.4), Word("service.", 3.5, 4.0)]
    f = fluency(Transcript(text="", duration_s=6.0, provider="x", words=palavras))
    assert f.words_per_minute == 50.0  # 5 palavras em 0,1 min
    assert f.fillers_per_minute == 20.0
    assert f.long_pauses == 1  # 0,6 -> 2,0


def test_fluencia_sem_timestamps_nao_inventa_pausas():
    f = fluency(Transcript(text="I think, um, it works", duration_s=3.0, provider="local"))
    assert f.long_pauses is None and f.fillers_per_minute == 20.0


def test_parse_deepgram():
    data = {"metadata": {"duration": 4.2}, "results": {"channels": [{"alternatives": [{
        "transcript": "uh I worked on payments",
        "words": [{"word": "uh", "punctuated_word": "Uh,", "start": 0.1, "end": 0.3, "confidence": 0.9},
                  {"word": "payments", "start": 1.0, "end": 1.6, "confidence": 0.99}]}]}]}}
    t = parse_deepgram(data)
    assert t.text.startswith("uh") and t.duration_s == 4.2 and t.words[0].text == "Uh,"
    with pytest.raises(ProviderError):
        parse_deepgram({"results": {}})


def test_parse_groq_e_whisper():
    g = parse_groq({"text": " Hello there ", "duration": 2.5, "words": [{"word": "Hello", "start": 0, "end": 0.4}]})
    assert (g.text, g.duration_s, len(g.words)) == ("Hello there", 2.5, 1)
    w = parse_whisper({"text": "", "segments": [{"start": 0, "end": 3.1, "text": " Hi all ",
                                                  "words": [{"word": " Hi", "start": 0, "end": 0.3}]}]})
    assert (w.text, w.duration_s, w.words[0].text) == ("Hi all", 3.1, "Hi")


def test_tts_aceita_audio_binario_ou_json_com_base64():
    import base64

    from app.voice.tts_openai_compat import audio_da_resposta

    assert audio_da_resposta("audio/mpeg", b"ID3x") == (b"ID3x", "audio/mpeg")
    assert audio_da_resposta("application/octet-stream", b"ID3x") == (b"ID3x", "audio/mpeg")
    corpo = ('{"audio": "data:audio/wav;base64,' + base64.b64encode(b"RIFF").decode() + '"}').encode()
    assert audio_da_resposta("application/json; charset=utf-8", corpo) == (b"RIFF", "audio/wav")


def test_primeiro_trecho_curto_fecha_na_primeira_pausa():
    buf = SentenceBuffer(primeira_curta=True, max_chars=140)
    assert buf.feed("Thank you for sharing that, Guilherme") == ["Thank you for sharing that,"]
    # "Guilherme." sozinho é curto demais para um trecho: vai junto com a frase seguinte.
    assert buf.feed(". Could you walk me through it? ") == ["Guilherme. Could you walk me through it?"]


def test_primeiro_trecho_nao_corta_com_menos_de_tres_palavras_nem_em_numero():
    buf = SentenceBuffer(primeira_curta=True)
    assert buf.feed("Thanks, Guilherme. We handled 1,000 requests per second, right? ") == [
        "Thanks, Guilherme.", "We handled 1,000 requests per second, right?"]


def test_primeiro_trecho_curto_aceita_frase_curta():
    buf = SentenceBuffer(primeira_curta=True)
    assert buf.feed("I see. Tell me more about the migration you led. ") == [
        "I see.", "Tell me more about the migration you led."]


def test_frase_comprida_corta_na_ultima_pausa_antes_do_limite():
    buf = SentenceBuffer(max_chars=70)
    texto = ("When you designed the retry strategy for the payments service, what trade-offs did you "
             "consider between latency and consistency? ")
    trechos = buf.feed(texto)
    assert trechos[0] == "When you designed the retry strategy for the payments service,"
    assert " ".join(trechos) == texto.strip()


def test_termos_tecnicos_do_arquivo_e_extras_sem_repetir(tmp_path):
    from app.voice.termos import carregar_termos

    arquivo = tmp_path / "termos_tecnicos.txt"
    arquivo.write_text("# comentário\nKafka\n\nSpring Boot\n", encoding="utf-8")
    assert carregar_termos(arquivo, "Banco Inter, kafka ,Akross") == ["Kafka", "Spring Boot", "Banco Inter", "Akross"]
    assert carregar_termos(tmp_path / "nao-existe.txt") == []


def test_deepgram_com_termos_muda_o_nome_para_o_preco_certo():
    from app.voice.stt_deepgram import DeepgramSTT

    assert DeepgramSTT("k").name == "deepgram-nova-3"
    assert DeepgramSTT("k", termos=["Kafka"]).name == "deepgram-nova-3-keyterm"
    assert len(DeepgramSTT("k", termos=[f"t{i}" for i in range(150)])._termos) == 100


def test_preco_do_deepgram_com_keyterm():
    from pathlib import Path

    from app.budget.pricing import Pricing

    precos = Pricing.load(Path(__file__).resolve().parents[2] / "config" / "precos.yaml")
    assert abs(precos.stt_cost("deepgram-nova-3-keyterm", 60) - 0.0061) < 1e-9
