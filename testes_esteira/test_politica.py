import pytest

from esteira import config
from esteira.politica import acessos

POLITICA = acessos.carregar(config.POLITICA)


def pares(lista):
    return {(a["sistema"], a["recurso"]) for a in lista}


def test_soma_os_tres_blocos():
    assert pares(acessos.calcular(POLITICA, "plataforma", "senior")) == {
        ("email", "conta"),
        ("github", "plataforma"),
        ("github", "infraestrutura"),
        ("chat", "geral"),
        ("chat", "avisos"),
        ("chat", "plataforma"),
        ("nuvem", "leitura-basica"),
        ("nuvem", "infra-leitura"),
        ("nuvem", "deploy-homolog"),
        ("nuvem", "deploy-producao"),
    }


def test_separa_os_sensiveis():
    comuns, sensiveis = acessos.separar_sensiveis(
        POLITICA, acessos.calcular(POLITICA, "plataforma", "senior")
    )
    assert pares(sensiveis) == {("github", "infraestrutura"), ("nuvem", "deploy-producao")}
    assert not pares(comuns) & pares(sensiveis)


@pytest.mark.parametrize(("time", "nivel"), [("juridico", "pleno"), ("dados", "estagiario")])
def test_time_ou_nivel_desconhecido_nao_concede_nada(time, nivel):
    with pytest.raises(KeyError):
        acessos.calcular(POLITICA, time, nivel)


def test_recursos_para_revogar_cobrem_toda_a_politica():
    recursos = pares(acessos.todos_os_recursos(POLITICA))
    assert {
        ("github", "infraestrutura"),
        ("chat", "risco"),
        ("nuvem", "deploy-producao"),
    } <= recursos


@pytest.mark.parametrize(
    ("nome", "email"),
    [
        ("Carla Mendes", "carla.mendes@nimbus.dev"),
        ("  João  da Silva Araújo ", "joao.araujo@nimbus.dev"),
        ("Renata Duarte", "renata.duarte@nimbus.dev"),
    ],
)
def test_email_corporativo(nome, email):
    assert acessos.email_corporativo(nome) == email


def test_email_exige_nome_e_sobrenome():
    with pytest.raises(ValueError):
        acessos.email_corporativo("Carla")
