"""Prepara a inscrição: diz o que preencher, o que falta e o que fica para a pessoa.

Não envia nada, não digita senha, CPF, documento ou dado de pagamento, não cria
conta e não paga taxa. O preenchimento só é liberado depois de confirmação
explícita, para uma inscrição específica.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .armazem import Armazem, caminho_padrao

# Campos que a pessoa preenche ela mesma, sempre.
SEMPRE_DA_PESSOA = (
    "senha", "código de verificação", "cpf", "rg", "documento", "data de nascimento do documento",
    "cartão", "conta bancária", "pagamento", "assinatura", "aceite de termos",
)

CAMPOS_PERFIL = ("nome", "email", "telefone", "cidade", "estado", "formacao", "experiencia", "idiomas", "links")


def perfil_padrao() -> Path:
    return caminho_padrao().parent / "perfil.json"


def ler_perfil(caminho: Path | None = None) -> dict:
    alvo = caminho or perfil_padrao()
    if not alvo.exists():
        return {}
    return json.loads(alvo.read_text(encoding="utf-8"))


def salvar_perfil(dados: dict, caminho: Path | None = None) -> Path:
    alvo = caminho or perfil_padrao()
    alvo.parent.mkdir(parents=True, exist_ok=True)
    limpos = {k: v for k, v in dados.items() if k in CAMPOS_PERFIL}
    alvo.write_text(json.dumps(limpos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(alvo, 0o600)  # só a pessoa lê
    return alvo


def liberar(store: Armazem, item_id: int) -> None:
    if store.item(item_id) is None:
        raise ValueError("Item não encontrado.")
    store.confirmar_inscricao(item_id)


def plano(store: Armazem, item_id: int, perfil: dict | None = None) -> dict:
    """Plano de preenchimento. Só existe depois de liberar o item."""
    item = store.item(item_id)
    if item is None:
        raise ValueError("Item não encontrado.")
    if not store.inscricao_confirmada(item_id):
        raise PermissionError("Confirme esta inscrição antes: use liberar_preenchimento com confirmar=True.")
    dados = perfil if perfil is not None else ler_perfil()
    preencher = {c: dados[c] for c in CAMPOS_PERFIL if dados.get(c)}
    faltando = [c for c in CAMPOS_PERFIL if not dados.get(c)]
    return {
        "titulo": item["titulo"],
        "url": item["url"],
        "preencher_com_o_perfil": preencher,
        "faltando_no_perfil": faltando,
        "deixar_para_a_pessoa": list(SEMPRE_DA_PESSOA),
        "regra": "Preencha só os campos acima, confira com a pessoa e não envie o formulário.",
    }
