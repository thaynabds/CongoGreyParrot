"""Roda o vigia sem servidor MCP: sincroniza fontes públicas, vigia as vencidas e exporta o site.

Uso: python3 -m vigia.cli [tudo|vigiar|exportar]
Usado também pelo workflow agendado do GitHub Actions.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from .armazem import Armazem, FREQUENCIAS, TIPOS
from .areas import AREAS, termos_da_area
from .exportar import gravar, montar
from .motor import UrlInsegura, checar_url, vigiar_tudo

FONTES_PUBLICAS = Path(__file__).resolve().parent / "fontes_publicas.json"


def sincronizar_fontes_publicas(store: Armazem, caminho: Path = FONTES_PUBLICAS) -> int:
    """Cadastra as fontes públicas que ainda não existem. Não mexe nas fontes que a pessoa já tem."""
    if not caminho.exists():
        return 0
    entradas = json.loads(caminho.read_text(encoding="utf-8"))
    novas = 0
    for e in entradas:
        checar_url(e["url"], resolver=False)
        if e["tipo"] not in TIPOS or e.get("frequencia", "diaria") not in FREQUENCIAS:
            raise ValueError(f"Entrada inválida em fontes_publicas.json: {e['nome']}")
        area = e.get("area", "")
        if area and area not in AREAS:
            raise ValueError(f"Área inválida em fontes_publicas.json: {area}")
        palavras = e.get("palavras") or (termos_da_area(area) if area else [])
        try:
            store.adicionar_fonte(e["nome"], e["url"], e["tipo"], area, palavras,
                                  e.get("frequencia", "diaria"), e.get("seguir_links", True))
            novas += 1
        except sqlite3.IntegrityError:
            pass  # já existe
    return novas


def main(argv: list[str]) -> int:
    modo = argv[0] if argv else "tudo"
    if modo not in ("tudo", "vigiar", "exportar"):
        print("Uso: python3 -m vigia.cli [tudo|vigiar|exportar]")
        return 2
    store = Armazem()
    try:
        if modo in ("tudo", "vigiar"):
            novas = sincronizar_fontes_publicas(store)
            resultados = vigiar_tudo(store, so_vencidas=True)
            total = sum(r["encontrados"] for r in resultados)
            erros = [r["fonte"] for r in resultados if r["erro"]]
            print(f"{novas} fontes públicas novas; {len(resultados)} vigiadas; {total} itens; erros: {erros or 'nenhum'}")
        destino = gravar(montar(store))
        print(f"Exportado: {destino}")
        return 0
    except UrlInsegura as erro:
        print(f"Parado: {erro}")
        return 1
    finally:
        store.fechar()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
