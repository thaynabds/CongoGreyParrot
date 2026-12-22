"""Servidor MCP do Vigia: fontes, execução, acompanhamento, avisos e preparo de inscrição.

Todas as ações do Hackathons e dos Concursos passam por aqui. A página do site só mostra.
Entradas são tratadas como não confiáveis: tamanho limitado, listas fechadas, sem caminhos de arquivo.
"""

from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[1]
if str(_RAIZ / "mcp") not in sys.path:
    sys.path.insert(0, str(_RAIZ / "mcp"))
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from runtime import make_server, serve, user_errors  # noqa: E402

from vigia import exportar, inscricao  # noqa: E402
from vigia.armazem import ETAPAS, FREQUENCIAS, TIPOS, Armazem  # noqa: E402
from vigia import perfil  # noqa: E402
from vigia.areas import catalogo, normalizar_lista, termos_de  # noqa: E402
from vigia.motor import UrlInsegura, checar_url, vigiar_fonte, vigiar_tudo  # noqa: E402

MAX_TEXTO = 300
MAX_PALAVRAS = 20


def _texto(valor: str, nome: str, limite: int = MAX_TEXTO) -> str:
    valor = (valor or "").strip()
    if len(valor) > limite:
        raise ValueError(f"{nome} passa de {limite} caracteres.")
    return valor


def _palavras(valor: str) -> list[str]:
    partes = [p.strip() for p in (valor or "").split(",") if p.strip()]
    if len(partes) > MAX_PALAVRAS or any(len(p) > 80 for p in partes):
        raise ValueError("Use até 20 palavras-chave, de até 80 caracteres cada.")
    return partes


def _store() -> Armazem:
    return Armazem()


def build_server():
    server = make_server("Congo Vigia")

    @server.tool()
    def listar_areas() -> str:
        """Árvore de áreas e profissões de TI e de outras áreas, com os códigos para usar em areas.
        Você pode escolher uma área inteira (ti), uma subárea (ti.dados) ou uma profissão (ti.dados.cientista),
        e vários ao mesmo tempo."""
        linhas = []
        for no in catalogo():
            nivel = no["codigo"].count(".")
            linhas.append(f"{'  ' * nivel}{no['codigo']} — {no['nome']}")
        return "\n".join(linhas)

    @server.tool()
    @user_errors(ValueError, UrlInsegura, PermissionError)
    def listar_fontes() -> str:
        """Lista as fontes vigiadas, com frequência, área e a última execução."""
        store = _store()
        try:
            linhas = [
                f"[{f['id']}] {f['nome']} ({f['tipo']}, {f['frequencia']}, "
                f"{'ativa' if f['ativa'] else 'pausada'}): {f['url']} · última: {f['ultima_execucao'] or 'nunca'}"
                + (f" · erro: {f['ultimo_erro']}" if f["ultimo_erro"] else "")
                for f in store.fontes()
            ]
            return "\n".join(linhas) or "Nenhuma fonte cadastrada."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError, UrlInsegura)
    def adicionar_fonte(nome: str, url: str, tipo: str, areas: str = "", palavras: str = "",
                        frequencia: str = "diaria", seguir_links: bool = True) -> str:
        """Adiciona uma página para vigiar. tipo: hackathon, bootcamp, trainee, concurso, programa ou outro.
        frequencia: manual, diaria ou semanal. areas: um ou mais códigos separados por vírgula
        (ex.: ti.dados.cientista, ti.seguranca); veja os códigos com listar_areas.
        palavras: lista separada por vírgula; sem ela, usa os termos das áreas escolhidas."""
        nome = _texto(nome, "nome", 120)
        url = _texto(url, "endereço", 2048)
        checar_url(url)
        if tipo not in TIPOS:
            raise ValueError("Tipo desconhecido. Use: " + ", ".join(TIPOS))
        if frequencia not in FREQUENCIAS:
            raise ValueError("Frequência desconhecida. Use: " + ", ".join(FREQUENCIAS))
        codigos = normalizar_lista(areas)
        lista = _palavras(palavras) or termos_de(codigos)
        if not lista:
            raise ValueError("Informe palavras-chave ou pelo menos uma área.")
        store = _store()
        try:
            novo_id = store.adicionar_fonte(nome, url, tipo, ",".join(codigos), lista, frequencia, seguir_links)
            return f"Fonte {novo_id} adicionada: {nome}."
        except Exception as erro:
            if "UNIQUE" in str(erro):
                raise ValueError("Esta página já está cadastrada.") from erro
            raise
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def configurar_fonte(fonte_id: int, nome: str = "", palavras: str = "", frequencia: str = "",
                         areas: str = "", seguir_links: str = "", ativa: str = "") -> str:
        """Muda palavras-chave, frequência, áreas, se segue links e se está ativa. Deixe em branco o que não muda.
        areas substitui a lista inteira de códigos.
        seguir_links e ativa: 'sim' ou 'nao'."""
        store = _store()
        try:
            if store.fonte(fonte_id) is None:
                raise ValueError("Fonte não encontrada.")
            campos: dict = {}
            if nome:
                campos["nome"] = _texto(nome, "nome", 120)
            if palavras:
                campos["palavras"] = _palavras(palavras)
            if frequencia:
                if frequencia not in FREQUENCIAS:
                    raise ValueError("Frequência desconhecida.")
                campos["frequencia"] = frequencia
            if areas:
                campos["area"] = ",".join(normalizar_lista(areas))
            if seguir_links:
                campos["seguir_links"] = seguir_links.lower() == "sim"
            if ativa:
                campos["ativa"] = ativa.lower() == "sim"
            store.configurar_fonte(fonte_id, **campos)
            return "Fonte atualizada."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def remover_fonte(fonte_id: int, confirmar: bool = False) -> str:
        """Remove uma fonte e os itens dela. Só executa com confirmar=True, depois de a pessoa aprovar."""
        if not confirmar:
            return "Não removi: peça a confirmação da pessoa e chame de novo com confirmar=True."
        store = _store()
        try:
            store.remover_fonte(fonte_id)
            return "Fonte removida."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def vigiar_agora(fonte_id: int = 0) -> str:
        """Vigia agora uma fonte (fonte_id) ou todas as ativas (0), sem esperar a frequência."""
        store = _store()
        try:
            if fonte_id:
                fonte = store.fonte(fonte_id)
                if fonte is None:
                    raise ValueError("Fonte não encontrada.")
                resultados = [vigiar_fonte(store, fonte)]
            else:
                resultados = vigiar_tudo(store, so_vencidas=False)
            linhas = [
                f"{r['fonte']}: {r['encontrados']} encontrados, {r['novos']} novos"
                + (f" · erro: {r['erro']}" if r["erro"] else "")
                for r in resultados
            ]
            return "\n".join(linhas) or "Nenhuma fonte ativa."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def listar_itens(tipo: str = "", areas: str = "", etapa: str = "", limite: int = 30) -> str:
        """Lista hackathons, bootcamps, concursos etc., do mais relevante para o menos.
        Filtros: tipo; areas (um ou mais códigos separados por vírgula, qualquer um basta);
        etapa (novo, interessado, inscrito, em_prova, resultado, descartado)."""
        if tipo and tipo not in TIPOS:
            raise ValueError("Tipo desconhecido.")
        if etapa and etapa not in ETAPAS:
            raise ValueError("Etapa desconhecida.")
        codigos = normalizar_lista(areas) or None
        store = _store()
        try:
            itens = store.itens(tipo or None, codigos, etapa or None, max(1, min(int(limite), 200)))
            linhas = []
            for i in itens:
                temas = i["resumo"].get("temas", {})
                resumo = " | ".join(f"{k}: {v}" for k, v in temas.items())
                linhas.append(f"[{i['id']}] ({i['etapa']}, pontos {i['pontuacao']}) {i['titulo']}\n  {resumo}\n  {i['url']}")
            return "\n".join(linhas) or "Nenhum item."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def definir_etapa(item_id: int, etapa: str) -> str:
        """Marca a etapa de um item: novo, interessado, inscrito, em_prova, resultado ou descartado."""
        store = _store()
        try:
            if store.item(item_id) is None:
                raise ValueError("Item não encontrado.")
            store.definir_etapa(item_id, etapa)
            return f"Etapa do item {item_id}: {etapa}."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def listar_avisos(so_nao_lidos: bool = True) -> str:
        """Lista avisos: itens novos e mudanças. Por padrão, só os não lidos."""
        store = _store()
        try:
            avisos = store.avisos(so_nao_lidos)
            return "\n".join(f"[{a['id']}] {a['texto']} ({a['criado_em']})" for a in avisos) or "Sem avisos."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def marcar_aviso_lido(aviso_id: int) -> str:
        """Marca um aviso como lido."""
        store = _store()
        try:
            store.marcar_aviso_lido(aviso_id)
            return "Aviso marcado como lido."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def resumo() -> str:
        """Contadores: fontes ativas, itens por etapa e avisos não lidos."""
        store = _store()
        try:
            fontes = store.fontes()
            itens = store.itens(limite=500)
            contagem = {e: 0 for e in ETAPAS}
            for i in itens:
                contagem[i["etapa"]] = contagem.get(i["etapa"], 0) + 1
            return (
                f"Fontes ativas: {sum(1 for f in fontes if f['ativa'])} de {len(fontes)}\n"
                f"Itens: {len(itens)} (" + ", ".join(f"{k} {v}" for k, v in contagem.items() if v) + ")\n"
                f"Avisos não lidos: {len(store.avisos(True))}"
            )
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def salvar_perfil(nome: str = "", email: str = "", telefone: str = "", cidade: str = "", estado: str = "",
                      formacao: str = "", experiencia: str = "", idiomas: str = "", links: str = "") -> str:
        """Guarda os dados que os formulários pedem, só neste computador (permissão 600).
        Não informe CPF, documentos, senhas ou dados bancários: esses ficam sempre com a pessoa."""
        dados = {
            "nome": _texto(nome, "nome", 120), "email": _texto(email, "email", 160),
            "telefone": _texto(telefone, "telefone", 40), "cidade": _texto(cidade, "cidade", 80),
            "estado": _texto(estado, "estado", 60), "formacao": _texto(formacao, "formação", 600),
            "experiencia": _texto(experiencia, "experiência", 1200), "idiomas": _texto(idiomas, "idiomas", 300),
            "links": _texto(links, "links", 600),
        }
        inscricao.salvar_perfil(dados)
        return "Perfil salvo neste computador."

    @server.tool()
    def ver_perfil() -> str:
        """Mostra o perfil guardado neste computador (campos comuns, sem dados sensíveis)."""
        return perfil.ver()

    @server.tool()
    @user_errors(ValueError)
    def sugerir_preenchimento(rotulos: str) -> str:
        """Dados os rótulos de um formulário (separados por vírgula, como lidos na página), diz o que
        preencher com o perfil, o que falta, o que fica com a pessoa (CPF, senha, pagamento etc.)
        e o que não tem correspondência. Não preenche nada sozinho."""
        lista = [r.strip() for r in (rotulos or "").split(",") if r.strip()]
        if not lista or len(lista) > 100:
            raise ValueError("Informe de 1 a 100 rótulos, separados por vírgula.")
        p = perfil.mapear([r[:120] for r in lista])
        partes = ["Preencher com o perfil:"]
        partes += [f"  {k}: {v}" for k, v in p["preencher_com_o_perfil"].items()] or ["  (nada)"]
        partes += ["Faltando no perfil:"] + ([f"  {x}" for x in p["faltando_no_perfil"]] or ["  (nada)"])
        partes += ["Com a pessoa:"] + ([f"  {x}" for x in p["deixar_para_a_pessoa"]] or ["  (nada)"])
        partes += ["Sem correspondência:"] + ([f"  {x}" for x in p["sem_correspondencia"]] or ["  (nada)"])
        partes.append(p["regra"])
        return "\n".join(partes)

    @server.tool()
    @user_errors(ValueError, PermissionError)
    def liberar_preenchimento(item_id: int, confirmar: bool = False) -> str:
        """Libera o preenchimento de uma inscrição específica. Só com confirmar=True, depois da aprovação da pessoa."""
        if not confirmar:
            return "Não liberei: a pessoa precisa aprovar esta inscrição específica."
        store = _store()
        try:
            inscricao.liberar(store, item_id)
            return "Preenchimento liberado para este item. Você continua não enviando o formulário."
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError, PermissionError)
    def plano_inscricao(item_id: int) -> str:
        """Diz o que preencher no formulário do item, o que falta no perfil e o que fica com a pessoa."""
        store = _store()
        try:
            p = inscricao.plano(store, item_id)
            preencher = "\n".join(f"  {k}: {v}" for k, v in p["preencher_com_o_perfil"].items()) or "  (perfil vazio)"
            return (
                f"{p['titulo']}\n{p['url']}\nPreencher:\n{preencher}\n"
                f"Falta no perfil: {', '.join(p['faltando_no_perfil']) or 'nada'}\n"
                f"Com a pessoa: {', '.join(p['deixar_para_a_pessoa'])}\n{p['regra']}"
            )
        finally:
            store.fechar()

    @server.tool()
    @user_errors(ValueError)
    def exportar_site() -> str:
        """Gera o JSON público do site (só dados das fontes e dos itens)."""
        store = _store()
        try:
            caminho = exportar.gravar(exportar.montar(store))
            return f"Site atualizado: {caminho}"
        finally:
            store.fechar()

    return server


def main() -> None:
    serve(build_server(), default_port=8767)


if __name__ == "__main__":
    main()
