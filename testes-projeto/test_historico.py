"""Testes do histórico das execuções (scripts/historico_testes.py e historico/execucoes-antigas.json)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import historico_testes as h  # noqa: E402

URL = "https://github.com/thaynabds/CongoGreyParrot/actions/runs/"


def test_conta_resumo_curto_do_pytest():
    assert h.contar_log("2026-12-02T02:41:48.27Z 54 passed in 6.57s") == {"total": 54, "passaram": 54, "falharam": 0, "pulados": 0}


def test_conta_resumo_com_falhas_e_pulados():
    log = "2026-12-02T02:41:48Z ===== 2 failed, 50 passed, 1 skipped, 3 warnings in 9.10s ====="
    assert h.contar_log(log) == {"total": 53, "passaram": 50, "falharam": 2, "pulados": 1}


def test_conta_erros_de_coleta_como_falha():
    assert h.contar_log("1 error in 0.50s")["falharam"] == 1


def test_soma_duas_sessoes_no_mesmo_job():
    log = "2026-12-03T01:00:00Z 22 passed in 4s\n2026-12-03T01:01:00Z 11 passed in 80.1s"
    assert h.contar_log(log)["total"] == 33


def test_conta_node_test_nos_dois_formatos():
    tap = "2026-12-02T02:41:16Z # tests 4\n2026-12-02T02:41:16Z # pass 4\n2026-12-02T02:41:16Z # fail 0"
    spec = "ℹ tests 5\nℹ pass 4\nℹ fail 1"
    assert h.contar_log(tap) == {"total": 4, "passaram": 4, "falharam": 0, "pulados": 0}
    assert h.contar_log(spec) == {"total": 5, "passaram": 4, "falharam": 1, "pulados": 0}


def test_job_sem_teste_nao_conta():
    assert h.contar_log("Run actions/checkout@v4\nDeploying 42 files in 3.0s") is None


def test_nao_confunde_texto_comum_com_resumo():
    assert h.contar_log("o pytest disse que 3 passed antes, mas isto é prosa") is None


def entrada(i, total=10, url=None):
    return {"id": i, "execucao": url or f"{URL}{i}", "data": f"2026-11-{i:02d}T00:00:00Z", "branch": "main",
            "evento": "push", "conclusao": "success", "total": total, "passaram": total, "falharam": 0, "pulados": 0}


def test_ordena_do_mais_novo_e_tira_repetidos():
    lista = h.ordenar([entrada(1), entrada(3), entrada(2), entrada(3, total=99)])
    assert [e["id"] for e in lista] == [3, 2, 1]
    assert lista[0]["total"] == 99


def test_descarta_entrada_com_link_estranho():
    lista = h.ordenar([entrada(1, url="https://exemplo.com/roubo"), entrada(2, url="javascript:alert(1)"), {"id": "x"}, "lixo", entrada(3)])
    assert [e["id"] for e in lista] == [3]


def test_limita_o_tamanho_do_historico():
    lista = h.ordenar([dict(entrada(1), id=i, execucao=f"{URL}{i}", data=f"2026-01-01T00:{i // 60 % 60:02d}:{i % 60:02d}Z") for i in range(1, 800)])
    assert len(lista) == h.LIMITE


def test_juntar_acrescenta_a_execucao_atual(tmp_path):
    atual = {"total": 160, "passaram": 160, "falharam": 0, "pulados": 0, "data": "2026-12-04T00:00:00+00:00", "commit": "abc1234def",
             "suites": [{"nome": "Computador (Linux)", "total": 160, "passaram": 160, "falharam": 0, "pulados": 0}]}
    (tmp_path / "atual.json").write_text(json.dumps(atual))
    (tmp_path / "pub.json").write_text(json.dumps({"execucoes": [entrada(5)]}))
    (tmp_path / "ruim.json").write_text("{ isto não é json")
    saida = tmp_path / "h.json"
    assert h.main(["juntar", "--atual", str(tmp_path / "atual.json"), "--antigas", str(tmp_path / "ruim.json"),
                   "--publicado", str(tmp_path / "pub.json"), "--saida", str(saida),
                   "--execucao-id", "999", "--branch", "main", "--evento", "push"]) == 0
    dados = json.loads(saida.read_text())
    assert dados["total_execucoes"] == 2
    assert dados["execucoes"][0]["id"] == 999 and dados["execucoes"][0]["total"] == 160
    assert dados["execucoes"][0]["execucao"] == f"{URL}999"


def test_juntar_marca_falha_quando_algum_teste_falhou(tmp_path):
    atual = {"total": 2, "passaram": 1, "falharam": 1, "pulados": 0, "data": "2026-12-04T00:00:00+00:00",
             "suites": [{"nome": "x", "total": 2, "passaram": 1, "falharam": 1, "pulados": 0}]}
    (tmp_path / "a.json").write_text(json.dumps(atual))
    h.main(["juntar", "--atual", str(tmp_path / "a.json"), "--saida", str(tmp_path / "s.json"),
            "--execucao-id", "1", "--branch", "pr", "--evento", "pull_request"])
    assert json.loads((tmp_path / "s.json").read_text())["execucoes"][0]["conclusao"] == "failure"


def test_execucoes_antigas_recuperadas_do_github():
    dados = json.loads((RAIZ / "historico" / "execucoes-antigas.json").read_text(encoding="utf-8"))
    execucoes = dados["execucoes"]
    assert len(execucoes) >= 30
    assert h.ordenar(execucoes) == execucoes, "fora de ordem, repetidas ou com link inválido"
    for e in execucoes:
        assert e["total"] == e["passaram"] + e["falharam"] + e["pulados"]
        assert e["total"] == sum(s["total"] for s in e["suites"].values())
    assert min(e["data"] for e in execucoes).startswith("2026-10-28"), "a primeira execução no GitHub é de 28/10/2026"
    texto = json.dumps(dados)
    assert "/home/" not in texto and "@" not in texto


def test_recuperar_pula_execucoes_ja_conhecidas(monkeypatch):
    chamadas = []

    def falso_gh_json(caminho):
        chamadas.append(caminho)
        if "workflows/testes.yml/runs" in caminho:
            return {"workflow_runs": [
                {"id": 1, "status": "completed", "created_at": "2026-11-01T00:00:00Z", "head_sha": "a" * 40, "head_branch": "main", "event": "push", "conclusion": "success"},
                {"id": 2, "status": "in_progress", "created_at": "2026-11-02T00:00:00Z", "head_sha": "b" * 40, "head_branch": "x", "event": "push", "conclusion": None},
            ]}
        raise AssertionError(f"não devia abrir os jobs de uma execução conhecida: {caminho}")

    monkeypatch.setattr(h, "gh_json", falso_gh_json)
    assert h.recuperar({1}) == []
    assert len(chamadas) == 1


def test_ignora_codigos_de_cor_do_terminal():
    log = "2026-12-03T13:00:00Z \x1b[32m\x1b[1m54 passed\x1b[0m\x1b[32m in 6.57s\x1b[0m\n\x1b[34mℹ tests 4\x1b[39m\n\x1b]8;;http://x\x07ℹ pass 4"
    assert h.contar_log(log) == {"total": 58, "passaram": 58, "falharam": 0, "pulados": 0}
