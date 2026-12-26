"""Sobe a API real com o dublê no lugar do modelo. Só para os testes, sem chave."""

from esteira.api.app import servir
from testes_esteira.duble import ModeloDuble

if __name__ == "__main__":
    servir(ModeloDuble())
