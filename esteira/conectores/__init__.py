"""Um conector por sistema, todos com `listar`, `criar` e `remover` idempotentes."""

from esteira.conectores import chat, correio, github, nuvem

CONECTORES = {"email": correio, "github": github, "chat": chat, "nuvem": nuvem}
