# Como verificar uma mudança

- Comando único: `./checar.sh`, com as portas 8000, 8100 e 8765 livres. Se alguma estiver
  ocupada, mude com `ESTEIRA_PORTA`, `NIMBUS_SISTEMAS_URL` e `NIMBUS_DIRETORIO_URL`.
- Só o fluxo do avaliador, sem chave: `uv run pytest testes_esteira`.
- Extração com o modelo real (precisa de chave):
  `uv run --env-file .env python -m testes_esteira.eval_extracao`.
- Não altere `dados/`, `nimbus/` nem `testes/`: são o mundo externo.
- O código de `esteira/` não importa `nimbus`; o dublê do modelo só existe em `testes_esteira/`.
- Ao mudar um trecho citado no README, atualize o README (a checagem compara os dois).
