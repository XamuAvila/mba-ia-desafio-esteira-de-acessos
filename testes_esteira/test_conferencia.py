"""Conferência do pedido extraído: o que o modelo devolve não passa sem estar na fala do RH."""

import pytest

from esteira.workflow.nos import conferir


@pytest.mark.parametrize(
    ("valor", "falas", "citado"),
    [
        ("Dados", ["É do time de Dados"], True),
        ("Risco", ["Admissão no time de Risco"], True),
        ("Dados", ["Admissão da Ana Souza, engenheira de dados plena"], False),
        ("Dados", ["Admissão do Rodrigo Salles como analista de produto pleno"], False),
        ("Plataforma", [], False),
    ],
)
def test_time_precisa_ter_sido_dito(valor, falas, citado):
    assert conferir.time_citado(valor, falas) is citado


@pytest.mark.parametrize(
    ("valor", "falas", "nivel"),
    [
        ("plena", ["engenheira de software plena"], "pleno"),
        ("sênior", ["engenheiro de software sênior"], "senior"),
        ("júnior", ["analista de produto júnior"], "junior"),
        ("senior", ["engenheiro de software"], None),
        ("estagiário", ["estagiário"], None),
    ],
)
def test_nivel_precisa_ter_sido_dito(valor, falas, nivel):
    assert conferir.nivel_citado(valor, falas) == nivel


@pytest.mark.parametrize(
    ("nome", "ok"),
    [("Carla Mendes", True), ("Carla", False), ("Maria Inventada", False)],
)
def test_nome_completo_precisa_ter_sido_dito(nome, ok):
    assert conferir.nome_citado(nome, ["Admissão da Carla Mendes"]) is ok


@pytest.mark.parametrize("valor", ["Risco", "time de Risco", "Time do Risco", "equipe de Risco"])
def test_time_com_palavras_sobrando(valor):
    assert conferir.nome_do_time(valor) == "Risco"


@pytest.mark.parametrize(
    "valor",
    ["engenheiro de software", "Engenheira de Software Plena", "engenheiro de software sênior"],
)
def test_cargo_com_genero_ou_nivel(valor):
    assert conferir.cargo_sem_nivel(valor) == "engenheiro de software"


@pytest.mark.parametrize(
    ("cargo", "falas", "citado"),
    [
        ("engenheiro de software", ["engenheira de software plena no time de Risco"], True),
        ("engenheiro de software", ["vem para a engenharia de software"], True),
        ("analista de produto", ["Admissão da Nina Costa", "Analista de Produto"], True),
        ("analista de produto", ["Admissão da Nina Costa, júnior no time de Risco"], False),
        ("engenheiro de dados", ["engenheiro de software"], False),
    ],
)
def test_cargo_precisa_ter_sido_dito(cargo, falas, citado):
    assert conferir.cargo_citado(cargo, falas) is citado
