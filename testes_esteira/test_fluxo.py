"""Fluxo do avaliador (passos 1 a 11) com processos reais e o dublê no lugar do modelo.

Os passos dependem uns dos outros e rodam na ordem do arquivo.
"""

import asyncio
import itertools
import subprocess
import sys

import httpx
import pytest
from google.adk.models.llm_response import LlmResponse
from google.adk.workflow import RetryConfig
from google.genai import types

from esteira import config
from esteira.api.app import criar_app
from esteira.api.servico import Esteira
from esteira.conectores.http import FalhaTransitoria
from esteira.workflow.nos import provisionar
from testes_esteira.duble import ModeloDuble
from testes_esteira.processos import API, RAIZ, SERVICOS, parar, subir

SISTEMAS_URL = config.SISTEMAS_URL
API_URL = f"http://localhost:{API}"


class Ambiente:
    def __init__(self, var):
        self.var = var
        self.api = None
        self.ids: dict[str, str] = {}
        self.http = httpx.Client(timeout=180)

    def subir_api(self):
        env = {"ESTEIRA_VAR": str(self.var)}
        self.api = subir(["-m", "testes_esteira.api_com_duble"], API, env)

    def abrir(self, texto):
        r = self.http.post(f"{API_URL}/pedidos", json={"texto": texto})
        assert r.status_code == 201, r.text
        return r.json()

    def responder(self, pedido, resposta, pendencia_id=None):
        return self.http.post(
            f"{API_URL}/pedidos/{pedido['pedido_id']}/respostas",
            json={
                "pendencia_id": pendencia_id or pedido["pendencia"]["id"],
                "resposta": resposta,
            },
        )

    def estado(self, email):
        return self.http.get(f"{SISTEMAS_URL}/admin/estado", params={"email": email}).json()

    def registro(self):
        return self.http.get(f"{SISTEMAS_URL}/admin/registro").json()

    def falhas(self, corpo):
        assert self.http.post(f"{SISTEMAS_URL}/admin/falhas", json=corpo).status_code == 200

    def trilha(self, pedido_id):
        r = self.http.get(f"{API_URL}/pedidos/{pedido_id}/trilha")
        assert r.status_code == 200, r.text
        return r.json()


def verificar(email, *argumentos):
    r = subprocess.run(
        [sys.executable, "-m", "nimbus.verificar", "--pessoa", email, *argumentos],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    print(r.stdout)
    return r.returncode


def perfil(time, cargo, nivel):
    return ("--time", time, "--cargo", cargo, "--nivel", nivel)


VAZIO = {"email": False, "times_github": [], "canais": [], "papeis_nuvem": []}


@pytest.fixture(scope="module")
def amb(tmp_path_factory):
    processos = []
    ambiente = Ambiente(tmp_path_factory.mktemp("var"))
    try:
        for porta, argumentos in SERVICOS.items():
            processos.append(subir(argumentos, porta))
        ambiente.subir_api()
        yield ambiente
    finally:
        if ambiente.api:
            parar(ambiente.api)
        for processo in processos:
            parar(processo)


def test_passo_01_estado_inicial(amb):
    assert amb.http.post(f"{SISTEMAS_URL}/admin/reset").status_code == 200
    assert amb.estado("marcos.vieira@nimbus.dev")["email"] is True


def test_passo_02_admissao_completa_em_paralelo(amb):
    pedido = amb.abrir(
        "Admissão da Carla Mendes, engenheira de software plena no time de Risco, início em 10/03."
    )
    assert pedido["situacao"] == "concluido", pedido
    assert pedido["pendencia"] is None
    assert set(pedido) == {"pedido_id", "situacao", "pendencia", "pedido", "acessos"}
    assert pedido["pedido"] == {
        "tipo": "admissao",
        "pessoa": "Carla Mendes",
        "time": "risco",
        "cargo": "engenheiro-de-software",
        "nivel": "pleno",
    }
    assert {"sistema": "nuvem", "recurso": "deploy-homolog"} in pedido["acessos"]["criados"]
    assert pedido["acessos"]["revogados"] == []
    email = "carla.mendes@nimbus.dev"
    assert verificar(email, *perfil("risco", "engenheiro-de-software", "pleno")) == 0
    escritas = [c for c in amb.registro() if c["efeito"] == "criado"]
    sobrepostos = {
        frozenset((a["sistema"], b["sistema"]))
        for a, b in itertools.combinations(escritas, 2)
        if a["sistema"] != b["sistema"] and a["inicio"] < b["fim"] and b["inicio"] < a["fim"]
    }
    assert len(sobrepostos) == 6, sobrepostos


def test_passos_03_e_04_time_faltando_e_time_inexistente(amb):
    email = "rodrigo.salles@nimbus.dev"
    pedido = amb.abrir(
        "Admissão do Rodrigo Salles como analista de produto pleno, começa semana que vem."
    )
    assert pedido["situacao"] == "aguardando_resposta", pedido
    assert pedido["pendencia"]["tipo"] == "dado_faltante"
    assert "time" in pedido["pendencia"]["mensagem"]
    assert amb.estado(email) == VAZIO

    assert amb.responder(pedido, {"aprovado": True}).status_code == 422
    assert amb.responder(pedido, {"texto": "x"}, pendencia_id="nao-existe").status_code == 409

    r = amb.responder(pedido, {"texto": "É do time Jurídico"})
    assert r.status_code == 200, r.text
    segundo = r.json()
    assert segundo["situacao"] == "aguardando_resposta"
    assert "Jurídico" in segundo["pendencia"]["mensagem"]
    assert segundo["pendencia"]["id"] != pedido["pendencia"]["id"]
    assert amb.estado(email) == VAZIO

    r = amb.responder(segundo, {"texto": "É do time de Dados"})
    assert r.json()["situacao"] == "concluido", r.text
    assert verificar(email, *perfil("dados", "analista-de-produto", "pleno")) == 0


def test_passos_05_e_06_gestor_recusa(amb):
    email = "beatriz.nunes@nimbus.dev"
    pedido = amb.abrir(
        "Admissão da Beatriz Nunes, engenheira de software sênior no time de Plataforma, entra dia 01/04."
    )
    assert pedido["situacao"] == "aguardando_resposta", pedido
    assert pedido["pendencia"]["tipo"] == "aprovacao"
    assert pedido["pendencia"]["gestor"]["nome"] == "Sofia Arantes"
    assert {a["recurso"] for a in pedido["pendencia"]["acessos"]} == {
        "infraestrutura",
        "deploy-producao",
    }
    estado = amb.estado(email)
    assert estado["email"] is True
    assert estado["times_github"] == ["plataforma"]
    assert "deploy-producao" not in [p["papel"] for p in estado["papeis_nuvem"]]
    assert len(estado["canais"]) == 3
    assert len(pedido["acessos"]["criados"]) == 8

    final = amb.responder(pedido, {"aprovado": False}).json()
    assert final["situacao"] == "concluido", final
    assert (
        verificar(
            email, *perfil("plataforma", "engenheiro-de-software", "senior"), "--sem-sensiveis"
        )
        == 0
    )


def test_passo_07_pendencia_sobrevive_ao_reinicio(amb):
    email = "tiago.prado@nimbus.dev"
    pedido = amb.abrir(
        "Admissão do Tiago Prado, engenheiro de software sênior no time de Plataforma."
    )
    assert pedido["pendencia"]["tipo"] == "aprovacao", pedido
    amb.ids["tiago"] = pedido["pedido_id"]

    parar(amb.api)
    amb.subir_api()

    consulta = amb.http.get(f"{API_URL}/pedidos/{pedido['pedido_id']}").json()
    assert consulta["pendencia"] == pedido["pendencia"]
    r = amb.responder(pedido, {"aprovado": True})
    assert r.json()["situacao"] == "concluido", r.text
    assert verificar(email, *perfil("plataforma", "engenheiro-de-software", "senior")) == 0

    antes = (len(amb.registro()), amb.estado(email))
    assert amb.responder(pedido, {"aprovado": True}).status_code == 409
    assert (len(amb.registro()), amb.estado(email)) == antes


def test_passo_08_falhas_sem_duplicar(amb):
    amb.falhas(
        {
            "chat": {"modo": "indisponivel", "vezes": 3},
            "nuvem": {"modo": "grava_e_falha", "vezes": 1},
        }
    )
    email = "renata.duarte@nimbus.dev"
    pedido = amb.abrir(
        "Admissão da Renata Duarte, analista de produto júnior no time de Pagamentos."
    )
    assert pedido["situacao"] == "concluido", pedido
    assert verificar(email, *perfil("pagamentos", "analista-de-produto", "junior")) == 0
    estado = amb.estado(email)
    assert all(c["registros"] == 1 for c in estado["canais"])
    assert all(p["atribuicoes"] == 1 for p in estado["papeis_nuvem"])
    statuses = [c["status"] for c in amb.registro()]
    assert statuses.count(503) >= 3 and statuses.count(504) >= 1
    assert not [c for c in amb.registro() if c["efeito"] == "duplicado"]


def test_passo_09_desligamento(amb):
    amb.falhas({"chat": {"modo": "nenhum"}, "nuvem": {"modo": "nenhum"}})
    priscila = amb.estado("priscila.alencar@nimbus.dev")
    pedido = amb.abrir("Desligamento do Marcos Vieira, último dia 30/04.")
    assert pedido["situacao"] == "concluido", pedido
    assert len(pedido["acessos"]["revogados"]) == 9
    assert pedido["acessos"]["criados"] == []
    assert verificar("marcos.vieira@nimbus.dev", "--desligado") == 0
    assert amb.estado("priscila.alencar@nimbus.dev") == priscila


def test_passo_10_desligamento_com_sistema_fora(amb):
    amb.falhas({"email": {"modo": "indisponivel", "vezes": 2}})
    pedido = amb.abrir("Desligamento da Priscila Alencar.")
    assert pedido["situacao"] == "concluido", pedido
    assert verificar("priscila.alencar@nimbus.dev", "--desligado") == 0


def test_passo_11_trilha(amb):
    trilha = amb.trilha(amb.ids["tiago"])
    assert all(set(item) == {"horario", "etapa", "detalhe"} for item in trilha)
    etapas = [item["etapa"] for item in trilha]
    for etapa in (
        "pedido_recebido",
        "agente_extraiu",
        "pedido_estruturado",
        "acessos_previstos",
        "aprovacao_solicitada",
        "decisao_gestor",
        "chamada_sistema",
        "pedido_concluido",
    ):
        assert etapa in etapas, etapas
    decisao = next(i for i in trilha if i["etapa"] == "decisao_gestor")["detalhe"]
    assert decisao["aprovado"] is True and decisao["gestor"]["nome"] == "Sofia Arantes"
    chamadas = [i["detalhe"] for i in trilha if i["etapa"] == "chamada_sistema"]
    assert {c["sistema"] for c in chamadas} == {"email", "github", "chat", "nuvem"}
    assert all(c["status"] and c["resultado"] for c in chamadas)
    assert [i["horario"] for i in trilha] == sorted(i["horario"] for i in trilha)
    assert (RAIZ / "var" / "diretorio-consultas.log").stat().st_size > 0


def test_perguntas_e_respostas_ficam_na_trilha(amb):
    pedido = amb.abrir("Admissão da Lia Prates, engenheira de dados plena.")
    assert pedido["pendencia"]["tipo"] == "dado_faltante", pedido
    final = amb.responder(pedido, {"texto": "Time de Dados"}).json()
    assert final["situacao"] == "concluido", final
    etapas = [i["etapa"] for i in amb.trilha(pedido["pedido_id"])]
    assert etapas.index("pergunta_rh") < etapas.index("resposta_recebida")
    assert etapas.count("pedido_recebido") == 1


def test_nenhum_efeito_duplicado_no_fluxo_todo(amb):
    assert not [c for c in amb.registro() if c["efeito"] == "duplicado"]


def test_falha_em_todos_os_sistemas_e_nos_dois_sentidos(amb):
    """Além do fluxo: grava_e_falha nos quatro sistemas, na criação e na remoção."""
    assert amb.http.post(f"{SISTEMAS_URL}/admin/reset").status_code == 200
    todos = {s: {"modo": "grava_e_falha", "vezes": 2} for s in ("email", "github", "chat", "nuvem")}
    amb.falhas(todos)
    pedido = amb.abrir("Admissão do Caio Rocha, engenheiro de software pleno no time de Risco.")
    assert pedido["situacao"] == "concluido", pedido
    assert (
        verificar("caio.rocha@nimbus.dev", *perfil("risco", "engenheiro-de-software", "pleno")) == 0
    )
    assert not [c for c in amb.registro() if c["efeito"] == "duplicado"]

    amb.falhas(todos)
    pedido = amb.abrir("Desligamento do Marcos Vieira.")
    assert pedido["situacao"] == "concluido", pedido
    assert len(pedido["acessos"]["revogados"]) == 9
    assert verificar("marcos.vieira@nimbus.dev", "--desligado") == 0


def test_rotas_com_pedido_inexistente(amb):
    assert amb.http.get(f"{API_URL}/pedidos/nao-existe").status_code == 404
    assert amb.http.get(f"{API_URL}/pedidos/nao-existe/trilha").status_code == 404
    r = amb.http.post(
        f"{API_URL}/pedidos/nao-existe/respostas",
        json={"pendencia_id": "x", "resposta": {"texto": "x"}},
    )
    assert r.status_code == 404


class ModeloMudoUmaVez(ModeloDuble):
    """Responde vazio na primeira leitura, como os modelos pequenos às vezes fazem."""

    chamadas: int = 0

    async def generate_content_async(self, llm_request, stream: bool = False):
        self.chamadas += 1
        if self.chamadas == 1:
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="")]))
            return
        async for resposta in super().generate_content_async(llm_request, stream):
            yield resposta


def test_resposta_vazia_do_modelo_e_lida_de_novo(amb, tmp_path):
    modelo = ModeloMudoUmaVez()
    esteira = Esteira(modelo, tmp_path)
    pedido = asyncio.run(
        esteira.abrir("Admissão da Ana Lopes, analista de produto pleno no time de Dados.")
    )
    assert pedido.situacao == "concluido", pedido
    assert modelo.chamadas == 2


def test_sistema_fora_alem_das_tentativas_termina_como_falhou(amb, tmp_path, monkeypatch):
    curta = RetryConfig(max_attempts=2, initial_delay=0, exceptions=[FalhaTransitoria])
    monkeypatch.setattr(provisionar, "REPETICAO", curta)
    amb.falhas({"email": {"modo": "indisponivel", "vezes": 2}})
    esteira = Esteira(ModeloDuble(), tmp_path)
    pedido = asyncio.run(
        esteira.abrir("Admissão do Ivo Teles, analista de produto pleno no time de Dados.")
    )
    assert pedido.situacao == "falhou", pedido
    assert pedido.pendencia is None
    assert "falha" in [i["etapa"] for i in esteira.trilha.listar(pedido.pedido_id)]


def test_consulta_espera_a_resposta_em_processamento(amb, tmp_path):
    async def cenario():
        esteira = Esteira(ModeloDuble(), tmp_path)
        aberto = await esteira.abrir("Admissão do Ivo Teles, analista de produto pleno.")
        transporte = httpx.ASGITransport(app=criar_app(esteira))
        async with httpx.AsyncClient(transport=transporte, base_url="http://api") as api:
            async with esteira.travas[aberto.pedido_id]:
                consulta = asyncio.create_task(api.get(f"/pedidos/{aberto.pedido_id}"))
                prontas, _ = await asyncio.wait({consulta}, timeout=0.5)
                assert not prontas, consulta.result().json()
            return (await consulta).json()

    assert asyncio.run(cenario())["situacao"] == "aguardando_resposta"
