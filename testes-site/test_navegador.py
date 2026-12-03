"""Abre a página do projeto num Chromium sem tela e clica em tudo.

Precisa de: pip install pytest playwright && python -m playwright install chromium
Para usar o Chrome instalado no sistema: CONGO_NAVEGADOR=chrome
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import threading
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

expect = playwright_api.expect
RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
TESTES_FALSOS = {
    "total": 120, "passaram": 118, "falharam": 0, "pulados": 2,
    "suites": [{"chave": "desktop", "nome": "Computador (Linux)", "total": 100, "passaram": 98, "falharam": 0, "pulados": 2},
               {"chave": "site", "nome": "<img src=x onerror=alert(1)>", "total": 20, "passaram": 20, "falharam": 0, "pulados": 0}],
    "data": "2026-12-03T12:00:00+00:00",
    "execucao": "https://github.com/thaynabds/CongoGreyParrot/actions/runs/42",
}


HISTORICO_FALSO = {"execucoes": [
    {"id": 3, "execucao": "https://github.com/thaynabds/CongoGreyParrot/actions/runs/3", "data": "2026-12-03T12:00:00Z",
     "branch": "<b>main</b>", "evento": "push", "conclusao": "success", "total": 120, "passaram": 120, "falharam": 0, "pulados": 0},
    {"id": 2, "execucao": "javascript:alert(1)", "data": "2026-11-10T12:00:00Z",
     "branch": "x", "evento": "pull_request", "conclusao": "failure", "total": 90, "passaram": 89, "falharam": 1, "pulados": 0},
] + [{"id": 100 + i, "execucao": f"https://github.com/thaynabds/CongoGreyParrot/actions/runs/{100 + i}", "data": f"2026-11-01T0{i % 10}:00:00Z",
      "branch": "main", "evento": "push", "conclusao": "success", "total": 40, "passaram": 40, "falharam": 0, "pulados": 0} for i in range(15)]}


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def servir(pasta: Path):
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=str(pasta)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor


@pytest.fixture(scope="module")
def copia_site(tmp_path_factory):
    """Cópia do site com um testes.json de exemplo (inclui um nome malicioso)."""
    destino = tmp_path_factory.mktemp("site") / "site"
    shutil.copytree(SITE, destino, ignore=shutil.ignore_patterns("testes.json", "testes-badge.json", "testes-historico.json"))
    (destino / "testes.json").write_text(json.dumps(TESTES_FALSOS), encoding="utf-8")
    (destino / "testes-historico.json").write_text(json.dumps(HISTORICO_FALSO), encoding="utf-8")
    return destino


@pytest.fixture(scope="module")
def navegador():
    with playwright_api.sync_playwright() as p:
        canal = os.environ.get("CONGO_NAVEGADOR") or None
        browser = p.chromium.launch(channel=canal)
        yield browser
        browser.close()


@pytest.fixture()
def abrir(navegador, copia_site):
    servidores, contextos = [], []

    def _abrir(pasta: Path = None, **opcoes):
        servidor = servir(pasta or copia_site)
        servidores.append(servidor)
        contexto = navegador.new_context(**opcoes)
        contextos.append(contexto)
        page = contexto.new_page()
        page.erros = []
        page.externos = []
        page.on("console", lambda m: m.type == "error" and page.erros.append(m.text))
        page.on("pageerror", lambda e: page.erros.append(str(e)))
        origem = f"http://127.0.0.1:{servidor.server_address[1]}"
        page.on("request", lambda r: None if r.url.startswith((origem, "data:")) else page.externos.append(r.url))
        page.goto(origem + "/index.html")
        page.wait_for_load_state("networkidle")
        return page

    yield _abrir
    for c in contextos:
        c.close()
    for s in servidores:
        s.shutdown()


def test_carrega_sem_erros_e_sem_pedidos_externos(abrir):
    page = abrir()
    assert page.title().startswith("Congo Grey Parrot")
    assert page.erros == []
    assert page.externos == []


def test_cada_tela_do_computador_abre_e_carrega(abrir):
    page = abrir()
    botoes = page.locator("#lista-telas button")
    assert botoes.count() == 13
    for i in range(13):
        botoes.nth(i).click()
        nome = botoes.nth(i).inner_text()
        assert page.locator("#captura-titulo").inner_text() == nome
        assert botoes.nth(i).get_attribute("aria-pressed") == "true"
        expect(page.locator("#captura-img")).not_to_have_class("trocando")
        assert page.evaluate("document.getElementById('captura-img').naturalWidth") == 1280, nome
    assert page.erros == []


def test_menu_dentro_da_captura_e_tema_escuro(abrir):
    page = abrir()
    page.locator("#captura .alvo").nth(5).click()
    assert page.locator("#captura-titulo").inner_text() == "Resumir"
    page.click("#captura-escuro")
    assert page.get_attribute("#captura-img", "src") == "telas/summary-escuro.png"
    page.keyboard.press("Tab")  # sem armadilha de foco
    page.locator("#lista-telas button").nth(5).focus()
    page.keyboard.press("ArrowDown")
    assert page.locator("#captura-titulo").inner_text() == "Converter mídia"


def test_abas_por_clique_e_teclado(abrir):
    page = abrir()
    page.click("#aba-cel")
    assert page.is_visible("#painel-cel") and not page.is_visible("#painel-pc")
    page.keyboard.press("ArrowRight")
    assert page.is_visible("#painel-dc")
    assert page.evaluate("document.activeElement.id") == "aba-dc"
    page.keyboard.press("End")
    assert page.is_visible("#painel-re")


def test_celular_navega_pelas_seis_telas(abrir):
    page = abrir()
    page.click("#aba-cel")
    for destino in ("transcribe", "speech", "files", "settings", "ai", "home"):
        page.click(f'#cel-nav button[data-ir="{destino}"]')
        assert page.is_visible(f'[data-cel="{destino}"]')
        assert page.get_attribute(f'#cel-nav button[data-ir="{destino}"]', "aria-current") == "page"
    page.click('#cel-nav button[data-ir="settings"]')
    page.click('[data-cel-tema="escuro"]')
    assert "escuro" in page.get_attribute("#cel-tela", "class")
    page.click('#cel-nav button[data-ir="transcribe"]')
    page.click("#cel-mic")
    assert page.get_attribute("#cel-mic", "aria-pressed") == "true"
    page.click("#cel-mic")
    assert "pronta" in page.inner_text("#cel-gravar-msg")


def test_discord_responde_e_dados_ficam_no_intervalo(abrir):
    page = abrir()
    page.click("#aba-dc")
    for _ in range(20):
        page.locator("#dc-comandos button").nth(0).click()
        texto = page.locator("#dc-mensagens .embed").last.inner_text()
        total = int(texto.split("\n")[0].split(": ")[1])
        assert 6 <= total <= 25, texto
    assert page.locator("#dc-mensagens .msg").count() <= 8
    page.locator("#dc-comandos button", has_text="/reuniao resumo").click()
    assert "Decisões:" in page.locator("#dc-mensagens .embed").last.inner_text()


def test_reunioes_mostra_a_saida_do_programa(abrir):
    page = abrir()
    page.click("#aba-re")
    page.locator("#re-comandos button", has_text="resumo").click()
    expect(page.locator("#re-saida")).to_contain_text("Palavras que mais aparecem")
    assert "Tarefas:" in page.inner_text("#re-saida")


def test_contador_de_testes_e_texto_seguro(abrir):
    page = abrir()
    expect(page.locator("#t-total")).not_to_have_text("…")
    assert page.inner_text("#t-total") == "120"
    assert page.inner_text("#t-passaram") == "118"
    assert "120 testes automáticos passando" in page.inner_text("#selo-texto")
    # O nome malicioso aparece como texto, sem virar HTML.
    assert page.locator("#t-tabela img").count() == 0
    assert "<img src=x" in page.inner_text("#t-tabela")
    assert page.get_attribute("#t-quando a", "href").endswith("/actions/runs/42")
    assert page.erros == []


def test_sem_testes_json_mostra_aviso(abrir, tmp_path):
    pasta = tmp_path / "site"
    shutil.copytree(SITE, pasta, ignore=shutil.ignore_patterns("testes.json", "testes-badge.json", "testes-historico.json"))
    page = abrir(pasta)
    expect(page.locator("#t-total")).to_have_text("–")
    assert "próxima execução" in page.inner_text("#t-tabela")
    expect(page.locator("#h-tabela")).to_contain_text("próxima execução")


def test_tema_da_pagina_fica_salvo(abrir):
    page = abrir(color_scheme="light")
    page.click("#botao-tema")
    assert page.evaluate("document.documentElement.dataset.tema") == "escuro"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.tema") == "escuro"


def test_celular_sem_rolagem_lateral(abrir):
    page = abrir(viewport={"width": 375, "height": 812}, is_mobile=True)
    for aba in ("#aba-pc", "#aba-cel", "#aba-dc", "#aba-re"):
        page.click(aba)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), aba


def test_historico_mostra_execucoes_com_texto_seguro(abrir):
    page = abrir()
    expect(page.locator("#h-tabela tr")).to_have_count(12)
    assert page.locator("#h-tabela b").count() == 0, "nome de branch virou HTML"
    assert "<b>main</b>" in page.inner_text("#h-tabela")
    links = page.locator("#h-tabela a")
    hrefs = [links.nth(i).get_attribute("href") for i in range(links.count())]
    assert all(h.startswith("https://github.com/thaynabds/CongoGreyParrot/actions/runs/") for h in hrefs)
    assert "falhou" in page.inner_text("#h-tabela")
    assert "17 execuções registradas" in page.inner_text("#h-resumo")
    assert "de 40 para 120" in page.inner_text("#h-resumo")
    page.click("#h-mais")
    expect(page.locator("#h-tabela tr")).to_have_count(17)
    assert page.erros == []
