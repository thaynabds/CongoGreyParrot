"""Testes do vigia. Não usam a rede: as páginas são fixas e o banco fica em pasta temporária."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from vigia import exportar, inscricao, motor  # noqa: E402
from vigia.armazem import Armazem  # noqa: E402
from vigia.extrair import extrair  # noqa: E402
from vigia.motor import UrlInsegura, checar_url, vigiar_fonte  # noqa: E402
from vigia.relevancia import campos, destacar, resumir  # noqa: E402


@pytest.fixture
def store(tmp_path):
    s = Armazem(tmp_path / "vigia.db")
    yield s
    s.fechar()


# --- endereços seguros ---------------------------------------------------------

@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "javascript:alert(1)",
    "ftp://exemplo.com/x",
    "https://usuario:senha@exemplo.com/",
    "http://localhost:8080/",
    "http://127.0.0.1/",
    "http://10.0.0.5/",
    "http://192.168.1.1/",
    "http://169.254.169.254/latest/meta-data",
    "http://[::1]/",
    "http://servidor.local/",
])
def test_recusa_enderecos_inseguros(url):
    with pytest.raises(UrlInsegura):
        checar_url(url, resolver=False)


def test_aceita_endereco_publico_sem_resolver():
    checar_url("https://www.mlh.com/seasons/2027/events", resolver=False)


# --- extração ------------------------------------------------------------------

PAGINA = """
<html><head><title>Bootcamp Exemplo</title></head>
<body>
  <nav><a href="/menu">Menu que não é conteúdo</a></nav>
  <script>var x = "não deve aparecer";</script>
  <h1>Programa gratuito</h1>
  <p>Inscrições até 15/03/2027. Vagas limitadas para estágio.</p>
  <a href="/sobre" title="Analista de Sistemas - Prefeitura de X">Prefeitura de X</a>
  <a href="javascript:alert(1)">não deve virar link</a>
  <footer>Rodapé</footer>
</body></html>
"""


def test_extrai_texto_principal_titulo_e_links():
    p = extrair(PAGINA, "https://exemplo.com/programa/")
    assert p.titulo == "Bootcamp Exemplo"
    assert "Inscrições até 15/03/2027" in p.texto
    assert "não deve aparecer" not in p.texto
    assert "Menu que não é conteúdo" not in p.texto
    assert "Rodapé" not in p.texto
    assert ("https://exemplo.com/sobre", "Analista de Sistemas - Prefeitura de X") in p.links
    assert all(url.startswith("http") for url, _ in p.links)


# --- relevância ----------------------------------------------------------------

def test_destaca_prazo_contratacao_custo_e_formato():
    texto = ("Inscrições gratuitas até 15/03/2027. Programa com chance de contratação e bolsa. "
             "Formato online, com etapa de entrevista.")
    temas = destacar(texto)
    assert set(temas) >= {"prazo", "contratacao", "custo", "formato", "proximos_passos"}
    assert temas["contratacao"].startswith("Programa com chance de contratação")


def test_campos_objetivos():
    c = campos("Abertas 20 vagas. Salário de R$ 5.211,00. Inscrições até 15/03/2027 e 20 de abril de 2027.")
    assert c["vagas"] == 20
    assert "R$ 5.211,00" in c["salarios"]
    assert "15/03/2027" in c["datas"]


def test_resumo_sem_texto_relevante_tem_pontuacao_zero():
    r = resumir("Texto qualquer sem nada de útil para a busca aqui.")
    assert r["pontuacao"] == 0 and r["temas"] == {}


# --- armazenamento -------------------------------------------------------------

def test_item_novo_gera_aviso_uma_vez(store):
    fid = store.adicionar_fonte("Teste", "https://exemplo.com/", "hackathon")
    assert store.salvar_item(fid, "https://exemplo.com/a", "Hackathon A", "hackathon", "", {}, 1) is True
    assert store.salvar_item(fid, "https://exemplo.com/a", "Hackathon A", "hackathon", "", {}, 1) is False
    assert len(store.avisos(True)) == 1


def test_etapa_so_aceita_valores_conhecidos(store):
    fid = store.adicionar_fonte("Teste", "https://exemplo.com/", "concurso")
    store.salvar_item(fid, "https://exemplo.com/b", "Edital B", "concurso", "ti", {}, 2)
    item = store.itens()[0]
    with pytest.raises(ValueError):
        store.definir_etapa(item["id"], "qualquer coisa")
    store.definir_etapa(item["id"], "inscrito")
    assert store.item(item["id"])["etapa"] == "inscrito"


def test_remover_fonte_apaga_os_itens(store):
    fid = store.adicionar_fonte("Teste", "https://exemplo.com/", "hackathon")
    store.salvar_item(fid, "https://exemplo.com/c", "C", "hackathon", "", {}, 0)
    store.remover_fonte(fid)
    assert store.itens() == []


# --- motor (rede simulada) -----------------------------------------------------

LISTA = """
<html><head><title>Hackathons</title></head><body>
  <a href="/evento-1">Hackathon de Verão</a>
  <a href="/evento-2">Hackathon de Outono</a>
  <a href="/sobre">Sobre</a>
</body></html>
"""
DETALHE = "<html><body><p>Inscrições gratuitas até 10/02/2027. Oportunidade de contratação para os vencedores.</p></body></html>"


def test_vigia_fonte_segue_detalhe_e_grava_resumo(store, monkeypatch):
    paginas = {
        "https://evento.exemplo/": LISTA,
        "https://evento.exemplo/evento-1": DETALHE,
        "https://evento.exemplo/evento-2": "<html><body><p>Sem nada útil.</p></body></html>",
    }
    monkeypatch.setattr(motor, "baixar", lambda url: paginas[url])
    fid = store.adicionar_fonte("Evento", "https://evento.exemplo/", "hackathon", "", ["hackathon"], "diaria", True)
    resultado = vigiar_fonte(store, store.fonte(fid))
    assert resultado["erro"] == ""
    assert resultado["encontrados"] == 2
    item = next(i for i in store.itens() if i["titulo"] == "Hackathon de Verão")
    assert item["resumo"]["temas"]["prazo"].startswith("Inscrições gratuitas até 10/02/2027")
    assert item["resumo"]["temas"]["contratacao"].startswith("Oportunidade de contratação")


def test_erro_de_endereco_inseguro_fica_registrado(store):
    fid = store.adicionar_fonte("Ruim", "http://127.0.0.1/", "outro", "", ["x"])
    resultado = vigiar_fonte(store, store.fonte(fid))
    assert resultado["erro"] != ""
    assert store.fonte(fid)["ultimo_erro"] != ""


# --- inscrição e exportação ----------------------------------------------------

def test_plano_de_inscricao_exige_liberacao(store):
    fid = store.adicionar_fonte("Teste", "https://exemplo.com/", "concurso")
    store.salvar_item(fid, "https://exemplo.com/d", "Edital D", "concurso", "ti", {}, 1)
    item_id = store.itens()[0]["id"]
    with pytest.raises(PermissionError):
        inscricao.plano(store, item_id, {"nome": "Ana"})
    inscricao.liberar(store, item_id)
    p = inscricao.plano(store, item_id, {"nome": "Ana", "email": ""})
    assert p["preencher_com_o_perfil"] == {"nome": "Ana"}
    assert "email" in p["faltando_no_perfil"]
    assert "cpf" in p["deixar_para_a_pessoa"]


def test_exportacao_nao_leva_dados_pessoais(store, tmp_path):
    fid = store.adicionar_fonte("Teste", "https://exemplo.com/", "bootcamp")
    store.salvar_item(fid, "https://exemplo.com/e", "Bootcamp E", "bootcamp", "", {"temas": {}, "campos": {}}, 1)
    item_id = store.itens()[0]["id"]
    store.definir_etapa(item_id, "inscrito")
    store.confirmar_inscricao(item_id)
    dados = exportar.montar(store)
    texto = json.dumps(dados, ensure_ascii=False)
    assert "inscrito" not in texto and "etapa" not in texto
    assert "confirmado" not in texto and "Novo:" not in texto
    destino = exportar.gravar(dados, tmp_path / "vigia.json")
    assert json.loads(destino.read_text(encoding="utf-8"))["itens"][0]["titulo"] == "Bootcamp E"


def test_cli_nao_tem_fonte_com_endereco_interno():
    fontes = json.loads((RAIZ / "vigia" / "fontes_publicas.json").read_text(encoding="utf-8"))
    for f in fontes:
        checar_url(f["url"], resolver=False)


def test_servidor_mcp_expoe_as_ferramentas_esperadas():
    pytest.importorskip("mcp")
    mcp_dir = str(RAIZ / "mcp")
    if mcp_dir not in sys.path:
        sys.path.insert(0, mcp_dir)
    from runtime import tool_names
    from vigia.mcp_server import build_server

    esperadas = {
        "listar_fontes", "adicionar_fonte", "configurar_fonte", "remover_fonte", "vigiar_agora",
        "listar_itens", "definir_etapa", "listar_avisos", "marcar_aviso_lido", "resumo",
        "salvar_perfil", "liberar_preenchimento", "plano_inscricao", "exportar_site",
    }
    assert set(tool_names(build_server())) == esperadas
