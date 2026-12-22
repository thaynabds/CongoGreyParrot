"""Áreas de busca para concursos. Cada área tem termos que aparecem nos editais."""

AREAS: dict[str, dict] = {
    "ti": {
        "nome": "Tecnologia da informação",
        "termos": [
            "tecnologia da informação", "informática", "analista de sistemas", "desenvolvedor",
            "desenvolvedora", "programador", "programação", "engenheiro de software", "banco de dados",
            "analista de dados", "ciência de dados", "suporte de TI", "redes de computadores",
        ],
    },
    "administracao": {
        "nome": "Administração",
        "termos": ["administrador", "assistente administrativo", "técnico administrativo", "gestão pública"],
    },
    "educacao": {
        "nome": "Educação",
        "termos": ["professor", "pedagogo", "magistério", "docente"],
    },
    "saude": {
        "nome": "Saúde",
        "termos": ["enfermeiro", "técnico de enfermagem", "médico", "farmacêutico", "fisioterapeuta"],
    },
}


def termos_da_area(chave: str) -> list[str]:
    if chave not in AREAS:
        raise ValueError("Área desconhecida. Use uma destas: " + ", ".join(AREAS))
    return list(AREAS[chave]["termos"])
