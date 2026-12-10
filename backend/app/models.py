"""Tabelas do app. O desenho está em docs/arquitetura.md (seção Modelo de dados)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _agora() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Perfil(Base):
    """Perfil único do usuário (importado do bot-interviewer)."""

    __tablename__ = "perfil"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    cargo_alvo: Mapped[str | None] = mapped_column(String(120))
    nivel_alvo: Mapped[str | None] = mapped_column(String(40))
    mercado_alvo: Mapped[str | None] = mapped_column(String(200))
    linguagem_live_coding: Mapped[str | None] = mapped_column(String(60))
    niveis_cefr: Mapped[dict | None] = mapped_column(JSON)
    objetivos: Mapped[list | None] = mapped_column(JSON)
    correcao: Mapped[str] = mapped_column(String(20), default="fim")
    perfil_md: Mapped[str] = mapped_column(Text, default="")
    fonte: Mapped[str | None] = mapped_column(String(300))
    atualizado_em: Mapped[datetime] = _agora()


class Processo(Base):
    __tablename__ = "processo"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    empresa: Mapped[str | None] = mapped_column(String(120))
    cargo: Mapped[str | None] = mapped_column(String(120))
    nivel: Mapped[str | None] = mapped_column(String(40))
    jd: Mapped[str | None] = mapped_column(Text)
    rubrica: Mapped[dict | None] = mapped_column(JSON)
    roteiro: Mapped[list | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="ativo")
    processo_md: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = _agora()


class Documento(Base):
    __tablename__ = "documento"
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(30))  # curriculo | historia_star | jd | outro
    titulo: Mapped[str] = mapped_column(String(200))
    texto: Mapped[str] = mapped_column(Text)
    fonte: Mapped[str] = mapped_column(String(300), unique=True)
    processo_id: Mapped[int | None] = mapped_column(ForeignKey("processo.id"))
    criado_em: Mapped[datetime] = _agora()


class Pergunta(Base):
    __tablename__ = "pergunta"
    id: Mapped[int] = mapped_column(primary_key=True)
    etapa: Mapped[str] = mapped_column(String(30))
    tema: Mapped[str] = mapped_column(String(120))
    nivel: Mapped[str | None] = mapped_column(String(40))
    texto: Mapped[str] = mapped_column(Text)
    pontos: Mapped[list | None] = mapped_column(JSON)
    fonte: Mapped[str | None] = mapped_column(String(200))


class Sessao(Base):
    __tablename__ = "sessao"
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20), default="entrevista")  # entrevista | pratica | revisao
    etapa: Mapped[str | None] = mapped_column(String(30))  # rh | tecnica | final
    persona: Mapped[str | None] = mapped_column(String(20))
    processo_id: Mapped[int | None] = mapped_column(ForeignKey("processo.id"))
    thread_id: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="ativa")  # ativa | encerrada | cancelada | erro
    modelo_persona: Mapped[str | None] = mapped_column(String(60))
    iniciada_em: Mapped[datetime] = _agora()
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    turnos: Mapped[list[Turno]] = relationship(back_populates="sessao", order_by="Turno.ordem")
    avaliacao: Mapped[Avaliacao | None] = relationship(back_populates="sessao", uselist=False)


class Turno(Base):
    __tablename__ = "turno"
    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessao.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(Integer)
    falante: Mapped[str] = mapped_column(String(20))  # entrevistador | candidato
    texto: Mapped[str] = mapped_column(Text)
    audio_path: Mapped[str | None] = mapped_column(String(300))
    duracao_s: Mapped[float | None] = mapped_column(Float)
    palavras_por_minuto: Mapped[float | None] = mapped_column(Float)
    pausas_longas: Mapped[int | None] = mapped_column(Integer)
    fillers_por_minuto: Mapped[float | None] = mapped_column(Float)
    analise: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime] = _agora()

    sessao: Mapped[Sessao] = relationship(back_populates="turnos")


class Avaliacao(Base):
    __tablename__ = "avaliacao"
    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessao.id", ondelete="CASCADE"), unique=True)
    veredito: Mapped[str | None] = mapped_column(String(40))
    nota_geral: Mapped[float | None] = mapped_column(Float)
    nivel_demonstrado: Mapped[str | None] = mapped_column(String(60))
    notas: Mapped[dict | None] = mapped_column(JSON)
    relatorio_md: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = _agora()

    sessao: Mapped[Sessao] = relationship(back_populates="avaliacao")


class Erro(Base):
    """Um erro de inglês por regra (não por ocorrência)."""

    __tablename__ = "erro"
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(40))
    regra: Mapped[str] = mapped_column(String(300))
    exemplo_errado: Mapped[str] = mapped_column(Text)
    exemplo_certo: Mapped[str] = mapped_column(Text)
    vezes: Mapped[int] = mapped_column(Integer, default=1)
    primeira: Mapped[date] = mapped_column(Date)
    ultima: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="ativo")  # ativo | dominado | reincidente


class Ocorrencia(Base):
    __tablename__ = "ocorrencia"
    id: Mapped[int] = mapped_column(primary_key=True)
    erro_id: Mapped[int] = mapped_column(ForeignKey("erro.id", ondelete="CASCADE"), index=True)
    turno_id: Mapped[int | None] = mapped_column(ForeignKey("turno.id", ondelete="SET NULL"))
    trecho: Mapped[str] = mapped_column(Text)


class Cartao(Base):
    __tablename__ = "cartao"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str | None] = mapped_column(String(20), unique=True)  # id do baralho.json importado
    tipo: Mapped[str] = mapped_column(String(10))  # qa | ingles
    tema: Mapped[str] = mapped_column(String(120), default="")
    pergunta: Mapped[str] = mapped_column(Text)
    pontos: Mapped[list | None] = mapped_column(JSON)
    modelo: Mapped[str | None] = mapped_column(Text)
    fonte: Mapped[str | None] = mapped_column(String(200))
    criado: Mapped[date] = mapped_column(Date)
    caixa: Mapped[int] = mapped_column(Integer, default=1)
    proxima: Mapped[date] = mapped_column(Date)
    erros: Mapped[int] = mapped_column(Integer, default=0)
    suspenso: Mapped[bool] = mapped_column(Boolean, default=False)
    erro_id: Mapped[int | None] = mapped_column(ForeignKey("erro.id", ondelete="SET NULL"))

    revisoes: Mapped[list[Revisao]] = relationship(back_populates="cartao", order_by="Revisao.id",
                                                   cascade="all, delete-orphan")


class Revisao(Base):
    __tablename__ = "revisao"
    id: Mapped[int] = mapped_column(primary_key=True)
    cartao_id: Mapped[int] = mapped_column(ForeignKey("cartao.id", ondelete="CASCADE"), index=True)
    data: Mapped[date] = mapped_column(Date)
    nota: Mapped[str] = mapped_column(String(10))
    caixa_antes: Mapped[int] = mapped_column(Integer)
    proxima_antes: Mapped[date] = mapped_column(Date)
    caixa_depois: Mapped[int] = mapped_column(Integer)

    cartao: Mapped[Cartao] = relationship(back_populates="revisoes")


class LatenciaTurno(Base):
    """Tempos de cada turno por voz, para medir a meta de 3,5 s (tabela nova da fase 1)."""

    __tablename__ = "latencia_turno"
    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessao.id", ondelete="CASCADE"), index=True)
    criado_em: Mapped[datetime] = _agora()
    stt_ms: Mapped[int | None] = mapped_column(Integer)
    primeiro_token_ms: Mapped[int | None] = mapped_column(Integer)
    primeiro_audio_ms: Mapped[int | None] = mapped_column(Integer)
    total_ms: Mapped[int | None] = mapped_column(Integer)
    provedor_stt: Mapped[str | None] = mapped_column(String(60))
    provedor_tts: Mapped[str | None] = mapped_column(String(60))


class GoldenItem(Base):
    """Uma resposta do golden set: o texto e os erros de inglês que a análise deveria apontar (fase 2)."""

    __tablename__ = "golden_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(40), unique=True)  # turno:123 | sint:07, evita importar duas vezes
    origem: Mapped[str] = mapped_column(String(20))  # sessao | sintetico
    turno_id: Mapped[int | None] = mapped_column(ForeignKey("turno.id", ondelete="SET NULL"))
    pergunta: Mapped[str] = mapped_column(Text)
    resposta: Mapped[str] = mapped_column(Text)
    erros_esperados: Mapped[list] = mapped_column(JSON)  # [{"trecho", "correcao", "tipo", "explicacao"}]
    status: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente | revisado | descartado
    observacao: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = _agora()
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                    onupdate=func.now())


class Uso(Base):
    """Uma linha por chamada paga (ou local, com custo zero). Base do controle de orçamento."""

    __tablename__ = "uso"
    id: Mapped[int] = mapped_column(primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    operacao: Mapped[str] = mapped_column(String(10))  # llm | stt | tts
    provedor: Mapped[str] = mapped_column(String(60))
    modelo: Mapped[str | None] = mapped_column(String(60))
    papel: Mapped[str | None] = mapped_column(String(30))  # persona | planejar | decidir | analise | avaliacao
    quantidade: Mapped[float] = mapped_column(Float)
    unidade: Mapped[str] = mapped_column(String(12))  # tokens | segundos | caracteres
    custo_usd: Mapped[float] = mapped_column(Float)
    sessao_id: Mapped[int | None] = mapped_column(ForeignKey("sessao.id", ondelete="SET NULL"), index=True)
    detalhes: Mapped[dict | None] = mapped_column(JSON)
