"""Confere, a partir do registro do recurso, se a exclusão mútua foi respeitada.

Critérios:
- nenhum par de intervalos [ENTROU, SAIU] se sobrepõe (um processo por vez na seção crítica);
- o contador final é igual ao número de operações concluídas (nenhum incremento perdido);
- cada processo esperado concluiu o número de operações esperado.

Sai com código 0 se tudo confere e 1 caso contrário.
"""

import argparse
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent


def hora(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S.%f")[:-3]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recurso", type=Path, default=RAIZ_DO_PROJETO / "recurso")
    parser.add_argument("--processos", nargs="+", required=True, help="nomes dos processos esperados")
    parser.add_argument("--operacoes", type=int, default=1, help="operações esperadas por processo")
    args = parser.parse_args()

    intervalos: list[tuple[float, float, str]] = []
    abertos: dict[str, float] = {}
    for linha in (args.recurso / "registro.log").read_text().splitlines():
        evento, nome, ts = linha.split()
        if evento == "ENTROU":
            abertos[nome] = float(ts)
        else:
            intervalos.append((abertos.pop(nome), float(ts), nome))
    intervalos.sort()

    print("Linha do tempo da seção crítica:")
    for inicio, fim, nome in intervalos:
        print(f"  {hora(inicio)} -> {hora(fim)}  {nome}")

    falhas = []
    if abertos:
        falhas.append(f"entraram e não saíram: {sorted(abertos)}")
    for (_, fim_anterior, anterior), (inicio, _, atual) in zip(intervalos, intervalos[1:]):
        if inicio < fim_anterior:
            falhas.append(f"sobreposição: {atual} entrou às {hora(inicio)} antes de {anterior} sair às {hora(fim_anterior)}")

    contador = int((args.recurso / "contador.txt").read_text())
    if contador != len(intervalos):
        falhas.append(f"contador = {contador}, mas houve {len(intervalos)} operações (incremento perdido)")

    por_processo = Counter(nome for _, _, nome in intervalos)
    for nome in args.processos:
        if por_processo[nome] != args.operacoes:
            falhas.append(f"{nome} concluiu {por_processo[nome]} de {args.operacoes} operações")

    print(f"\nContador final: {contador} | operações registradas: {len(intervalos)}")
    print(f"Operações por processo: {dict(por_processo)}")
    if falhas:
        print("\nFALHOU:")
        for falha in falhas:
            print(f"  - {falha}")
        return 1
    print("\nOK: nunca houve dois processos na seção crítica ao mesmo tempo e nenhum incremento se perdeu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
