"""Processo cliente que disputa um recurso compartilhado protegido pelo lock do ZooKeeper.

O recurso é um contador num arquivo. A seção crítica lê o valor, espera um tempo
(simulando trabalho) e grava o valor + 1. Sem exclusão mútua, dois processos
leriam o mesmo valor e um incremento se perderia. Cada entrada e saída da seção
crítica vai para um registro, usado por testes/verificar.py.
"""

import argparse
import os
import time
from datetime import datetime
from pathlib import Path

from kazoo.client import KazooClient

from lock_distribuido import LockDistribuido

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent


def agora() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nome", required=True, help="identificação do processo nos logs")
    parser.add_argument("--servidor", default="127.0.0.1:2181")
    parser.add_argument("--raiz", default="/exclusao-mutua/recurso", help="znode pai da fila do lock")
    parser.add_argument("--operacoes", type=int, default=1, help="quantas vezes entrar na seção crítica")
    parser.add_argument("--duracao", type=float, default=3.0, help="segundos dentro da seção crítica")
    parser.add_argument("--recurso", type=Path, default=RAIZ_DO_PROJETO / "recurso")
    args = parser.parse_args()

    def log(mensagem: str) -> None:
        print(f"[{agora()}] [{args.nome} pid={os.getpid()}] {mensagem}", flush=True)

    contador = args.recurso / "contador.txt"
    registro = args.recurso / "registro.log"
    args.recurso.mkdir(parents=True, exist_ok=True)

    zk = KazooClient(hosts=args.servidor)
    zk.start(timeout=10)
    log(f"conectado ao ZooKeeper em {args.servidor} (sessão 0x{zk.client_id[0]:x})")

    lock = LockDistribuido(zk, args.raiz, ao_evento=log)
    for operacao in range(1, args.operacoes + 1):
        log(f"operação {operacao}/{args.operacoes}: solicitando acesso ao recurso")
        with lock:
            with registro.open("a") as r:
                r.write(f"ENTROU {args.nome} {time.time():.6f}\n")
            valor = int(contador.read_text()) if contador.exists() else 0
            log(f">>> SEÇÃO CRÍTICA: leu contador = {valor}; trabalhando por {args.duracao:g}s")
            time.sleep(args.duracao)
            contador.write_text(f"{valor + 1}\n")
            log(f"<<< SEÇÃO CRÍTICA: gravou contador = {valor + 1}")
            with registro.open("a") as r:
                r.write(f"SAIU {args.nome} {time.time():.6f}\n")

    zk.stop()
    zk.close()
    log("desconectado; todas as operações concluídas")


if __name__ == "__main__":
    main()
