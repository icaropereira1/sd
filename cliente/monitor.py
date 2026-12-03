"""Mostra, em tempo real, a fila de znodes do lock: quem detém o recurso e quem aguarda."""

import argparse
import threading
from datetime import datetime

from kazoo.client import KazooClient

from lock_distribuido import PREFIXO, numero_de_sequencia


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--servidor", default="127.0.0.1:2181")
    parser.add_argument("--raiz", default="/exclusao-mutua/recurso")
    args = parser.parse_args()

    zk = KazooClient(hosts=args.servidor)
    zk.start(timeout=10)
    zk.ensure_path(args.raiz)
    print(f"observando {args.raiz} (Ctrl+C para sair)", flush=True)

    @zk.ChildrenWatch(args.raiz)
    def ao_mudar(filhos: list[str]) -> None:
        fila = sorted((f for f in filhos if f.startswith(PREFIXO)), key=numero_de_sequencia)
        hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        if not fila:
            print(f"[{hora}] recurso LIVRE, fila vazia", flush=True)
            return
        stat = zk.exists(f"{args.raiz}/{fila[0]}")
        sessao = f" (sessão 0x{stat.ephemeralOwner:x})" if stat else ""
        print(f"[{hora}] DONO: {fila[0]}{sessao} | AGUARDANDO: {fila[1:] or '-'}", flush=True)

    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        zk.stop()


if __name__ == "__main__":
    main()
