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
        "listar_fontes", "adicionar_fonte", "configurar_fonte", "remover_fonte", "vigiar_agora", "listar_areas",
        "listar_itens", "definir_etapa", "listar_avisos", "marcar_aviso_lido", "resumo",
        "salvar_perfil", "ver_perfil", "sugerir_preenchimento", "liberar_preenchimento", "plano_inscricao", "exportar_site",
    }
    assert set(tool_names(build_server())) == esperadas


# ---------- áreas e profissões (seleção múltipla e hierarquia) ----------

def test_classifica_profissoes_e_inclui_os_pais():
    from vigia.areas import classificar
    codigos = classificar("Vaga para Cientista de Dados com Python e Java")
    assert "ti.dados.cientista" in codigos
    assert "ti.dados" in codigos and "ti" in codigos       # pais entram junto
    assert "ti.desenvolvimento.backend" in codigos          # Python e Java são backend
    assert classificar("Concurso de enfermagem") == ["saude", "saude.tecnico"] or "saude" in classificar("Concurso de enfermagem")


def test_termo_nao_casa_pedaco_de_palavra():
    from vigia.areas import classificar
    # "java" não deve casar com "javascript" quando só há javascript
    assert "ti.desenvolvimento.backend" not in classificar("Vaga de Javascript")


def test_normalizar_aceita_varios_e_recusa_codigo_inventado():
    import pytest
    from vigia.areas import normalizar_lista
    assert normalizar_lista("ti.dados, ti.seguranca, ti.dados") == ["ti.dados", "ti.seguranca"]
    assert normalizar_lista(["ti"]) == ["ti"]
    with pytest.raises(ValueError):
        normalizar_lista("ti.inventado")


def test_filtro_por_varias_areas_casa_o_codigo_inteiro(tmp_path):
    store = Armazem(tmp_path / "v.db")
    fid = store.adicionar_fonte("F", "https://exemplo.org/", "concurso", "ti", ["x"], "manual", False)
    store.salvar_item(fid, "https://exemplo.org/a", "A", "concurso", "ti.dados,ti.dados.cientista,ti",
                      {"temas": {}, "campos": {}}, 1)
    store.salvar_item(fid, "https://exemplo.org/b", "B", "concurso", "ti.seguranca,ti", {"temas": {}, "campos": {}}, 1)
    store.salvar_item(fid, "https://exemplo.org/c", "C", "concurso", "ti.dados.cientistas,ti", {"temas": {}, "campos": {}}, 1)
    so_cientista = {i["titulo"] for i in store.itens(area=["ti.dados.cientista"])}
    assert so_cientista == {"A"}                               # "cientistas" não casa "cientista"
    duas = {i["titulo"] for i in store.itens(area=["ti.seguranca", "ti.dados"])}
    assert duas == {"A", "B"}                                  # qualquer um dos escolhidos basta
    assert {i["titulo"] for i in store.itens(area=["ti"])} == {"A", "B", "C"}   # o pai traz tudo
    store.fechar()


def test_exportacao_traz_a_arvore_e_listas_de_areas(tmp_path):
    from vigia.exportar import montar
    store = Armazem(tmp_path / "v.db")
    fid = store.adicionar_fonte("F", "https://exemplo.org/", "concurso", "ti", ["x"], "manual", False)
    store.salvar_item(fid, "https://exemplo.org/a", "A", "concurso", "ti.dados,ti", {"temas": {}, "campos": {}}, 1)
    dados = montar(store)
    assert any(n["codigo"] == "ti.dados.cientista" and n["pai"] == "ti.dados" for n in dados["areas"])
    assert dados["itens"][0]["areas"] == ["ti.dados", "ti"]
    assert dados["fontes"][0]["areas"] == ["ti"]
    store.fechar()


def test_palavra_da_fonte_casa_palavra_inteira_e_nao_pedaco():
    # Antes, "ux" casava com "Auxiliar" e "sap" com "Sapucaia", trazendo concursos que não são de TI.
    assert not motor._casa("Prefeitura abre vaga de Auxiliar administrativo", ["ux"])
    assert not motor._casa("Concurso em Sapucaia do Sul", ["sap"])
    assert motor._casa("Vaga de UX designer", ["ux"])


def test_palavra_curta_e_palavra_inteira_e_radical_casa_comeco_de_palavra():
    assert motor._casa("HackHive em Oshawa", ["hack"])          # radical casa começo de palavra
    assert motor._casa("Abertura de inscrições", ["inscri"])
    assert not motor._casa("Vaga de Auxiliar", ["ux"])           # curto só casa palavra inteira


def test_veterinario_nao_marca_medico_de_saude():
    from vigia.areas import classificar
    codigos = classificar("Concurso para médico veterinário e fiscal agropecuário")
    assert "veterinaria" in codigos and "veterinaria.clinica" in codigos
    assert "saude.medico" not in codigos


def test_areas_de_tecnologia_correlatas_existem_e_classificam():
    from vigia.areas import classificar, normalizar_lista
    assert "ti.ia" in classificar("Vaga de engenheiro de IA e LLM")
    assert "ti.governanca" in classificar("Analista de compliance de TI e LGPD")
    assert "ti.blockchain" in classificar("Desenvolvedor Solidity para contratos inteligentes")
    assert normalizar_lista("ti.arquitetura, ti.telecom") == ["ti.arquitetura", "ti.telecom"]


# ---------- perfil: edição à mão e sugestão pelos rótulos do formulário ----------

def test_sugestao_preenche_so_o_que_o_perfil_tem_e_nunca_o_sensivel():
    from vigia import perfil
    dados = {"nome": "Ana", "email": "ana@exemplo.com", "cidade": "", "links": "github.com/ana"}
    r = perfil.mapear(["Nome completo", "E-mail", "Cidade", "LinkedIn", "CPF", "Senha", "Data de nascimento", "CEP"], dados)
    assert r["preencher_com_o_perfil"] == {"Nome completo": "Ana", "E-mail": "ana@exemplo.com", "LinkedIn": "github.com/ana"}
    assert any("Cidade" in x for x in r["faltando_no_perfil"])
    assert set(r["deixar_para_a_pessoa"]) == {"CPF", "Senha", "Data de nascimento"}
    assert r["sem_correspondencia"] == ["CEP"]


def test_rotulo_sensivel_vence_sinonimo_de_contato():
    from vigia import perfil
    r = perfil.mapear(["Código de verificação do celular", "Celular"], {"telefone": "11 9999"})
    assert r["deixar_para_a_pessoa"] == ["Código de verificação do celular"]
    assert r["preencher_com_o_perfil"] == {"Celular": "11 9999"}


def test_edicao_a_mao_salva_com_permissao_restrita_e_mantem_o_que_nao_muda(tmp_path, monkeypatch):
    import os
    from vigia import perfil
    monkeypatch.setenv("VIGIA_DADOS", str(tmp_path / "vigia.db"))
    respostas = iter(["Ana Silva", "", "-", "", "", "", "", "", "github.com/ana"])
    perfil.editar_interativo(entrada=lambda _p: next(respostas), saida=lambda *_a: None)
    from vigia.inscricao import ler_perfil, perfil_padrao
    dados = ler_perfil()
    assert dados["nome"] == "Ana Silva"
    assert dados["links"] == "github.com/ana"
    assert "cidade" in dados and dados["cidade"] == ""
    assert os.stat(perfil_padrao()).st_mode & 0o077 == 0    # só a pessoa lê
