#!/usr/bin/env bash
# Teste 2: três processos independentes pedem o mesmo recurso em intervalos próximos.
set -euo pipefail
source "$(dirname "$0")/comum.sh"

OPERACOES="${OPERACOES:-2}"
DURACAO="${DURACAO:-3}"
INTERVALO="${INTERVALO:-0.2}"
CORES=([1]=$'\e[31m' [2]=$'\e[32m' [3]=$'\e[34m')

zerar_recurso
echo ">> 3 processos, $OPERACOES operação(ões) cada, ${DURACAO}s na seção crítica, ${INTERVALO}s entre um início e outro"
echo

pids=()
for i in 1 2 3; do
  "$PY" "$RAIZ/cliente/cliente.py" --nome "P$i" --operacoes "$OPERACOES" --duracao "$DURACAO" \
    | sed -u "s/^/${CORES[$i]}/; s/\$/"$'\e[0m'"/" &
  pids+=($!)
  sleep "$INTERVALO"
done
wait "${pids[@]}"

echo
echo ">> fila do lock depois: $(fila_do_lock)"
echo
"$PY" "$RAIZ/testes/verificar.py" --processos P1 P2 P3 --operacoes "$OPERACOES"
