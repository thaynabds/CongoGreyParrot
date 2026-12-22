"""Perfil da pessoa: edição à mão e sugestão de preenchimento pelos rótulos do formulário.

Só dados comuns entram no perfil (CAMPOS_PERFIL). Dados sensíveis (CPF, senha, documento,
conta, pagamento, código, assinatura, aceite de termos) nunca são sugeridos: sempre ficam
com a pessoa, mesmo que um formulário peça.

Uso:
    python3 -m vigia.perfil ver
    python3 -m vigia.perfil editar      # pergunta campo a campo; Enter mantém, "-" apaga
"""

from __future__ import annotations

import sys

from .inscricao import CAMPOS_PERFIL, ler_perfil, perfil_padrao, salvar_perfil
from .relevancia import normalizar

NOMES = {
    "nome": "Nome completo",
    "email": "E-mail",
    "telefone": "Telefone / WhatsApp",
    "cidade": "Cidade",
    "estado": "Estado (UF)",
    "formacao": "Formação",
    "experiencia": "Experiência profissional (resumo)",
    "idiomas": "Idiomas",
    "links": "Links (LinkedIn, GitHub, portfólio)",
}

# Rótulos de formulário que casam com cada campo do perfil (sem acento, minúsculas).
SINONIMOS = {
    "nome": ["nome", "name", "nome completo"],
    "email": ["e-mail", "email", "correio eletronico"],
    "telefone": ["telefone", "celular", "whatsapp", "phone", "contato"],
    "cidade": ["cidade", "municipio", "city"],
    "estado": ["estado", "uf", "state"],
    "formacao": ["formacao", "escolaridade", "graduacao", "curso", "education"],
    "experiencia": ["experiencia", "resumo profissional", "experience"],
    "idiomas": ["idioma", "idiomas", "lingua", "language"],
    "links": ["linkedin", "github", "portfolio", "website", "site", "link"],
}

# Nunca sugerir: a pessoa preenche. Testado antes de qualquer sinônimo.
SENSIVEIS = [
    "senha", "password", "codigo", "cpf", "rg", "documento", "nascimento", "cartao", "conta",
    "banco", "agencia", "pagamento", "assinatura", "aceite", "termos", "pix", "cnh", "passaporte",
]


def _tem(texto: str, termo: str) -> bool:
    """Começo de palavra; termos de até 3 letras pedem palavra inteira."""
    import re
    fim = r"(?![\w])" if len(termo) <= 3 else ""
    return re.search(r"(?<![\w])" + re.escape(termo) + fim, texto) is not None


def mapear(rotulos: list[str], dados: dict | None = None) -> dict:
    """Diz, para cada rótulo do formulário, se o perfil tem o valor, se falta, ou se é com a pessoa."""
    dados = dados if dados is not None else ler_perfil()
    preencher: dict[str, str] = {}
    faltando: list[str] = []
    deixar: list[str] = []
    sem_correspondencia: list[str] = []
    for rotulo in rotulos:
        r = normalizar(rotulo).strip()
        if not r:
            continue
        if any(_tem(r, s) for s in SENSIVEIS):
            deixar.append(rotulo)
            continue
        campo = next((c for c in CAMPOS_PERFIL if any(_tem(r, s) for s in SINONIMOS.get(c, []))), None)
        if campo is None:
            sem_correspondencia.append(rotulo)
        elif dados.get(campo):
            preencher[rotulo] = dados[campo]
        else:
            faltando.append(f"{rotulo} (campo do perfil: {NOMES[campo]})")
    return {
        "preencher_com_o_perfil": preencher,
        "faltando_no_perfil": faltando,
        "deixar_para_a_pessoa": deixar,
        "sem_correspondencia": sem_correspondencia,
        "regra": "Preencha só o que está em preencher_com_o_perfil, confira com a pessoa e não envie o formulário.",
    }


def editar_interativo(entrada=input, saida=print) -> None:
    """Pergunta campo a campo. Enter mantém o valor atual, '-' apaga, outro texto troca."""
    atual = ler_perfil()
    novo: dict[str, str] = {}
    for campo in CAMPOS_PERFIL:
        valor_atual = atual.get(campo, "")
        mostra = valor_atual or "(vazio)"
        resposta = entrada(f"{NOMES[campo]} [{mostra}]: ").strip()
        if resposta == "-":
            novo[campo] = ""
        elif resposta:
            novo[campo] = resposta
        else:
            novo[campo] = valor_atual
    salvar_perfil(novo)
    saida(f"Perfil salvo em {perfil_padrao()}")


def ver() -> str:
    dados = ler_perfil()
    linhas = [f"{NOMES[c]}: {dados.get(c) or '(vazio)'}" for c in CAMPOS_PERFIL]
    return "\n".join(linhas) + f"\n\nArquivo: {perfil_padrao()}"


def main(argv: list[str]) -> int:
    comando = argv[0] if argv else "ver"
    if comando == "ver":
        print(ver())
        return 0
    if comando == "editar":
        try:
            editar_interativo()
        except (KeyboardInterrupt, EOFError):
            print("\nNada foi salvo.", file=sys.stderr)
            return 1
        return 0
    print("Use: python3 -m vigia.perfil ver | editar", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
