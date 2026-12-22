"""Guarda fontes, itens, etapas e avisos num SQLite local (biblioteca padrão).

O banco fica fora do repositório, na pasta de dados do usuário. Nada pessoal
(etapas, avisos, perfil) vai para o site publicado.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ETAPAS = ("novo", "interessado", "inscrito", "em_prova", "resultado", "descartado")
TIPOS = ("hackathon", "bootcamp", "trainee", "concurso", "programa", "outro")
FREQUENCIAS = {"manual": 0, "diaria": 1440, "semanal": 10080}


def caminho_padrao() -> Path:
    base = os.environ.get("VIGIA_DADOS") or str(Path.home() / ".local" / "share" / "congo-vigia")
    pasta = Path(base)
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / "vigia.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS fontes (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '',
    palavras TEXT NOT NULL DEFAULT '[]',
    frequencia TEXT NOT NULL DEFAULT 'diaria',
    seguir_links INTEGER NOT NULL DEFAULT 1,
    ativa INTEGER NOT NULL DEFAULT 1,
    ultima_execucao TEXT,
    ultimo_erro TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS itens (
    id INTEGER PRIMARY KEY,
    fonte_id INTEGER NOT NULL REFERENCES fontes(id) ON DELETE CASCADE,
    url TEXT NOT NULL UNIQUE,
    titulo TEXT NOT NULL,
    tipo TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '',
    resumo TEXT NOT NULL DEFAULT '{}',
    pontuacao INTEGER NOT NULL DEFAULT 0,
    etapa TEXT NOT NULL DEFAULT 'novo',
    visto_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS avisos (
    id INTEGER PRIMARY KEY,
    item_id INTEGER REFERENCES itens(id) ON DELETE CASCADE,
    texto TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    lido INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS inscricoes_confirmadas (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES itens(id) ON DELETE CASCADE,
    confirmado_em TEXT NOT NULL
);
"""


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Armazem:
    def __init__(self, caminho: Path | None = None) -> None:
        self.caminho = caminho or caminho_padrao()
        self.con = sqlite3.connect(self.caminho)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(SCHEMA)

    def fechar(self) -> None:
        self.con.close()

    # fontes
    def adicionar_fonte(self, nome: str, url: str, tipo: str, area: str = "", palavras: list[str] | None = None,
                        frequencia: str = "diaria", seguir_links: bool = True) -> int:
        cur = self.con.execute(
            "INSERT INTO fontes (nome, url, tipo, area, palavras, frequencia, seguir_links) VALUES (?,?,?,?,?,?,?)",
            (nome, url, tipo, area, json.dumps(palavras or []), frequencia, int(seguir_links)),
        )
        self.con.commit()
        return int(cur.lastrowid)

    def fontes(self) -> list[dict]:
        return [self._fonte(r) for r in self.con.execute("SELECT * FROM fontes ORDER BY id")]

    def fonte(self, fonte_id: int) -> dict | None:
        linha = self.con.execute("SELECT * FROM fontes WHERE id = ?", (fonte_id,)).fetchone()
        return self._fonte(linha) if linha else None

    def configurar_fonte(self, fonte_id: int, **campos) -> None:
        permitidos = {"nome", "tipo", "area", "palavras", "frequencia", "seguir_links", "ativa"}
        sujos = {k: v for k, v in campos.items() if k in permitidos and v is not None}
        if "palavras" in sujos:
            sujos["palavras"] = json.dumps(sujos["palavras"])
        if "seguir_links" in sujos:
            sujos["seguir_links"] = int(sujos["seguir_links"])
        if "ativa" in sujos:
            sujos["ativa"] = int(sujos["ativa"])
        if not sujos:
            return
        colunas = ", ".join(f"{k} = ?" for k in sujos)
        self.con.execute(f"UPDATE fontes SET {colunas} WHERE id = ?", (*sujos.values(), fonte_id))
        self.con.commit()

    def remover_fonte(self, fonte_id: int) -> None:
        self.con.execute("DELETE FROM fontes WHERE id = ?", (fonte_id,))
        self.con.commit()

    def marcar_execucao(self, fonte_id: int, erro: str = "") -> None:
        self.con.execute("UPDATE fontes SET ultima_execucao = ?, ultimo_erro = ? WHERE id = ?",
                         (agora(), erro[:200], fonte_id))
        self.con.commit()

    @staticmethod
    def _fonte(linha) -> dict:
        d = dict(linha)
        d["palavras"] = json.loads(d["palavras"])
        d["seguir_links"] = bool(d["seguir_links"])
        d["ativa"] = bool(d["ativa"])
        return d

    # itens
    def salvar_item(self, fonte_id: int, url: str, titulo: str, tipo: str, area: str,
                    resumo: dict, pontuacao: int) -> bool:
        """Grava item novo. Devolve True só se for a primeira vez que ele aparece."""
        cur = self.con.execute(
            "INSERT OR IGNORE INTO itens (fonte_id, url, titulo, tipo, area, resumo, pontuacao, visto_em) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (fonte_id, url, titulo[:300], tipo, area, json.dumps(resumo, ensure_ascii=False), pontuacao, agora()),
        )
        novo = cur.rowcount == 1
        if novo:
            self.con.execute("INSERT INTO avisos (item_id, texto, criado_em) VALUES (?,?,?)",
                             (cur.lastrowid, f"Novo: {titulo[:200]}", agora()))
        self.con.commit()
        return novo

    def itens(self, tipo: str | None = None, area: str | None = None, etapa: str | None = None,
              limite: int = 200) -> list[dict]:
        sql, args = "SELECT * FROM itens WHERE 1=1", []
        if tipo:
            sql += " AND tipo = ?"
            args.append(tipo)
        if area:
            codigos = [area] if isinstance(area, str) else list(area)
            # area guarda os códigos separados por vírgula; casa o código inteiro, nunca um pedaço.
            sql += " AND (" + " OR ".join("(',' || area || ',') LIKE ?" for _ in codigos) + ")"
            args.extend(f"%,{c},%" for c in codigos)
        if etapa:
            sql += " AND etapa = ?"
            args.append(etapa)
        sql += " ORDER BY pontuacao DESC, id DESC LIMIT ?"
        args.append(limite)
        return [self._item(r) for r in self.con.execute(sql, args)]

    def item(self, item_id: int) -> dict | None:
        linha = self.con.execute("SELECT * FROM itens WHERE id = ?", (item_id,)).fetchone()
        return self._item(linha) if linha else None

    def definir_etapa(self, item_id: int, etapa: str) -> None:
        if etapa not in ETAPAS:
            raise ValueError("Etapa desconhecida.")
        self.con.execute("UPDATE itens SET etapa = ? WHERE id = ?", (etapa, item_id))
        self.con.commit()

    @staticmethod
    def _item(linha) -> dict:
        d = dict(linha)
        d["resumo"] = json.loads(d["resumo"])
        return d

    # avisos
    def avisos(self, somente_nao_lidos: bool = True) -> list[dict]:
        sql = "SELECT * FROM avisos"
        if somente_nao_lidos:
            sql += " WHERE lido = 0"
        return [dict(r) for r in self.con.execute(sql + " ORDER BY id DESC LIMIT 200")]

    def marcar_aviso_lido(self, aviso_id: int) -> None:
        self.con.execute("UPDATE avisos SET lido = 1 WHERE id = ?", (aviso_id,))
        self.con.commit()

    # confirmação de preenchimento de inscrição
    def confirmar_inscricao(self, item_id: int) -> None:
        self.con.execute("INSERT INTO inscricoes_confirmadas (item_id, confirmado_em) VALUES (?,?)", (item_id, agora()))
        self.con.commit()

    def inscricao_confirmada(self, item_id: int) -> bool:
        linha = self.con.execute(
            "SELECT 1 FROM inscricoes_confirmadas WHERE item_id = ? ORDER BY id DESC LIMIT 1", (item_id,)
        ).fetchone()
        return linha is not None
