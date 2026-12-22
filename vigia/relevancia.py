"""Acha, por regras e palavras-chave, o que mais importa para uma possível contratação.

Não usa IA nem serviço externo. Para cada tema, devolve a primeira frase que
casa com ele e o trecho original, para a pessoa sempre conferir na fonte.
"""

from __future__ import annotations

import re
import unicodedata

TEMAS: dict[str, tuple[str, ...]] = {
    "prazo": ("inscri", "prazo", "até o dia", "ate o dia", "encerra", "data limite", "vagas limitadas"),
    "contratacao": ("contrata", "efetiv", "emprego", "vaga", "estágio", "estagio", "trainee", "bolsa",
                    "premia", "premiação", "premiacao", "oferta de emprego", "banco de talentos", "recrut"),
    "custo": ("gratuit", "gratis", "grátis", "taxa de inscri", "valor da inscri", "pago", "investimento"),
    "requisitos": ("requisito", "escolaridade", "pré-requisito", "pre-requisito", "exigi", "público-alvo", "publico-alvo"),
    "formato": ("online", "presencial", "híbrido", "hibrido", "remoto", "modalidade", "carga horária", "carga horaria"),
    "proximos_passos": ("entrevista", "teste técnico", "teste tecnico", "prova", "etapa", "seleção", "selecao"),
}

PESO_PRINCIPAL = {"prazo": 2, "contratacao": 3, "custo": 1, "requisitos": 1, "formato": 1, "proximos_passos": 2}

_DATA = re.compile(r"\b\d{1,2}\s*(?:/|de\s+)\s*(?:\d{1,2}|janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)(?:\s*(?:/|de)\s*\d{2,4})?", re.IGNORECASE)
_SALARIO = re.compile(r"R\$\s?[\d.]+(?:,\d{2})?", re.IGNORECASE)
_VAGAS = re.compile(r"\b(\d{1,4})\s+vagas?\b", re.IGNORECASE)
TRECHO_MAX = 240


def normalizar(texto: str) -> str:
    sem = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem if not unicodedata.combining(c)).casefold()


def _frases(texto: str) -> list[str]:
    partes = re.split(r"(?<=[.!?])\s+|\n", texto)
    return [p.strip() for p in partes if len(p.strip()) >= 12]


def _trecho(frase: str) -> str:
    frase = " ".join(frase.split())
    return frase if len(frase) <= TRECHO_MAX else frase[: TRECHO_MAX - 1].rstrip() + "…"


def destacar(texto: str) -> dict[str, str]:
    """Primeira frase de cada tema encontrado no texto (tema -> trecho)."""
    achados: dict[str, str] = {}
    frases = _frases(texto)
    for tema, palavras in TEMAS.items():
        chaves = [normalizar(p) for p in palavras]
        for frase in frases:
            if any(c in normalizar(frase) for c in chaves):
                achados[tema] = _trecho(frase)
                break
    return achados


def campos(texto: str) -> dict[str, object]:
    """Dados objetivos: datas, salário, número de vagas."""
    datas = sorted(set(m.group(0).strip() for m in _DATA.finditer(texto)))[:6]
    salarios = sorted(set(m.group(0) for m in _SALARIO.finditer(texto)))[:4]
    vagas = [int(m.group(1)) for m in _VAGAS.finditer(texto)]
    return {
        "datas": datas,
        "salarios": salarios,
        "vagas": max(vagas) if vagas else None,
    }


def pontuacao(temas: dict[str, str]) -> int:
    """Quanto o item parece levar a uma contratação (maior = mais relevante)."""
    return sum(PESO_PRINCIPAL.get(t, 0) for t in temas)


def resumir(texto: str) -> dict[str, object]:
    temas = destacar(texto)
    return {"temas": temas, "campos": campos(texto), "pontuacao": pontuacao(temas)}
