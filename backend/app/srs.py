"""Repetição espaçada com caixas de Leitner.

Mesma regra do bot-interviewer/flashcards/srs.py, para os cartões importados manterem a agenda:
caixa 1 a 5, próxima revisão em 1, 3, 7, 14 e 30 dias.
errei -> caixa 1 · parcial -> desce uma · bom -> sobe uma · facil -> sobe duas.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

INTERVALOS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
Nota = Literal["errei", "parcial", "bom", "facil"]
NOTAS: tuple[Nota, ...] = ("errei", "parcial", "bom", "facil")
ERROS_PARA_DIFICIL = 3


@dataclass
class RegistroRevisao:
    data: date
    nota: Nota
    caixa_antes: int
    proxima_antes: date


@dataclass
class EstadoCartao:
    caixa: int = 1
    proxima: date = field(default_factory=date.today)
    erros: int = 0
    historico: list[RegistroRevisao] = field(default_factory=list)
    suspenso: bool = False

    @property
    def estudado(self) -> bool:
        return bool(self.historico)

    @property
    def dificil(self) -> bool:
        return self.erros >= ERROS_PARA_DIFICIL


def proxima_caixa(caixa: int, nota: Nota) -> int:
    if nota == "errei":
        return 1
    if nota == "parcial":
        return max(1, caixa - 1)
    if nota == "bom":
        return min(5, caixa + 1)
    if nota == "facil":
        return min(5, caixa + 2)
    raise ValueError(f"nota inválida: {nota}")


def avaliar(estado: EstadoCartao, nota: Nota, hoje: date) -> RegistroRevisao:
    """Aplica a nota ao cartão (altera `estado`) e devolve o registro, que permite desfazer."""
    registro = RegistroRevisao(data=hoje, nota=nota, caixa_antes=estado.caixa, proxima_antes=estado.proxima)
    if nota == "errei":
        estado.erros += 1
    estado.caixa = proxima_caixa(estado.caixa, nota)
    estado.proxima = hoje + timedelta(days=INTERVALOS[estado.caixa])
    estado.historico.append(registro)
    return registro


def desfazer(estado: EstadoCartao) -> RegistroRevisao:
    if not estado.historico:
        raise ValueError("cartão sem nota para desfazer")
    registro = estado.historico.pop()
    estado.caixa, estado.proxima = registro.caixa_antes, registro.proxima_antes
    if registro.nota == "errei":
        estado.erros = max(0, estado.erros - 1)
    return registro


def montar_fila[T](
    cartoes: Iterable[tuple[T, EstadoCartao]],
    hoje: date,
    n: int = 12,
    novos: int = 4,
) -> list[T]:
    """Fila do dia: vencidos primeiro (mais atrasados antes), depois até `novos` cartões nunca estudados.

    Os novos entram na ordem recebida (passe-os por data de criação). Os novos já começados hoje
    contam no limite diário, como no srs.py original.
    """
    ativos = [(c, e) for c, e in cartoes if not e.suspenso]
    vencidos = sorted(
        ((c, e) for c, e in ativos if e.estudado and e.proxima <= hoje),
        key=lambda ce: (ce[1].proxima, ce[1].caixa),
    )
    nunca = [(c, e) for c, e in ativos if not e.estudado]
    novos_hoje = sum(1 for _, e in ativos if e.estudado and e.historico[0].data == hoje)
    fila = [c for c, _ in vencidos[:n]]
    vagas = max(0, min(novos - novos_hoje, n - len(fila)))
    fila += [c for c, _ in nunca[:vagas]]
    return fila
