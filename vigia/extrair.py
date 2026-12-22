"""Extrai o texto principal e os links de uma página HTML (só biblioteca padrão)."""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

# Blocos que não são conteúdo: menus, rodapés, scripts e formulários de busca.
IGNORADAS = {"script", "style", "noscript", "nav", "footer", "header", "aside", "svg", "form", "button", "iframe"}
BLOCOS = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "td", "th", "div", "section", "article", "br", "dt", "dd"}


@dataclass
class Pagina:
    titulo: str = ""
    texto: str = ""
    links: list[tuple[str, str]] = field(default_factory=list)


class _Extrator(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.pagina = Pagina()
        self._ignorar = 0
        self._em_titulo = False
        self._titulo: list[str] = []
        self._partes: list[str] = []
        self._href: str | None = None
        self._texto_link: list[str] = []
        self._titulo_link = ""

    def handle_starttag(self, tag, attrs):
        if tag in IGNORADAS:
            self._ignorar += 1
        if tag == "title":
            self._em_titulo = True
        if tag == "a":
            atributos = dict(attrs)
            href = atributos.get("href")
            if href:
                self._href = href
                self._texto_link = []
                self._titulo_link = " ".join((atributos.get("title") or "").split())
        if tag in BLOCOS:
            self._partes.append("\n")

    def handle_endtag(self, tag):
        if tag in IGNORADAS and self._ignorar:
            self._ignorar -= 1
        if tag == "title":
            self._em_titulo = False
        if tag == "a" and self._href is not None:
            texto = " ".join(" ".join(self._texto_link).split())
            # Em listas de concursos o texto do link costuma ser o órgão; o cargo fica no title.
            rotulo = self._titulo_link or texto
            destino = urljoin(self.base, self._href)
            if rotulo and urlsplit(destino).scheme in ("http", "https"):
                self.pagina.links.append((destino, rotulo))
            self._href = None
        if tag in BLOCOS:
            self._partes.append("\n")

    def handle_data(self, data):
        if self._em_titulo:
            self._titulo.append(data)
            return
        if self._ignorar:
            return
        self._partes.append(data)
        if self._href is not None:
            self._texto_link.append(data)

    def fechar(self) -> Pagina:
        self.pagina.titulo = " ".join("".join(self._titulo).split())
        linhas = [" ".join(l.split()) for l in "".join(self._partes).split("\n")]
        self.pagina.texto = "\n".join(l for l in linhas if l)
        return self.pagina


def extrair(html: str, base: str) -> Pagina:
    extrator = _Extrator(base)
    extrator.feed(html)
    extrator.close()
    return extrator.fechar()
