# Exclusão mútua com Apache ZooKeeper

Trabalho final de Sistemas Distribuídos I: um lock distribuído implementado com **znodes efêmeros e sequenciais** do ZooKeeper, disputado por três processos clientes independentes que acessam um mesmo recurso compartilhado.

- **ZooKeeper:** 3.9.7 (versão estável), em modo standalone
- **Clientes:** Python 3 com [kazoo](https://kazoo.readthedocs.io/). Usa só a API básica (`create`, `get_children`, `exists` com watch e `delete`). A receita de lock pronta do kazoo **não** é usada: o algoritmo está implementado em [`cliente/lock_distribuido.py`](cliente/lock_distribuido.py).
- **Ambiente testado:** Ubuntu 26.04 e OpenJDK 25

## Estrutura

```
conf/zoo.cfg                  configuração do servidor (standalone, porta 2181)
scripts/instalar_zookeeper.sh baixa o ZooKeeper, confere o SHA-512 e instala em ./zookeeper
scripts/etapa1_zkcli.sh       Etapa 1: versão, status, create/ls/get/delete via zkCli.sh
cliente/lock_distribuido.py   o lock distribuído (receita "Locks" do ZooKeeper)
cliente/cliente.py            processo cliente: conecta, pede o lock, executa a seção crítica, libera
cliente/monitor.py            mostra em tempo real a fila do lock (dono e quem aguarda)
testes/teste1_individual.sh   Teste 1: um único processo
testes/teste2_concorrente.sh  Teste 2: três processos concorrentes
testes/verificar.py           confere no registro do recurso que a exclusão mútua foi respeitada
```

## 1. Instalação e configuração (Etapa 1)

Pré-requisitos: Linux, Java 11 ou superior, Python 3.10 ou superior e `curl`.

```bash
# Java, se ainda não tiver
sudo apt install openjdk-21-jre-headless

# ZooKeeper em ./zookeeper (baixa, confere o hash e aplica conf/zoo.cfg)
./scripts/instalar_zookeeper.sh

# Dependência dos clientes
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Para iniciar e consultar o servidor:

```bash
zookeeper/bin/zkServer.sh start
zookeeper/bin/zkServer.sh status      # Mode: standalone
zookeeper/bin/zkServer.sh version     # Apache ZooKeeper, version 3.9.7
```

Para usar o cliente de linha de comando:

```bash
zookeeper/bin/zkCli.sh -server 127.0.0.1:2181
[zk: 127.0.0.1:2181(CONNECTED) 0] create /demo "ola zookeeper"
[zk: 127.0.0.1:2181(CONNECTED) 1] ls /
[zk: 127.0.0.1:2181(CONNECTED) 2] get -s /demo
[zk: 127.0.0.1:2181(CONNECTED) 3] delete /demo
[zk: 127.0.0.1:2181(CONNECTED) 4] quit
```

O script `./scripts/etapa1_zkcli.sh` executa a mesma sequência sem interação.

### Configuração (`conf/zoo.cfg`)

| Parâmetro | Valor | Função |
|---|---|---|
| `tickTime` | 2000 | unidade de tempo (ms) dos heartbeats e timeouts |
| `dataDir` | `./dados/zookeeper` | snapshots e log de transações; o instalador grava o caminho absoluto |
| `clientPort` | 2181 | porta dos clientes |
| `4lw.commands.whitelist` | `srvr,stat,ruok` | libera comandos de diagnóstico (`echo srvr \| nc localhost 2181`) |
| `admin.enableServer` | false | desliga o AdminServer HTTP na porta 8080 |

## 2. O mecanismo de exclusão mútua (Etapa 2)

O recurso compartilhado é um contador no arquivo `recurso/contador.txt`. Na seção crítica, o processo **lê** o valor, espera alguns segundos (simulando trabalho) e **grava** o valor + 1. Sem exclusão mútua, dois processos leriam o mesmo valor e um incremento se perderia. Por isso o contador final denuncia qualquer violação.

O lock segue a [receita oficial do ZooKeeper](https://zookeeper.apache.org/doc/current/recipes.html#sc_recipes_Locks):

```
          /exclusao-mutua/recurso
           ├── lock-0000000001   (efêmero, sessão de P1)  ← menor número: detém o lock
           ├── lock-0000000002   (efêmero, sessão de P2)  → observa lock-...01
           └── lock-0000000003   (efêmero, sessão de P3)  → observa lock-...02
```

1. **Solicitar:** cada processo cria `/exclusao-mutua/recurso/lock-` com as flags `EPHEMERAL` e `SEQUENTIAL`. O servidor acrescenta um número de 10 dígitos que cresce monotonicamente. Esse número é a **ordem global dos pedidos**, decidida pelo ZooKeeper e não pelos relógios dos clientes.
2. **Verificar a vez:** o processo lista os filhos de `/exclusao-mutua/recurso` e os ordena pelo número.
3. **Entrar:** se o seu znode for o de menor número, o processo detém o lock e executa a seção crítica.
4. **Aguardar:** senão, chama `exists()` **com watch** apenas no znode imediatamente anterior ao seu e dorme. Quando esse znode é removido, o ZooKeeper envia uma notificação e o processo volta ao passo 2.
5. **Liberar:** ao terminar, o processo remove o próprio znode, o que acorda o sucessor.

Por que assim:

- **Sequencial:** dá uma fila FIFO justa, e todos os processos concordam sobre quem é o primeiro.
- **Efêmero:** se o processo que detém o lock morre, sua sessão expira e o ZooKeeper apaga o znode sozinho. O lock não fica preso para sempre.
- **Observar só o antecessor:** cada liberação acorda exatamente um processo, sem efeito manada (*herd effect*).
- **Voltar ao passo 2 após a notificação**, em vez de assumir o lock direto: se o antecessor sumiu porque desistiu ou morreu, ainda pode existir um znode anterior a ele.

O `threading.Event` do código só faz a thread principal dormir até o callback do watch chegar. Ele não sincroniza processos: os três clientes são processos do sistema operacional separados, sem memória compartilhada, e quem decide a vez é exclusivamente o ZooKeeper.

## 3. Testes (Etapa 3)

Antes, o servidor precisa estar rodando (`zookeeper/bin/zkServer.sh start`).

### Teste 1: acesso individual

```bash
./testes/teste1_individual.sh
```

Saída real (com `DURACAO=1`):

```
[07:58:01.821] [P1 pid=3275818] conectado ao ZooKeeper em 127.0.0.1:2181 (sessão 0x100042175940001)
[07:58:01.837] [P1 pid=3275818] pedido registrado: criou o znode efêmero e sequencial /exclusao-mutua/recurso/lock-0000000000
[07:58:01.838] [P1 pid=3275818] fila atual: ['lock-0000000000']
[07:58:01.838] [P1 pid=3275818] lock-0000000000 é o menor da fila: LOCK ADQUIRIDO
[07:58:01.839] [P1 pid=3275818] >>> SEÇÃO CRÍTICA: leu contador = 0; trabalhando por 1s
[07:58:02.839] [P1 pid=3275818] <<< SEÇÃO CRÍTICA: gravou contador = 1
...
OK: nunca houve dois processos na seção crítica ao mesmo tempo e nenhum incremento se perdeu.
```

### Teste 2: acesso concorrente

```bash
./testes/teste2_concorrente.sh                        # 3 processos, 2 operações cada, 3 s na seção crítica
OPERACOES=1 DURACAO=5 ./testes/teste2_concorrente.sh  # parâmetros ajustáveis
```

Os três processos partem com 0,2 s de diferença, então disputam o recurso de fato. Trecho da saída real:

```
[P1] lock-0000000001 é o menor da fila: LOCK ADQUIRIDO
[P2] fila atual: ['lock-0000000001', 'lock-0000000002']
[P2] recurso ocupado: aguardando lock-0000000001 ser removido (posição 1 na fila)
[P3] fila atual: ['lock-0000000001', 'lock-0000000002', 'lock-0000000003']
[P3] recurso ocupado: aguardando lock-0000000002 ser removido (posição 2 na fila)
[P1] <<< SEÇÃO CRÍTICA: gravou contador = 1
[P2] lock-0000000001 foi removido; conferindo a fila de novo
[P2] lock-0000000002 é o menor da fila: LOCK ADQUIRIDO
...
Linha do tempo da seção crítica:
  07:58:09.665 -> 07:58:10.666  P1
  07:58:10.670 -> 07:58:11.670  P2
  07:58:11.673 -> 07:58:12.674  P3
  07:58:12.676 -> 07:58:13.677  P1
  07:58:13.683 -> 07:58:14.683  P2
  07:58:14.687 -> 07:58:15.688  P3

Contador final: 6 | operações registradas: 6
Operações por processo: {'P1': 2, 'P2': 2, 'P3': 2}

OK: nunca houve dois processos na seção crítica ao mesmo tempo e nenhum incremento se perdeu.
```

O resultado mostra os quatro pontos pedidos:

| Exigência | Evidência |
|---|---|
| Apenas um processo na seção crítica por vez | nenhum intervalo da linha do tempo se sobrepõe; o verificador falha se houver sobreposição |
| Os demais aguardam | mensagens `recurso ocupado: aguardando lock-…` e a coluna `AGUARDANDO` do monitor |
| Após a liberação, outro obtém o lock | `lock-…01 foi removido` seguido de `LOCK ADQUIRIDO` por P2 poucos milissegundos depois |
| Todos executam suas operações | contador final = 6 = 3 processos × 2 operações |

### Em três terminais, para visualizar melhor

```bash
# terminal 0: fila do lock em tempo real
.venv/bin/python cliente/monitor.py

# terminais 1, 2 e 3, iniciados em sequência rápida
.venv/bin/python cliente/cliente.py --nome P1 --operacoes 2 --duracao 5
.venv/bin/python cliente/cliente.py --nome P2 --operacoes 2 --duracao 5
.venv/bin/python cliente/cliente.py --nome P3 --operacoes 2 --duracao 5

# ao final
.venv/bin/python testes/verificar.py --processos P1 P2 P3 --operacoes 2
```

Para zerar o recurso antes de uma rodada manual: `rm -rf recurso`.

Durante a disputa, também dá para ver os znodes no `zkCli.sh`:

```
ls /exclusao-mutua/recurso
stat /exclusao-mutua/recurso/lock-0000000002     # ephemeralOwner = id da sessão do processo
```

### Falha do dono do lock (complementar)

O enunciado pede que todos concluam "desde que não ocorram falhas". O znode efêmero também cobre o caso contrário: se o processo que detém o lock for morto com `kill -9`, ele não chega a apagar o znode. Mesmo assim, quando a sessão expira (cerca de 10 s, o timeout padrão do kazoo), o ZooKeeper remove o znode e o próximo da fila recebe o lock. Em teste: P1 foi morto às 07:59:18.1, e às 07:59:25.9 P2 registrou `lock-0000000012 foi removido` e adquiriu o lock.

Limitação: se o processo travar, em vez de morrer, mantendo a sessão viva, o lock continua com ele. O ZooKeeper detecta queda de sessão, não lentidão.

## Encerrar

```bash
zookeeper/bin/zkServer.sh stop
```
