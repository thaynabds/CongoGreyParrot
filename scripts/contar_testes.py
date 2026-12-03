"""Soma os relatórios JUnit dos testes e grava os contadores da página.

Uso:
    python3 scripts/contar_testes.py PASTA_COM_XML [--saida site] [--execucao URL]

Grava:
    site/testes.json        números usados pela página do projeto
    site/testes-badge.json  selo no formato do shields.io (README)
E escreve um resumo em Markdown na saída padrão (vai para o resumo do GitHub Actions).
Sai com código 1 se algum teste falhou ou se não achou relatório nenhum.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

NOMES = {
    "desktop": "Computador (Linux)",
    "discord": "Bot de Discord",
    "reunioes": "Anotações de reunião",
    "mcp": "Servidores MCP (AI Conector)",
    "foundry": "Módulo do Foundry (JavaScript)",
    "android": "Celular (Android)",
    "site": "Página do projeto",
    "site-navegador": "Página do projeto no navegador",
    "projeto": "Scripts, configurações e empacotamento",
}
URL_EXECUCAO = re.compile(r"^https://github\.com/thaynabds/CongoGreyParrot/actions/runs/\d+$")


def ler_relatorio(caminho: Path) -> dict[str, int]:
    """Conta testes, falhas, erros e pulados de um XML JUnit (pytest, node, Gradle)."""
    # Os XML vêm dos nossos próprios testes. Mesmo assim, recusa DOCTYPE e ENTITY
    # (XXE e "billion laughs") e arquivos grandes demais, sem depender de pacote extra.
    texto = caminho.read_bytes()
    if len(texto) > 50_000_000 or b"<!DOCTYPE" in texto.upper() or b"<!ENTITY" in texto.upper():
        raise ValueError(f"relatório recusado: {caminho.name}")
    raiz = ET.fromstring(texto)
    casos = list(raiz.iter("testcase"))
    total = len(casos)
    falharam = sum(1 for c in casos if c.find("failure") is not None or c.find("error") is not None)
    pulados = sum(1 for c in casos if c.find("skipped") is not None)
    return {"total": total, "falharam": falharam, "pulados": pulados, "passaram": total - falharam - pulados}


def somar(pasta: Path) -> list[dict]:
    grupos: dict[str, dict[str, int]] = {}
    for xml in sorted(pasta.rglob("*.xml")):
        chave = xml.stem.split("__")[0]
        numeros = ler_relatorio(xml)
        atual = grupos.setdefault(chave, {"total": 0, "falharam": 0, "pulados": 0, "passaram": 0})
        for campo, valor in numeros.items():
            atual[campo] += valor
    return [
        {"chave": chave, "nome": NOMES.get(chave, chave), **valores}
        for chave, valores in grupos.items()
        if valores["total"] > 0
    ]


def montar(suites: list[dict], execucao: str | None, commit: str | None) -> dict:
    total = sum(s["total"] for s in suites)
    falharam = sum(s["falharam"] for s in suites)
    pulados = sum(s["pulados"] for s in suites)
    dados = {
        "total": total,
        "passaram": total - falharam - pulados,
        "falharam": falharam,
        "pulados": pulados,
        "suites": suites,
        "data": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    if execucao and URL_EXECUCAO.match(execucao):
        dados["execucao"] = execucao
    if commit and re.fullmatch(r"[0-9a-f]{7,40}", commit):
        dados["commit"] = commit[:12]
    return dados


def selo(dados: dict) -> dict:
    if dados["falharam"]:
        return {"schemaVersion": 1, "label": "testes", "message": f"{dados['falharam']} de {dados['total']} falhando", "color": "red"}
    return {"schemaVersion": 1, "label": "testes", "message": f"{dados['passaram']} passando", "color": "brightgreen"}


def resumo_markdown(dados: dict) -> str:
    linhas = [
        f"## Testes: {dados['passaram']} de {dados['total']} passaram",
        "",
        "| Conjunto | Testes | Passaram | Falharam | Pulados |",
        "|---|---:|---:|---:|---:|",
    ]
    for s in dados["suites"]:
        linhas.append(f"| {s['nome']} | {s['total']} | {s['passaram']} | {s['falharam']} | {s['pulados']} |")
    linhas.append(f"| **Total** | **{dados['total']}** | **{dados['passaram']}** | **{dados['falharam']}** | **{dados['pulados']}** |")
    return "\n".join(linhas) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--saida", type=Path, default=Path("site"))
    parser.add_argument("--execucao")
    parser.add_argument("--commit")
    args = parser.parse_args(argv)
    suites = somar(args.pasta)
    if not suites:
        print("Nenhum relatório de teste encontrado.", file=sys.stderr)
        return 1
    dados = montar(suites, args.execucao, args.commit)
    args.saida.mkdir(parents=True, exist_ok=True)
    (args.saida / "testes.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.saida / "testes-badge.json").write_text(json.dumps(selo(dados), ensure_ascii=False) + "\n", encoding="utf-8")
    print(resumo_markdown(dados))
    return 1 if dados["falharam"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
