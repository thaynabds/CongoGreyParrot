"""Vigia as fontes: baixa as páginas, segue links de detalhe e grava os itens relevantes."""

from __future__ import annotations

import ipaddress
import re
import socket
import urllib.request
from urllib.parse import urlsplit, urljoin

from .armazem import Armazem, FREQUENCIAS
from .areas import classificar, normalizar_lista, fechar
from .extrair import extrair
from .relevancia import normalizar, resumir

TIMEOUT_S = 20
LIMITE_BYTES = 2 * 1024 * 1024
MAX_DETALHES = 15
USER_AGENT = "CongoVigia/1.0"


class UrlInsegura(ValueError):
    """Endereço que o vigia não acessa: esquema errado, rede local ou credenciais na URL."""


def _ip_literal(texto: str):
    try:
        return ipaddress.ip_address(texto)
    except ValueError:
        return None


def _ip_bloqueado(ip) -> bool:
    endereco = ipaddress.ip_address(ip) if isinstance(ip, str) else ip
    return (endereco.is_private or endereco.is_loopback or endereco.is_link_local
            or endereco.is_multicast or endereco.is_reserved or endereco.is_unspecified)


def checar_url(url: str, resolver: bool = True) -> None:
    """Levanta UrlInsegura se a URL não puder ser vigiada.

    Bloqueia rede local e loopback, inclusive quando o nome resolve para esses endereços.
    """
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https"):
        raise UrlInsegura("Só http e https.")
    if not partes.hostname:
        raise UrlInsegura("Endereço sem nome de host.")
    if partes.username or partes.password:
        raise UrlInsegura("Endereço não pode ter usuário ou senha.")
    host = partes.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise UrlInsegura("Rede local não é vigiada.")
    literal = _ip_literal(host)
    if literal is not None and _ip_bloqueado(literal):
        raise UrlInsegura("Endereço de rede local não é vigiado.")
    if resolver and literal is None:
        try:
            infos = socket.getaddrinfo(host, partes.port or 443, type=socket.SOCK_STREAM)
        except socket.gaierror as erro:
            raise UrlInsegura("Nome de host não resolve.") from erro
        for info in infos:
            if _ip_bloqueado(info[4][0].split('%')[0]):
                raise UrlInsegura("O nome aponta para rede local.")


class _RedirecionamentoChecado(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checar_url(urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_ABRIDOR = urllib.request.build_opener(_RedirecionamentoChecado)


def baixar(url: str) -> str:
    checar_url(url)
    pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with _ABRIDOR.open(pedido, timeout=TIMEOUT_S) as resposta:
        dados = resposta.read(LIMITE_BYTES + 1)
        if len(dados) > LIMITE_BYTES:
            raise ValueError("página maior que o limite")
        charset = resposta.headers.get_content_charset() or "utf-8"
    return dados.decode(charset, errors="replace")


def _mesmo_host(a: str, b: str) -> bool:
    return urlsplit(a).hostname == urlsplit(b).hostname


def _casa(texto: str, palavras: list[str]) -> bool:
    """Começo de palavra, sem acento ('hack' casa com 'HackHive'). Termos de até 3 letras
    precisam ser a palavra inteira: 'ux' não casa com 'Auxiliar' e 'sap' não casa com 'Sapucaia'."""
    t = normalizar(texto)
    for p in palavras:
        termo = normalizar(p.strip())
        if not termo:
            continue
        fim = r"(?![\w])" if len(termo) <= 3 else ""
        if re.search(r"(?<![\w])" + re.escape(termo) + fim, t):
            return True
    return False


def vigiar_fonte(store: Armazem, fonte: dict) -> dict:
    """Executa uma fonte. Devolve um resumo com novos itens e erros."""
    resultado = {"fonte": fonte["nome"], "novos": 0, "encontrados": 0, "erro": ""}
    try:
        pagina = extrair(baixar(fonte["url"]), fonte["url"])
    except Exception as erro:  # rede, HTTP, endereço inseguro: registra e segue
        mensagem = f"{type(erro).__name__}: {erro}"[:200]
        store.marcar_execucao(fonte["id"], mensagem)
        resultado["erro"] = mensagem
        return resultado

    palavras = fonte["palavras"]
    candidatos = [(u, t) for u, t in pagina.links if _casa(t, palavras)]
    if not candidatos and _casa(pagina.titulo, palavras):
        candidatos = [(fonte["url"], pagina.titulo or fonte["nome"])]

    vistos: set[str] = set()
    detalhes = 0
    for url, titulo in candidatos:
        if url in vistos:
            continue
        vistos.add(url)
        texto = titulo
        if fonte["seguir_links"] and _mesmo_host(url, fonte["url"]) and detalhes < MAX_DETALHES and url != fonte["url"]:
            detalhes += 1
            try:
                texto = extrair(baixar(url), url).texto or titulo
            except Exception:
                texto = titulo  # sem detalhe: usa o que a lista já mostra
        analise = resumir(texto)
        resultado["encontrados"] += 1
        # Áreas do item: as que o texto mostra; sem nenhuma, as escolhidas na fonte.
        areas = classificar(f"{titulo} {texto}") or fechar(normalizar_lista(fonte["area"]))
        novo = store.salvar_item(
            fonte_id=fonte["id"], url=url, titulo=titulo, tipo=fonte["tipo"], area=",".join(areas),
            resumo=analise, pontuacao=analise["pontuacao"],
        )
        resultado["novos"] += int(novo)

    store.marcar_execucao(fonte["id"], "")
    return resultado


def vigiar_tudo(store: Armazem, so_vencidas: bool = True) -> list[dict]:
    """Roda as fontes ativas. Com so_vencidas, respeita a frequência de cada uma."""
    from datetime import datetime, timedelta, timezone

    saida = []
    agora = datetime.now(timezone.utc)
    for fonte in store.fontes():
        if not fonte["ativa"]:
            continue
        intervalo = FREQUENCIAS.get(fonte["frequencia"], 0)
        if so_vencidas and intervalo == 0:
            continue
        if so_vencidas and fonte["ultima_execucao"]:
            ultima = datetime.fromisoformat(fonte["ultima_execucao"])
            if agora - ultima < timedelta(minutes=intervalo):
                continue
        saida.append(vigiar_fonte(store, fonte))
    return saida
