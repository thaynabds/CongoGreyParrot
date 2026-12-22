"""Árvore de áreas e profissões. Cada código é um caminho com pontos: ti, ti.dados, ti.dados.cientista.

Uma pessoa pode escolher qualquer nó (área, subárea ou profissão) e vários ao mesmo tempo.
Um item guarda todos os códigos de que faz parte, com os ancestrais, então filtrar por "ti"
traz tudo de TI e filtrar por "ti.dados.cientista" traz só essa profissão.
Os termos ficam sem acento; a comparação ignora acento e maiúsculas.
"""

from __future__ import annotations

import re

from .relevancia import normalizar

# (código, nome, termos). O pai é o prefixo do código sem o último ponto.
CATALOGO: list[tuple[str, str, list[str]]] = [
    ("ti", "Tecnologia da informação", ["tecnologia da informação", "informática", "área de ti", "analista de ti"]),

    ("ti.desenvolvimento", "Desenvolvimento de software", ["desenvolvimento de software", "desenvolvedor", "desenvolvedora", "programador", "programadora", "programação"]),
    ("ti.desenvolvimento.frontend", "Desenvolvedor front-end", ["front-end", "frontend", "desenvolvedor web", "react", "angular", "vue.js"]),
    ("ti.desenvolvimento.backend", "Desenvolvedor back-end", ["back-end", "backend", "java", "python", "node.js", "c#", ".net", "php", "spring boot", "golang"]),
    ("ti.desenvolvimento.mobile", "Desenvolvedor mobile", ["desenvolvedor mobile", "android", "ios", "flutter", "react native", "kotlin", "swift"]),
    ("ti.desenvolvimento.fullstack", "Desenvolvedor full stack", ["full stack", "fullstack"]),
    ("ti.desenvolvimento.engenheiro", "Engenheiro de software", ["engenheiro de software", "engenharia de software"]),
    ("ti.desenvolvimento.jogos", "Desenvolvedor de jogos", ["desenvolvedor de jogos", "unity", "unreal engine", "game developer"]),

    ("ti.dados", "Dados e inteligência artificial", ["ciência de dados", "analise de dados", "análise de dados", "inteligência artificial", "machine learning", "aprendizado de máquina"]),
    ("ti.dados.analista", "Analista de dados", ["analista de dados", "business intelligence", "power bi", "analista de bi"]),
    ("ti.dados.cientista", "Cientista de dados", ["cientista de dados", "machine learning", "aprendizado de máquina", "inteligência artificial"]),
    ("ti.dados.engenheiro", "Engenheiro de dados", ["engenheiro de dados", "etl", "big data", "data engineer"]),
    ("ti.dados.banco", "Banco de dados", ["banco de dados", "dba", "administrador de banco de dados", "sql", "postgresql", "oracle"]),

    ("ti.infraestrutura", "Infraestrutura e redes", ["infraestrutura de ti", "infraestrutura de tecnologia"]),
    ("ti.infraestrutura.redes", "Redes", ["redes de computadores", "administrador de redes", "analista de redes", "cisco"]),
    ("ti.infraestrutura.suporte", "Suporte técnico", ["suporte de ti", "suporte técnico", "suporte de informática", "helpdesk", "help desk", "técnico de informática", "suporte ao usuário"]),
    ("ti.infraestrutura.sistemas", "Administração de sistemas e servidores", ["administrador de sistemas", "administrador de servidores", "linux", "windows server"]),
    ("ti.infraestrutura.nuvem", "Nuvem e DevOps", ["devops", "cloud", "computação em nuvem", "aws", "azure", "kubernetes", "site reliability"]),

    ("ti.seguranca", "Segurança da informação", ["segurança da informação", "cibersegurança", "segurança cibernética", "segurança de dados"]),
    ("ti.seguranca.analista", "Analista de segurança", ["analista de segurança", "analista de segurança da informação"]),
    ("ti.seguranca.pentest", "Teste de invasão", ["pentest", "pentester", "teste de invasão", "hacker ético"]),

    ("ti.qualidade", "Qualidade e testes", ["teste de software", "garantia da qualidade", "qualidade de software", "qa"]),
    ("ti.qualidade.testador", "Analista de testes", ["analista de testes", "testador", "test automation", "automação de testes"]),

    ("ti.sistemas", "Análise, gestão e produtos", ["análise de sistemas", "analise de sistemas"]),
    ("ti.sistemas.analista", "Analista de sistemas", ["analista de sistemas", "analista de requisitos", "analista de negócios"]),
    ("ti.sistemas.gestao", "Gestão de projetos de TI", ["gerente de projetos de ti", "gerente de ti", "scrum master", "gerente de projetos"]),
    ("ti.sistemas.produto", "Produto digital", ["product owner", "gerente de produto digital"]),
    ("ti.sistemas.erp", "Sistemas ERP", ["sap", "erp", "protheus", "totvs"]),

    ("ti.experiencia", "Design e experiência do usuário", ["experiência do usuário", "design de interface", "ux", "ui designer"]),

    ("ti.embarcados", "Sistemas embarcados e IoT", ["sistemas embarcados", "iot", "internet das coisas", "microcontrolador"]),

    ("ti.arquitetura", "Arquitetura de software", ["arquiteto de software", "arquiteta de software", "arquiteto de soluções", "arquitetura de software", "solution architect"]),
    ("ti.ia", "Inteligência artificial", ["engenheiro de ia", "engenheira de ia", "engenheiro de machine learning", "ia generativa", "llm", "prompt engineer", "mlops", "inteligência artificial"]),
    ("ti.governanca", "Governança, risco e compliance", ["governança de ti", "compliance de ti", "encarregado de dados", "dpo", "lgpd", "analista de riscos de ti", "auditoria de ti"]),
    ("ti.servicos", "Gestão de serviços de TI", ["itil", "service desk", "gestor de serviços de ti", "gerente de serviços de ti", "gestão de serviços de ti"]),
    ("ti.hardware", "Hardware e manutenção de computadores", ["manutenção de computadores", "técnico em informática", "hardware", "técnico em eletrônica", "montagem de computadores"]),
    ("ti.telecom", "Telecomunicações", ["telecomunicações", "fibra óptica", "redes 5g", "telefonia", "técnico em telecomunicações"]),
    ("ti.robotica", "Robótica e automação", ["robótica", "rpa", "automação de processos", "robô"]),
    ("ti.blockchain", "Blockchain e Web3", ["blockchain", "web3", "smart contracts", "solidity", "contratos inteligentes"]),
    ("ti.realidade", "Realidade virtual e aumentada", ["realidade virtual", "realidade aumentada", "metaverso"]),
    ("ti.desenvolvimento.cms", "Desenvolvedor de sistemas web e CMS", ["wordpress", "drupal", "joomla", "magento", "desenvolvedor de sistemas web"]),

    ("administracao", "Administração", ["administração", "administrador", "gestão pública"]),
    ("administracao.assistente", "Assistente administrativo", ["assistente administrativo", "técnico administrativo", "auxiliar administrativo"]),
    ("administracao.gestao", "Gestão e planejamento", ["analista administrativo", "analista de gestão", "gestor público", "planejamento", "analista de planejamento"]),
    ("administracao.financeiro", "Finanças e contabilidade", ["contador", "contadora", "contabilidade", "analista financeiro", "tesoureiro", "auditor"]),
    ("administracao.recursos_humanos", "Recursos humanos", ["recursos humanos", "analista de rh", "analista de pessoal", "gestão de pessoas"]),
    ("administracao.compras", "Compras e licitações", ["licitações", "pregoeiro", "comprador", "analista de compras", "almoxarife"]),
    ("administracao.juridico", "Apoio jurídico", ["assistente jurídico", "técnico judiciário", "oficial de justiça", "analista judiciário"]),
    ("administracao.atendimento", "Atendimento e secretaria", ["atendente", "recepcionista", "secretário", "secretária", "agente administrativo"]),

    ("educacao", "Educação", ["educação", "professor", "docente", "magistério"]),
    ("educacao.pedagogo", "Pedagogia e coordenação", ["pedagogo", "pedagoga", "coordenador pedagógico", "orientador educacional", "supervisor escolar"]),
    ("educacao.professor", "Professor", ["professor", "professora", "docente", "magistério"]),
    ("educacao.professor.infantil", "Educação infantil", ["educação infantil", "professor de creche", "educador infantil"]),
    ("educacao.professor.fundamental", "Ensino fundamental", ["ensino fundamental", "anos iniciais", "anos finais"]),
    ("educacao.professor.medio", "Ensino médio", ["ensino médio", "professor de ensino médio"]),
    ("educacao.professor.especial", "Educação especial e inclusão", ["educação especial", "atendimento educacional especializado", "professor de libras", "intérprete de libras"]),
    ("educacao.professor.idiomas", "Professor de idiomas", ["professor de inglês", "professor de espanhol", "língua estrangeira"]),
    ("educacao.professor.exatas", "Matemática e ciências", ["matemática", "física", "química", "biologia", "ciências"]),
    ("educacao.professor.humanas", "História, geografia e português", ["história", "geografia", "língua portuguesa", "filosofia", "sociologia"]),
    ("educacao.apoio", "Apoio escolar", ["monitor", "auxiliar de educação", "agente de apoio escolar", "merendeira", "cuidador escolar"]),
    ("educacao.bibliotecario", "Biblioteca", ["bibliotecário", "bibliotecária", "biblioteconomia"]),

    ("saude", "Saúde", ["saúde", "enfermeiro", "enfermagem"]),
    ("saude.enfermagem", "Enfermagem", ["enfermeiro", "enfermeira", "enfermagem"]),
    ("saude.enfermagem.tecnico", "Técnico de enfermagem", ["técnico de enfermagem", "auxiliar de enfermagem", "técnica de enfermagem"]),
    ("saude.medico", "Médico", ["médico generalista", "médico de família", "clínico geral", "pediatra", "cardiologista", "psiquiatra", "ginecologista"]),
    ("saude.farmaceutico", "Farmácia", ["farmacêutico", "farmacêutica", "técnico em farmácia", "auxiliar de farmácia"]),
    ("saude.fisioterapia", "Fisioterapia", ["fisioterapeuta", "fisioterapia"]),
    ("saude.nutricao", "Nutrição", ["nutricionista", "nutrição"]),
    ("saude.psicologia", "Psicologia", ["psicólogo", "psicóloga", "psicologia"]),
    ("saude.assistencia_social", "Assistência social", ["assistente social", "assistência social"]),
    ("saude.odontologia", "Odontologia", ["dentista", "cirurgião-dentista", "odontologia", "auxiliar de saúde bucal", "técnico em saúde bucal"]),
    ("saude.agente", "Agentes de saúde", ["agente comunitário de saúde", "agente de combate às endemias", "agente de saúde"]),
    ("saude.laboratorio", "Laboratório e exames", ["biomédico", "biomédica", "técnico de laboratório", "técnico em radiologia", "tecnólogo em radiologia"]),
    ("saude.administracao", "Gestão em saúde", ["gestor de saúde", "gestão em saúde", "técnico em regulação"]),

    ("veterinaria", "Veterinária", ["veterinária", "veterinário", "medicina veterinária", "zootecnia"]),
    ("veterinaria.clinica", "Clínica e atendimento animal", ["médico veterinário", "médica veterinária", "clínica veterinária", "atendimento veterinário"]),
    ("veterinaria.inspecao", "Inspeção e vigilância sanitária", ["fiscal agropecuário", "inspetor sanitário", "vigilância sanitária", "inspeção sanitária", "fiscal de defesa agropecuária"]),
    ("veterinaria.zootecnia", "Zootecnia e produção animal", ["zootecnista", "produção animal", "agropecuária"]),
    ("veterinaria.auxiliar", "Auxiliar e técnico veterinário", ["técnico veterinário", "auxiliar veterinário", "tratador de animais"]),
    ("veterinaria.laboratorio", "Laboratório veterinário", ["patologia animal", "laboratório veterinário", "análises clínicas veterinárias"]),
]

_POR_CODIGO = {codigo: {"codigo": codigo, "nome": nome, "termos": termos} for codigo, nome, termos in CATALOGO}
MAX_AREAS = 30


def pai(codigo: str) -> str | None:
    return codigo.rsplit(".", 1)[0] if "." in codigo else None


def ancestrais(codigo: str) -> list[str]:
    """O próprio código e todos os pais, do mais específico ao mais geral."""
    saida, atual = [], codigo
    while atual:
        saida.append(atual)
        atual = pai(atual)
    return saida


def catalogo() -> list[dict]:
    """Lista para o site e para o MCP: código, nome e pai de cada nó."""
    return [{"codigo": c, "nome": n, "pai": pai(c)} for c, n, _ in CATALOGO]


def valida(codigo: str) -> str:
    if codigo not in _POR_CODIGO:
        raise ValueError(f"Área desconhecida: {codigo}. Veja a lista com listar_areas.")
    return codigo


def normalizar_lista(valor) -> list[str]:
    """Aceita 'ti.dados, ti.seguranca' ou uma lista. Devolve códigos válidos, sem repetição."""
    if valor is None or valor == "":
        return []
    partes = valor if isinstance(valor, (list, tuple)) else str(valor).split(",")
    limpos: list[str] = []
    for parte in partes:
        codigo = str(parte).strip().lower()
        if not codigo:
            continue
        valida(codigo)
        if codigo not in limpos:
            limpos.append(codigo)
    if len(limpos) > MAX_AREAS:
        raise ValueError(f"Escolha até {MAX_AREAS} áreas de cada vez.")
    return limpos


def termos_de(codigos: list[str]) -> list[str]:
    """Termos de todos os nós escolhidos e de seus descendentes, sem repetição."""
    vistos: list[str] = []
    for codigo in codigos:
        for c, _, termos in CATALOGO:
            if c == codigo or c.startswith(codigo + "."):
                for t in termos:
                    if t not in vistos:
                        vistos.append(t)
    return vistos


def fechar(codigos: list[str]) -> list[str]:
    """Inclui os ancestrais de cada código. Usado para guardar um item ou uma fonte."""
    saida: list[str] = []
    for codigo in codigos:
        for a in ancestrais(codigo):
            if a not in saida:
                saida.append(a)
    return saida


def classificar(texto: str) -> list[str]:
    """Códigos cujos termos aparecem no texto, com ancestrais. Palavra inteira, sem acento."""
    t = normalizar(texto)
    achados: list[str] = []
    for codigo, _, termos in CATALOGO:
        for termo in termos:
            if re.search(r"(?<![\w])" + re.escape(normalizar(termo)) + r"(?![\w])", t):
                achados.append(codigo)
                break
    return fechar(achados)
