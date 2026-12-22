"""Gera o JSON público do site. Só o que é público entra: nada de etapa, aviso, perfil ou inscrição."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .armazem import Armazem
from .areas import catalogo

PASTA_SITE = Path(__file__).resolve().parents[1] / "site" / "dados"


def _lista(texto: str) -> list[str]:
    return [c for c in (texto or "").split(",") if c]


def montar(store: Armazem) -> dict:
    fontes = [
        {"nome": f["nome"], "url": f["url"], "tipo": f["tipo"], "areas": _lista(f["area"]),
         "ultima_execucao": f["ultima_execucao"], "ultimo_erro": f["ultimo_erro"]}
        for f in store.fontes()
    ]
    itens = [
        {"titulo": i["titulo"], "url": i["url"], "tipo": i["tipo"], "areas": _lista(i["area"]),
         "pontuacao": i["pontuacao"], "temas": i["resumo"].get("temas", {}),
         "campos": i["resumo"].get("campos", {}), "visto_em": i["visto_em"]}
        for i in store.itens(limite=500)
    ]
    return {
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "areas": catalogo(),
        "fontes": fontes,
        "itens": itens,
    }


def gravar(dados: dict, destino: Path | None = None) -> Path:
    """Grava de forma atômica para o site nunca ler um arquivo pela metade."""
    alvo = destino or (PASTA_SITE / "vigia.json")
    alvo.parent.mkdir(parents=True, exist_ok=True)
    fd, temporario = tempfile.mkstemp(dir=alvo.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, alvo)
    return alvo
