"""Vigia programas com chance de contratação (hackathons, bootcamps, trainees).

Lê fontes.json, baixa cada página, procura links cujo texto contenha alguma
palavra-chave e grava o resultado em resultados.json, que a página lê.

Uso: python3 vigiar.py   (só biblioteca padrão do Python)
"""

from __future__ import annotations

import json
import os
import tempfile
import unicodedata
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes.json"
RESULTADOS = PASTA / "resultados.json"
TIMEOUT_S = 20
LIMITE_BYTES = 2 * 1024 * 1024
USER_AGENT = "VigiaProgramas/1.0"


def normalizar(texto: str) -> str:
    """Minúsculas e sem acentos, para comparar palavras-chave."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).casefold()


def url_valida(url: str) -> bool:
    partes = urlsplit(url)
    return partes.scheme in ("http", "https") and bool(partes.netloc)


class ColetorLinks(HTMLParser):
    """Coleta (href, texto) de cada âncora da página."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._texto: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._href = href
                self._texto = []

    def handle_data(self, data):
        if self._href is not None:
            self._texto.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            texto = " ".join(" ".join(self._texto).split())
            self.links.append((self._href, texto))
            self._href = None


def encontrar_vagas(html: str, base: str, palavras: list[str]) -> list[dict]:
    """Links da página cujo texto contém alguma palavra-chave. Sem repetição."""
    coletor = ColetorLinks()
    coletor.feed(html)
    chaves = [normalizar(p) for p in palavras if p.strip()]
    vistos: set[str] = set()
    achados: list[dict] = []
    for href, texto in coletor.links:
        if not texto:
            continue
        if not any(chave in normalizar(texto) for chave in chaves):
            continue
        destino = urljoin(base, href)
        if not url_valida(destino) or destino in vistos:
            continue
        vistos.add(destino)
        achados.append({"titulo": texto[:200], "url": destino})
    return achados


def baixar(url: str) -> str:
    pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_S) as resposta:
        dados = resposta.read(LIMITE_BYTES + 1)
        if len(dados) > LIMITE_BYTES:
            raise ValueError("página maior que o limite")
        charset = resposta.headers.get_content_charset() or "utf-8"
    return dados.decode(charset, errors="replace")


def vigiar_fonte(fonte: dict) -> dict:
    url = fonte["url"]
    base = {"nome": fonte["nome"], "url": url, "tipo": fonte.get("tipo", "")}
    if not url_valida(url):
        return {**base, "status": "erro", "mensagem": "endereço inválido", "vagas": []}
    try:
        html = baixar(url)
    except Exception as erro:  # rede, HTTP ou limite: registra e segue
        return {**base, "status": "erro", "mensagem": type(erro).__name__, "vagas": []}
    vagas = encontrar_vagas(html, url, fonte.get("palavras", []))
    return {**base, "status": "ok", "mensagem": "", "vagas": vagas}


def gravar(dados: dict, destino: Path = RESULTADOS) -> None:
    """Grava de forma atômica para a página nunca ler um arquivo pela metade."""
    fd, temporario = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, destino)


def main() -> None:
    fontes = json.loads(FONTES.read_text(encoding="utf-8"))
    resultados = [vigiar_fonte(f) for f in fontes]
    gravar({
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fontes": resultados,
    })
    total = sum(len(r["vagas"]) for r in resultados)
    print(f"{len(resultados)} fontes verificadas, {total} links encontrados.")


if __name__ == "__main__":
    main()
