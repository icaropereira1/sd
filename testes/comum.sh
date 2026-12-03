# Funções compartilhadas pelos scripts de teste.
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$RAIZ/.venv/bin/python"

zerar_recurso() {
  rm -rf "$RAIZ/recurso"
  mkdir -p "$RAIZ/recurso"
  echo 0 > "$RAIZ/recurso/contador.txt"
  : > "$RAIZ/recurso/registro.log"
  echo ">> recurso zerado: contador = 0, registro vazio"
}

fila_do_lock() {
  "$PY" - <<'PY'
from kazoo.client import KazooClient
zk = KazooClient(hosts="127.0.0.1:2181")
zk.start(timeout=10)
print(zk.get_children("/exclusao-mutua/recurso") if zk.exists("/exclusao-mutua/recurso") else "(znode pai ainda não existe)")
zk.stop()
PY
}
