"""Testes da página do projeto (site/) sem navegador e sem pacotes extras."""

from __future__ import annotations

import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
sys.path.insert(0, str(RAIZ / "scripts"))

import capturar_telas  # noqa: E402
import contar_testes  # noqa: E402

PAGINA_PUBLICADA = "https://thaynabdstec.com/ProjectCongoGreyParrot/"
TELAS = ("home", "transcribe", "speech", "translate", "subtitles", "summary", "convert",
         "documents", "library", "models", "history", "settings", "ai")


class Coletor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.scripts: list[tuple[dict[str, str | None], str]] = []
        self._script: dict[str, str | None] | None = None
        self._texto: list[str] = []

    def handle_starttag(self, tag, attrs):
        dados = dict(attrs)
        self.tags.append((tag, dados))
        if tag == "script":
            self._script, self._texto = dados, []

    def handle_data(self, data):
        if self._script is not None:
            self._texto.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.scripts.append((self._script, "".join(self._texto)))
            self._script = None


@pytest.fixture(scope="module")
def html() -> str:
    return (SITE / "index.html").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def pagina(html) -> Coletor:
    coletor = Coletor()
    coletor.feed(html)
    return coletor


@pytest.fixture(scope="module")
def demo_js() -> str:
    return (SITE / "demo.js").read_text(encoding="utf-8")


def tamanho_png(caminho: Path) -> tuple[int, int]:
    cabeca = caminho.read_bytes()[:24]
    assert cabeca[:8] == b"\x89PNG\r\n\x1a\n", f"{caminho.name} não é PNG"
    return struct.unpack(">II", cabeca[16:24])


# ---------- Estrutura e arquivos ----------

def test_arquivos_locais_existem(pagina):
    for tag, attrs in pagina.tags:
        for campo in ("src", "href"):
            alvo = attrs.get(campo)
            if not alvo or tag == "a" and alvo.startswith(("#", "https://", "mailto:")):
                continue
            if alvo.startswith("https://"):
                continue
            assert (SITE / alvo.split("#")[0].split("?")[0]).is_file(), f"<{tag} {campo}={alvo}> não existe"


def test_toda_imagem_tem_texto_alternativo(pagina):
    for tag, attrs in pagina.tags:
        if tag == "img":
            assert "alt" in attrs, f"imagem sem alt: {attrs.get('src')}"


def test_ids_unicos_e_referencias_aria_existem(pagina):
    ids = [attrs["id"] for _, attrs in pagina.tags if attrs.get("id")]
    assert len(ids) == len(set(ids)), "id repetido"
    for _, attrs in pagina.tags:
        for campo in ("aria-controls", "aria-labelledby", "for"):
            if attrs.get(campo):
                for alvo in attrs[campo].split():
                    assert alvo in ids, f"{campo}={alvo} aponta para id inexistente"


def test_abas_tem_paineis(pagina):
    abas = [a for t, a in pagina.tags if a.get("role") == "tab"]
    paineis = {a["id"] for t, a in pagina.tags if a.get("role") == "tabpanel"}
    assert len(abas) == 4
    assert {a["aria-controls"] for a in abas} == paineis
    assert sum(1 for a in abas if a.get("aria-selected") == "true") == 1


def test_capturas_do_computador_existem_nos_dois_temas():
    for nome in TELAS:
        for sufixo in ("", "-escuro"):
            caminho = SITE / "telas" / f"{nome}{sufixo}.png"
            assert caminho.is_file(), caminho.name
            assert tamanho_png(caminho) == (1280, 800), caminho.name


def test_script_lista_as_mesmas_telas_que_as_capturas(demo_js):
    chaves = re.findall(r'^\s*\["(\w+)", "[^"]+", "', demo_js, flags=re.M)
    assert tuple(chaves) == TELAS
    assert tuple(capturar_telas.PAGINAS) == TELAS


def test_json_ld_valido_e_capturas_publicadas(pagina):
    blocos = [texto for attrs, texto in pagina.scripts if attrs.get("type") == "application/ld+json"]
    assert len(blocos) == 1
    dados = json.loads(blocos[0])
    app = dados["@graph"][0]
    for url in app["screenshot"]:
        assert url.startswith("https://thaynabds.github.io/CongoGreyParrot/")
        assert (SITE / url.split("/CongoGreyParrot/", 1)[1]).is_file()


def test_sitemap_robots_e_icones():
    for nome in ("sitemap.xml", "robots.txt", "favicon.png", "icone.png", "og-image.png"):
        assert (SITE / nome).is_file(), nome


# ---------- Segurança ----------

def test_politica_de_seguranca_rigida(pagina):
    csp = next(a["content"] for t, a in pagina.tags if t == "meta" and a.get("http-equiv") == "Content-Security-Policy")
    regras = dict(parte.strip().split(" ", 1) for parte in csp.split(";") if parte.strip())
    assert regras["default-src"] == "'self'"
    assert regras["script-src"] == "'self'"
    assert regras["connect-src"] == "'self'"
    assert regras["object-src"] == "'none'"
    assert regras["base-uri"] == "'none'"
    assert "unsafe" not in csp


def test_sem_script_embutido_nem_eventos_inline(pagina):
    for attrs, texto in pagina.scripts:
        if attrs.get("type") == "application/ld+json":
            continue
        assert attrs.get("src") and not texto.strip(), "script embutido fura a CSP"
    for tag, attrs in pagina.tags:
        assert not any(nome.startswith("on") for nome in attrs), f"evento inline em <{tag}>"
        assert "style" not in attrs, f"style inline em <{tag}> fura a CSP"


def test_links_externos_so_https(pagina):
    for tag, attrs in pagina.tags:
        alvo = attrs.get("href") or attrs.get("src") or ""
        assert not alvo.startswith("http://"), alvo
        assert not alvo.lower().startswith("javascript:"), alvo


def test_script_nao_monta_html_a_partir_de_texto(demo_js):
    for proibido in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert proibido not in demo_js, proibido
    # Os únicos pedidos de rede são os dois JSON do mesmo endereço.
    assert sorted(re.findall(r"fetch\(([^,)]+)", demo_js)) == ['"testes-historico.json"', '"testes.json"']


def test_nenhum_dado_pessoal_nos_arquivos_publicados():
    padroes = [re.compile(rb"/home/[a-z]"), re.compile(rb"thaynabdstec@"), re.compile(rb"[\w.+-]+@gmail\.com"),
               re.compile(rb"Documentos/Projetos")]
    for arquivo in SITE.rglob("*"):
        if arquivo.is_file() and arquivo.suffix in {".html", ".js", ".css", ".json", ".xml", ".txt"}:
            conteudo = arquivo.read_bytes()
            for padrao in padroes:
                assert not padrao.search(conteudo), f"{arquivo.name}: {padrao.pattern!r}"


def test_png_sem_metadados_de_texto():
    # Capturas não podem levar caminho, usuário ou programa em blocos tEXt/iTXt.
    for png in (SITE / "telas").glob("*.png"):
        dados = png.read_bytes()
        assert b"tEXt" not in dados and b"iTXt" not in dados and b"zTXt" not in dados, png.name


def test_captura_recusa_tela_com_pasta_pessoal(monkeypatch):
    class Campo:
        def __init__(self, texto):
            self._texto = texto

        def text(self):
            return self._texto

    class Janela:
        def __init__(self, textos):
            self.textos = textos

        def findChildren(self, tipo):  # noqa: N802 - nome do Qt
            return [Campo(t) for t in self.textos]

    monkeypatch.setattr(capturar_telas, "PROIBIDOS", ("/home/pessoa", "pessoa"))
    assert capturar_telas.dados_pessoais(Janela(["comando: /home/pessoa/app/bin/mcp"]), (Campo,))
    assert capturar_telas.dados_pessoais(Janela(["~/CongoGreyParrot/bin/mcp"]), (Campo,)) == ""


# ---------- README ----------

def test_readme_aponta_para_a_pagina_publicada():
    for nome in ("README.md", "README.en.md", "README.es.md", "README.zh.md"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert "congo-demo" not in texto, f"{nome} tem link quebrado"
        assert PAGINA_PUBLICADA in texto, f"{nome} sem link para a página"
        assert "img.shields.io/endpoint" in texto and "testes-badge.json" in texto, f"{nome} sem contador de testes"


# ---------- Contador de testes ----------

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="4">
<testcase name="a"/><testcase name="b"/>
<testcase name="c"><failure message="x"/></testcase>
<testcase name="d"><skipped/></testcase>
</testsuite></testsuites>"""


def test_contador_soma_relatorios(tmp_path):
    (tmp_path / "desktop.xml").write_text(JUNIT, encoding="utf-8")
    (tmp_path / "desktop__2.xml").write_text(JUNIT.replace('<testcase name="c"><failure message="x"/></testcase>', ""), encoding="utf-8")
    suites = contar_testes.somar(tmp_path)
    assert suites == [{"chave": "desktop", "nome": "Computador (Linux)", "total": 7, "falharam": 1, "pulados": 2, "passaram": 4}]


def test_contador_grava_json_e_falha_se_algum_teste_falhou(tmp_path, capsys):
    rel = tmp_path / "rel"
    rel.mkdir()
    (rel / "site.xml").write_text(JUNIT, encoding="utf-8")
    saida = tmp_path / "saida"
    codigo = contar_testes.main([str(rel), "--saida", str(saida),
                                 "--execucao", "https://github.com/thaynabds/CongoGreyParrot/actions/runs/123",
                                 "--commit", "abcdef1234567"])
    assert codigo == 1
    dados = json.loads((saida / "testes.json").read_text(encoding="utf-8"))
    assert (dados["total"], dados["passaram"], dados["falharam"], dados["pulados"]) == (4, 2, 1, 1)
    assert dados["execucao"].endswith("/runs/123")
    selo = json.loads((saida / "testes-badge.json").read_text(encoding="utf-8"))
    assert selo == {"schemaVersion": 1, "label": "testes", "message": "1 de 4 falhando", "color": "red"}
    assert "| Página do projeto | 4 | 2 | 1 | 1 |" in capsys.readouterr().out


def test_contador_passa_quando_tudo_passa(tmp_path):
    (tmp_path / "mcp.xml").write_text('<testsuite><testcase name="a"/><testcase name="b"/></testsuite>', encoding="utf-8")
    assert contar_testes.main([str(tmp_path), "--saida", str(tmp_path / "s")]) == 0
    selo = json.loads((tmp_path / "s" / "testes-badge.json").read_text(encoding="utf-8"))
    assert selo["message"] == "2 passando" and selo["color"] == "brightgreen"


def test_contador_ignora_url_de_execucao_estranha():
    dados = contar_testes.montar([], "https://exemplo.com/roubo", "não-é-commit")
    assert "execucao" not in dados and "commit" not in dados


def test_contador_recusa_xml_com_entidades(tmp_path):
    ruim = tmp_path / "x.xml"
    ruim.write_text('<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaa">]><testsuite><testcase name="&a;"/></testsuite>')
    with pytest.raises(ValueError):
        contar_testes.ler_relatorio(ruim)


def test_contador_sem_relatorios_falha(tmp_path):
    assert contar_testes.main([str(tmp_path), "--saida", str(tmp_path / "s")]) == 1
