#!/usr/bin/env bash
# Teste 1: um único processo adquire o lock, executa a seção crítica e libera o recurso.
set -euo pipefail
source "$(dirname "$0")/comum.sh"

zerar_recurso
echo ">> fila do lock antes: $(fila_do_lock)"
echo

"$PY" "$RAIZ/cliente/cliente.py" --nome P1 --duracao "${DURACAO:-3}"

echo
echo ">> fila do lock depois: $(fila_do_lock)"
echo
"$PY" "$RAIZ/testes/verificar.py" --processos P1
