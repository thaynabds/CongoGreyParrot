"""Testes do projeto inteiro: scripts de instalação, configurações, Flatpak, Android, Foundry e MCP.

Antes, parte disto já rodava no GitHub (bash -n, node --check, JSON) sem entrar no contador.
Agora cada verificação é um teste com nome próprio. Precisa de: pytest, pyyaml, bash e node.
"""

from __future__ import annotations

import json
import py_compile
import re
import shutil
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
APP_ID = "io.github.thaynabds.CongoGreyParrot"
FLATPAK = RAIZ / "congo-grey-parrot-desktop" / "flatpak"
ANDROID = RAIZ / "congo-grey-parrot-android" / "app"
FOUNDRY = RAIZ / "congo-grey-parrot-discord" / "foundry" / "congo-grey-parrot"
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


def versionados(*padroes: str) -> list[Path]:
    # Inclui arquivos novos ainda não commitados (mas não os ignorados pelo .gitignore).
    saida = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", *padroes], cwd=RAIZ, capture_output=True, text=True, check=True).stdout
    return [RAIZ / linha for linha in saida.splitlines() if linha and not linha.startswith("site/")]


def rel(caminho: Path) -> str:
    return str(caminho.relative_to(RAIZ))


SCRIPTS = versionados("*.sh")
JSONS = versionados("*.json")
XMLS = versionados("*.xml")
PROGRAMAS = ["congo-grey-parrot-desktop", "congo-grey-parrot-discord", "congo-grey-parrot-reunioes", "congo-grey-parrot-android", "mcp", "scripts", "testes-site", "testes-projeto"]


# ---------- Scripts de instalação ----------

@pytest.mark.parametrize("script", SCRIPTS, ids=rel)
def test_script_shell_sem_erro_de_sintaxe(script):
    resultado = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stderr


# Bibliotecas carregadas com "source" pelos instaladores: só definem funções.
BIBLIOTECAS = {"garantir-python.sh"}


def test_bibliotecas_shell_sao_carregadas_pelos_instaladores():
    for nome in BIBLIOTECAS:
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert not re.search(r"^(?!\s|#|\w+\(\)|\}|$).+", texto, re.M), f"{nome} tem comando fora de função"
        usam = [s for s in SCRIPTS if f"source \"$root/../{nome}\"" in s.read_text(encoding="utf-8")]
        assert len(usam) == 3, f"{nome} carregado por {len(usam)} instaladores"


@pytest.mark.parametrize("script", [s for s in SCRIPTS if s.name not in BIBLIOTECAS], ids=rel)
def test_script_shell_para_no_primeiro_erro(script):
    texto = script.read_text(encoding="utf-8")
    assert texto.startswith("#!"), "sem shebang"
    assert re.search(r"^\s*set -[a-z]*e", texto, re.M), "sem set -e: um passo falho seguiria em frente"


@pytest.mark.parametrize("script", SCRIPTS, ids=rel)
def test_script_shell_nao_baixa_e_executa_direto(script):
    texto = script.read_text(encoding="utf-8")
    assert not re.search(r"(curl|wget)[^|\n]*\|\s*(sudo\s+)?(ba)?sh", texto), "baixa e executa sem conferir"
    assert "chmod 777" not in texto and "chmod -R 777" not in texto


@pytest.mark.parametrize("script", [s for s in SCRIPTS if s.name in {"instalar.sh", "garantir-python.sh"} and s.parent == RAIZ], ids=rel)
def test_instalador_da_raiz_e_executavel(script):
    modo = subprocess.run(["git", "ls-files", "-s", rel(script)], cwd=RAIZ, capture_output=True, text=True).stdout.split()[0]
    assert script.name != "instalar.sh" or modo == "100755", "instalar.sh precisa ser executável (./instalar.sh do README)"


# ---------- Código Python ----------

@pytest.mark.parametrize("pasta", PROGRAMAS)
def test_todo_python_compila(pasta, tmp_path):
    arquivos = [p for p in versionados(f"{pasta}/*.py")]
    if pasta == "congo-grey-parrot-android":
        arquivos = [p for p in arquivos if p.suffix == ".py"]
    assert arquivos, f"nenhum .py versionado em {pasta}"
    for arquivo in arquivos:
        py_compile.compile(str(arquivo), cfile=str(tmp_path / "x.pyc"), doraise=True)


@pytest.mark.parametrize("pasta", ["congo-grey-parrot-desktop", "congo-grey-parrot-discord", "congo-grey-parrot-reunioes"])
def test_pyproject_valido(pasta):
    dados = tomllib.loads((RAIZ / pasta / "pyproject.toml").read_text(encoding="utf-8"))
    projeto = dados["project"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", projeto["version"])
    assert projeto["name"].startswith("congo-grey-parrot")
    assert dados["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]
    for comando, alvo in projeto.get("scripts", {}).items():
        modulo = alvo.split(":")[0].replace(".", "/")
        assert any((RAIZ / pasta / "src" / f"{modulo}{fim}").exists() for fim in (".py", "/__init__.py")), f"{comando} aponta para {alvo}"


# ---------- JSON e XML ----------

@pytest.mark.parametrize("arquivo", JSONS, ids=rel)
def test_json_valido(arquivo):
    json.loads(arquivo.read_text(encoding="utf-8"))


@pytest.mark.parametrize("arquivo", XMLS, ids=rel)
def test_xml_valido(arquivo):
    texto = arquivo.read_bytes()
    assert b"<!ENTITY" not in texto
    ET.fromstring(texto)


# ---------- AI Conector (MCP) ----------

def test_configuracoes_mcp_iguais():
    assert json.loads((RAIZ / ".mcp.json").read_text()) == json.loads((RAIZ / "mcp.json").read_text())


def test_mcp_aponta_para_os_programas_e_o_vigia():
    servidores = json.loads((RAIZ / ".mcp.json").read_text())["mcpServers"]
    assert set(servidores) == {"congo-desktop", "congo-reunioes", "congo-discord", "congo-android", "congo-vigia"}
    for nome, cfg in servidores.items():
        assert not cfg["command"].startswith("/"), f"{nome}: caminho absoluto expõe a pasta pessoal"
        assert "url" not in cfg, f"{nome}: o conector só usa stdio, sem rede"
        for arg in cfg.get("args", []):
            assert (RAIZ / arg).is_file(), f"{nome}: {arg} não existe"


# ---------- Flatpak ----------

@pytest.fixture(scope="module")
def manifesto():
    return yaml.safe_load((FLATPAK / f"{APP_ID}.yml").read_text(encoding="utf-8"))


def test_flatpak_id_e_comando(manifesto):
    assert manifesto["id"] == APP_ID
    assert manifesto["command"] == "congo-grey-parrot"


def test_flatpak_modulos_existem(manifesto):
    for modulo in manifesto["modules"]:
        if isinstance(modulo, str):
            assert (FLATPAK / modulo).is_file(), modulo


def test_flatpak_dependencias_com_sha256():
    for nome in ("python3-deps.json", "python3-mcp-deps.json"):
        def fontes(no):
            if isinstance(no, dict):
                if "url" in no:
                    yield no
                for valor in no.values():
                    yield from fontes(valor)
            elif isinstance(no, list):
                for valor in no:
                    yield from fontes(valor)
        lista = list(fontes(json.loads((FLATPAK / nome).read_text())))
        assert lista, nome
        for fonte in lista:
            assert fonte["url"].startswith("https://"), fonte["url"]
            assert re.fullmatch(r"[0-9a-f]{64}", fonte.get("sha256", "")), f"{fonte['url']} sem sha256"


def test_flatpak_nao_abre_o_sistema_inteiro(manifesto):
    permissoes = manifesto.get("finish-args", [])
    for proibida in ("--filesystem=host", "--filesystem=host-os", "--filesystem=home", "--device=all", "--talk-name=org.freedesktop.Flatpak"):
        assert proibida not in permissoes, proibida
    # Pastas de mídia e documentos, e só as duas pastas de configuração que o AI Conector edita.
    # Qualquer pasta nova precisa ser revista aqui.
    pastas = {p for p in permissoes if p.startswith("--filesystem=")}
    assert pastas == {"--filesystem=xdg-music", "--filesystem=xdg-videos", "--filesystem=xdg-documents",
                      "--filesystem=xdg-download", "--filesystem=xdg-config/Claude:create", "--filesystem=~/.cursor:create"}, pastas


def test_atalho_desktop_coerente():
    texto = (FLATPAK / f"{APP_ID}.desktop").read_text(encoding="utf-8")
    campos = dict(linha.split("=", 1) for linha in texto.splitlines() if "=" in linha and not linha.startswith("#"))
    assert texto.startswith("[Desktop Entry]")
    assert campos["Type"] == "Application"
    assert campos["Icon"] == APP_ID
    assert campos["Exec"] == "congo-grey-parrot"
    assert campos["Categories"].endswith(";")


def test_metainfo_coerente_com_o_programa():
    raiz = ET.parse(FLATPAK / f"{APP_ID}.metainfo.xml").getroot()
    assert raiz.findtext("id") == APP_ID
    assert raiz.find("launchable").text == f"{APP_ID}.desktop"
    versoes = [r.get("version") for r in raiz.iter("release")]
    versao = tomllib.loads((RAIZ / "congo-grey-parrot-desktop" / "pyproject.toml").read_text())["project"]["version"]
    assert versoes[0] == versao, f"última versão do metainfo {versoes[0]} difere do pyproject {versao}"
    datas = [r.get("date") for r in raiz.iter("release")]
    assert datas == sorted(datas, reverse=True), "versões fora de ordem"
    assert raiz.find("content_rating") is not None


def test_capturas_do_flathub_existem():
    raiz = ET.parse(FLATPAK / f"{APP_ID}.metainfo.xml").getroot()
    for imagem in raiz.iter("image"):
        url = imagem.text.strip()
        assert url.startswith("https://"), url


# ---------- Android ----------

@pytest.fixture(scope="module")
def manifest_android():
    return ET.parse(ANDROID / "src" / "main" / "AndroidManifest.xml").getroot()


def test_android_sem_backup_e_sem_trafego_aberto(manifest_android):
    app = manifest_android.find("application")
    assert app.get(f"{ANDROID_NS}allowBackup") == "false"
    assert app.get(f"{ANDROID_NS}usesCleartextTraffic") != "true"


def test_android_provedor_exportado_exige_permissao(manifest_android):
    for provedor in manifest_android.iter("provider"):
        if provedor.get(f"{ANDROID_NS}exported") == "true":
            assert provedor.get(f"{ANDROID_NS}permission"), provedor.get(f"{ANDROID_NS}name")


def test_android_so_pede_o_microfone(manifest_android):
    pedidas = {p.get(f"{ANDROID_NS}name") for p in manifest_android.iter("uses-permission")}
    assert pedidas <= {"android.permission.RECORD_AUDIO"}, pedidas


def test_android_sem_permissao_de_internet(manifest_android):
    pedidas = {p.get(f"{ANDROID_NS}name") for p in manifest_android.iter("uses-permission")}
    assert "android.permission.INTERNET" not in pedidas


def test_android_recursos_usados_existem():
    textos = (ANDROID / "src" / "main" / "AndroidManifest.xml").read_text() + "".join(
        p.read_text(encoding="utf-8") for p in (ANDROID / "src" / "main" / "java").rglob("*.kt"))
    for tipo, nome in set(re.findall(r"(?:@|R\.)(drawable|xml|string|mipmap)[/.](\w+)", textos)):
        pasta = ANDROID / "src" / "main" / "res"
        if tipo == "string":
            assert f'name="{nome}"' in (pasta / "values" / "strings.xml").read_text(), nome
        else:
            assert list(pasta.glob(f"{tipo}*/{nome}.*")), f"{tipo}/{nome}"


def test_android_versao_valida():
    texto = (ANDROID / "build.gradle.kts").read_text()
    assert re.search(r'versionName = "\d+\.\d+\.\d+"', texto)
    assert 'applicationId = "org.congogreyparrot"' in texto


# ---------- Módulo do Foundry ----------

def test_foundry_manifesto_coerente():
    modulo = json.loads((FOUNDRY / "module.json").read_text())
    assert modulo["id"] == "congo-grey-parrot"
    assert re.fullmatch(r"\d+\.\d+\.\d+", modulo["version"])
    for arquivo in modulo.get("esmodules", []) + modulo.get("scripts", []) + modulo.get("styles", []):
        assert (FOUNDRY / arquivo).is_file(), arquivo


@pytest.mark.skipif(shutil.which("node") is None, reason="precisa do node")
def test_foundry_script_sem_erro_de_sintaxe():
    for arquivo in json.loads((FOUNDRY / "module.json").read_text())["esmodules"]:
        resultado = subprocess.run(["node", "--check", str(FOUNDRY / arquivo)], capture_output=True, text=True)
        assert resultado.returncode == 0, resultado.stderr


# ---------- Vozes ----------

def test_catalogo_de_vozes_so_do_repositorio_oficial():
    vozes = json.loads((RAIZ / "congo-grey-parrot-desktop" / "src" / "congo_grey_parrot" / "models" / "voices.json").read_text())
    assert vozes
    ids = [v["id"] for v in vozes]
    assert len(ids) == len(set(ids))
    for voz in vozes:
        for campo in ("model_url", "config_url"):
            assert voz[campo].startswith("https://huggingface.co/rhasspy/piper-voices/"), voz[campo]
        assert voz["model_url"].endswith(f"{voz['id']}.onnx")
        assert voz["config_url"] == voz["model_url"] + ".json"


# ---------- Repositório ----------

def test_nenhum_segredo_versionado():
    proibidos = re.compile(r"(-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{30,}|xox[bp]-[A-Za-z0-9-]{20,}|[MN][A-Za-z\d]{23}\.[\w-]{6}\.[\w-]{27})")
    for arquivo in versionados():
        if arquivo.suffix in {".png", ".jpg", ".apk", ".jar", ".mp4", ".m4a", ".wav", ".ico", ".webp", ".onnx"} or not arquivo.is_file():
            continue
        texto = arquivo.read_text(encoding="utf-8", errors="ignore")
        assert not proibidos.search(texto), rel(arquivo)


def test_arquivos_locais_fora_do_git():
    for padrao in (".env", "local.properties", ".claude/settings.local.json"):
        assert not versionados(padrao) and not versionados(f"**/{padrao}"), padrao
