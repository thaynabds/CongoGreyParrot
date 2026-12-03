"""Histórico das execuções de testes do GitHub Actions.

Dois usos:

1. Recuperar execuções antigas a partir dos logs do GitHub (que somem depois de 90 dias):
       python3 scripts/historico_testes.py recuperar --saida historico/execucoes-antigas.json
   Precisa do gh autenticado. Lê o número de testes do resumo do pytest ("54 passed")
   e do node --test ("# tests 4", "ℹ pass 4") de cada job.

2. Juntar o histórico publicado, as execuções antigas e a execução atual (no GitHub Actions):
       python3 scripts/historico_testes.py juntar --atual site/testes.json --antigas historico/execucoes-antigas.json \
           --publicado publicado.json --saida site/testes-historico.json --execucao-id 123 --branch main --evento push
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "thaynabds/CongoGreyParrot"
URL_EXECUCAO = re.compile(r"^https://github\.com/thaynabds/CongoGreyParrot/actions/runs/\d+$")
LIMITE = 500


def contar_log(texto: str) -> dict[str, int] | None:
    """Conta testes no log de um job. None quando o job não rodou teste nenhum."""
    total = passaram = falharam = pulados = 0
    achou = False
    for linha in ANSI.sub("", texto).splitlines():
        linha = re.sub(r"^\S+Z ", "", linha)  # tira o carimbo de hora do GitHub
        # Resumo final do pytest: "== 3 failed, 51 passed, 1 skipped in 6.5s ==" ou "54 passed in 6.57s".
        resumo = re.fullmatch(r"=*\s*((?:\d+ (?:passed|failed|skipped|errors?|xfailed|xpassed|warnings?|deselected)(?:, )?)+) in [\d.]+s.*", linha.strip())
        if resumo:
            achou = True
            partes = dict((nome, int(n)) for n, nome in re.findall(r"(\d+) (\w+)", resumo.group(1)))
            p = partes.get("passed", 0) + partes.get("xpassed", 0)
            f = partes.get("failed", 0) + partes.get("error", 0) + partes.get("errors", 0)
            s = partes.get("skipped", 0) + partes.get("xfailed", 0)
            passaram += p; falharam += f; pulados += s; total += p + f + s
            continue
        # Resumo do node --test (TAP antigo "# tests 4" ou spec novo "ℹ tests 4").
        node = re.fullmatch(r"(?:#|ℹ) (tests|pass|fail|skipped) (\d+)", linha.strip())
        if node:
            achou = True
            campo, n = node.group(1), int(node.group(2))
            if campo == "tests":
                total += n
            elif campo == "pass":
                passaram += n
            elif campo == "fail":
                falharam += n
            elif campo == "skipped":
                pulados += n
    if not achou:
        return None
    return {"total": total, "passaram": passaram, "falharam": falharam, "pulados": pulados}


def gh_json(caminho: str):
    saida = subprocess.run(["gh", "api", caminho], capture_output=True, text=True, check=True).stdout
    return json.loads(saida)


ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\\\)")


def baixar_log(job_id: int) -> subprocess.CompletedProcess:
    comando = ["gh", "api", f"repos/{REPO}/actions/jobs/{int(job_id)}/logs"]
    log = subprocess.run(comando, capture_output=True, text=True)
    if log.returncode != 0 and "allow-escape-sequences" in log.stderr:
        # gh novo recusa logs com códigos de cor; o texto só é lido, e contar_log tira os códigos.
        log = subprocess.run(comando + ["--allow-escape-sequences"], capture_output=True, text=True)
    return log


def recuperar(conhecidas: set[int] | None = None) -> list[dict]:
    """Lê do GitHub as execuções concluídas que ainda não estão em `conhecidas`."""
    conhecidas = conhecidas or set()
    execucoes = []
    pagina = 1
    while True:
        dados = gh_json(f"repos/{REPO}/actions/workflows/testes.yml/runs?per_page=100&page={pagina}")
        execucoes += dados["workflow_runs"]
        if len(dados["workflow_runs"]) < 100:
            break
        pagina += 1
    historico = []
    for run in execucoes:
        if run["status"] != "completed" or run["id"] in conhecidas:
            continue
        jobs = gh_json(f"repos/{REPO}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        suites = {}
        for job in jobs:
            if job["conclusion"] in ("skipped", "cancelled") or job["name"] in ("contador", "publicar"):
                continue
            log = baixar_log(job["id"])
            if log.returncode != 0:
                motivo = " ".join(log.stderr.split())[:200]
                print(f"aviso: log do job {job['id']} indisponível: {motivo}", file=sys.stderr)
                continue
            contagem = contar_log(log.stdout)
            if contagem:
                suites[job["name"]] = contagem
        if not suites:
            continue
        historico.append(entrada(run["id"], run["created_at"], run["head_sha"], run["head_branch"], run["event"],
                                 run["conclusion"], suites))
        print(f"{run['id']} {run['created_at']} {sum(s['total'] for s in suites.values())} testes", file=sys.stderr)
    return ordenar(historico)


def entrada(run_id, data, commit, branch, evento, conclusao, suites: dict) -> dict:
    soma = lambda campo: sum(s[campo] for s in suites.values())
    return {
        "id": int(run_id),
        "execucao": f"https://github.com/{REPO}/actions/runs/{int(run_id)}",
        "data": data,
        "commit": str(commit)[:12],
        "branch": str(branch)[:100],
        "evento": str(evento)[:30],
        "conclusao": conclusao,
        "total": soma("total"),
        "passaram": soma("passaram"),
        "falharam": soma("falharam"),
        "pulados": soma("pulados"),
        "suites": suites,
    }


def ordenar(historico: list[dict]) -> list[dict]:
    unicos = {}
    for item in historico:
        if isinstance(item, dict) and isinstance(item.get("id"), int) and URL_EXECUCAO.match(str(item.get("execucao", ""))):
            unicos[item["id"]] = item
    return sorted(unicos.values(), key=lambda i: (i["data"], i["id"]), reverse=True)[:LIMITE]


def ler(caminho: Path | None) -> list[dict]:
    if not caminho or not caminho.is_file():
        return []
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return []
    return dados.get("execucoes", []) if isinstance(dados, dict) else []


def juntar(args) -> dict:
    atual = json.loads(args.atual.read_text(encoding="utf-8"))
    suites = {s["nome"]: {k: s[k] for k in ("total", "passaram", "falharam", "pulados")} for s in atual["suites"]}
    conclusao = "success" if atual["falharam"] == 0 else "failure"
    nova = entrada(args.execucao_id, atual["data"], atual.get("commit", ""), args.branch, args.evento, conclusao, suites)
    execucoes = ler(args.publicado) + ler(args.antigas) + [nova]
    if args.recuperar_faltando:
        # Execuções de PR e as que rodaram entre duas publicações: lê dos registros do GitHub.
        try:
            execucoes += recuperar({e["id"] for e in execucoes if isinstance(e, dict) and isinstance(e.get("id"), int)})
        except (subprocess.CalledProcessError, OSError, KeyError, json.JSONDecodeError) as erro:
            print(f"aviso: não deu para recuperar execuções faltando: {erro}", file=sys.stderr)
    execucoes = ordenar(execucoes)
    return {"execucoes": execucoes, "total_execucoes": len(execucoes)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Histórico das execuções de testes")
    sub = parser.add_subparsers(dest="acao", required=True)
    r = sub.add_parser("recuperar")
    r.add_argument("--saida", type=Path, required=True)
    j = sub.add_parser("juntar")
    j.add_argument("--atual", type=Path, required=True)
    j.add_argument("--antigas", type=Path)
    j.add_argument("--publicado", type=Path)
    j.add_argument("--saida", type=Path, required=True)
    j.add_argument("--execucao-id", type=int, required=True)
    j.add_argument("--branch", required=True)
    j.add_argument("--evento", required=True)
    j.add_argument("--recuperar-faltando", action="store_true", help="busca no GitHub as execuções que faltam (precisa do gh)")
    args = parser.parse_args(argv)
    if args.acao == "recuperar":
        execucoes = recuperar()
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(json.dumps({"execucoes": execucoes}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{len(execucoes)} execuções recuperadas")
    else:
        dados = juntar(args)
        args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"HISTORICO_OK {dados['total_execucoes']} execuções")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
