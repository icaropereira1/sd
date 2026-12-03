"""Lock distribuído de exclusão mútua sobre znodes efêmeros e sequenciais do ZooKeeper.

Implementa a receita "Locks" da documentação do ZooKeeper
(https://zookeeper.apache.org/doc/current/recipes.html#sc_recipes_Locks):

1. Cria um znode EPHEMERAL_SEQUENTIAL em <raiz>/lock-. O servidor acrescenta um
   número sequencial monotônico, que fixa a ordem global dos pedidos.
2. Lista os filhos de <raiz> e ordena pelo número de sequência.
3. Se o próprio znode tem o menor número, o processo detém o lock.
4. Senão, observa (exists + watch) apenas o znode imediatamente anterior ao seu
   e espera. Quando ele some, volta ao passo 2.

Observar só o antecessor evita o "efeito manada": cada liberação acorda um único
processo, não todos. Por ser efêmero, o znode some sozinho se a sessão do dono
cair, então um processo que morre segurando o lock não trava os demais.

Só o ZooKeeper decide quem entra. O threading.Event abaixo apenas faz a thread
principal dormir até o watch avisar que o antecessor sumiu; não coordena
processos entre si.
"""

import threading
from typing import Callable

from kazoo.client import KazooClient

PREFIXO = "lock-"


def numero_de_sequencia(nome: str) -> int:
    return int(nome[len(PREFIXO):])


class LockDistribuido:
    def __init__(self, zk: KazooClient, raiz: str, ao_evento: Callable[[str], None] = print):
        self.zk = zk
        self.raiz = raiz.rstrip("/")
        self.ao_evento = ao_evento
        self.meu_znode: str | None = None

    def adquirir(self) -> None:
        self.zk.ensure_path(self.raiz)
        caminho = self.zk.create(f"{self.raiz}/{PREFIXO}", ephemeral=True, sequence=True)
        self.meu_znode = caminho.rsplit("/", 1)[1]
        self.ao_evento(f"pedido registrado: criou o znode efêmero e sequencial {caminho}")

        while True:
            filhos = sorted(
                (f for f in self.zk.get_children(self.raiz) if f.startswith(PREFIXO)),
                key=numero_de_sequencia,
            )
            self.ao_evento(f"fila atual: {filhos}")

            posicao = filhos.index(self.meu_znode)
            if posicao == 0:
                self.ao_evento(f"{self.meu_znode} é o menor da fila: LOCK ADQUIRIDO")
                return

            antecessor = filhos[posicao - 1]
            antecessor_sumiu = threading.Event()
            existe = self.zk.exists(
                f"{self.raiz}/{antecessor}",
                watch=lambda _evento: antecessor_sumiu.set(),
            )
            if existe is None:
                continue

            self.ao_evento(f"recurso ocupado: aguardando {antecessor} ser removido (posição {posicao} na fila)")
            antecessor_sumiu.wait()
            self.ao_evento(f"{antecessor} foi removido; conferindo a fila de novo")

    def liberar(self) -> None:
        self.ao_evento(f"LIBERANDO O LOCK: removendo {self.raiz}/{self.meu_znode}")
        self.zk.delete(f"{self.raiz}/{self.meu_znode}")
        self.meu_znode = None

    def __enter__(self) -> "LockDistribuido":
        self.adquirir()
        return self

    def __exit__(self, *_exc) -> None:
        self.liberar()
