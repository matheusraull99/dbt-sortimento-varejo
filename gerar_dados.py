"""Gera lojas, produtos e um arquivo de vendas por dia de carga, com os defeitos que aparecem na vida real.

Tudo é fictício e sai igual para a mesma semente.
"""

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

INICIO = date(2026, 1, 1)
CAMPOS = ["venda_id", "dia_venda", "loja_id", "produto_id", "quantidade", "valor_unitario", "situacao"]
CATEGORIAS = ["Freios", "Filtros", "Óleo", "Baterias", "Iluminação"]


def lojas() -> list[dict]:
    return [{"loja_id": f"L{i:02d}", "porte": ["pequena", "media", "grande"][(i - 1) % 3]} for i in range(1, 13)]


def produtos() -> list[dict]:
    return [{"produto_id": f"P{i:03d}", "categoria": CATEGORIAS[i % len(CATEGORIAS)]} for i in range(1, 41)]


def fora_do_sortimento(loja: str, produto: str) -> bool:
    """Buracos plantados de propósito: a L04 nunca vende P001 a P005, que as outras lojas do porte vendem."""
    return loja == "L04" and produto <= "P005"


def gerar(dias: int, semente: int = 7, vendas_por_dia: int = 400) -> dict[date, list[dict]]:
    sorteio = random.Random(semente)
    cargas: dict[date, list[dict]] = {INICIO + timedelta(days=i): [] for i in range(dias)}
    numero = 0
    for dia in cargas:
        for _ in range(vendas_por_dia):
            loja, produto = sorteio.choice(lojas())["loja_id"], sorteio.choice(produtos())["produto_id"]
            if fora_do_sortimento(loja, produto):
                continue
            numero += 1
            venda = {
                "venda_id": f"V{numero:07d}",
                "dia_venda": dia.isoformat(),
                "loja_id": loja,
                "produto_id": produto,
                "quantidade": str(sorteio.randint(1, 4)),
                "valor_unitario": f"{sorteio.uniform(15, 400):.2f}",
                "situacao": "ok",
            }
            # 4% das vendas chegam de 1 a 5 dias atrasadas.
            chegada = dia + timedelta(days=sorteio.randint(1, 5)) if sorteio.random() < 0.04 else dia
            if chegada not in cargas:
                continue
            cargas[chegada].append(venda)

            depois = chegada + timedelta(days=sorteio.randint(1, 4))
            if depois in cargas:
                caso = sorteio.random()
                if caso < 0.02:  # reenvio idêntico
                    cargas[depois].append(dict(venda))
                elif caso < 0.04:  # quantidade corrigida
                    cargas[depois].append({**venda, "quantidade": str(int(venda["quantidade"]) + 1)})
                elif caso < 0.05:  # cancelamento
                    cargas[depois].append({**venda, "situacao": "cancelada"})
                elif caso < 0.06:  # dia da venda corrigido
                    anterior = (dia - timedelta(days=1)).isoformat()
                    cargas[depois].append({**venda, "dia_venda": anterior})
                elif caso < 0.07:  # correção estragada: não pode apagar a versão boa
                    cargas[depois].append({**venda, "quantidade": "-1"})
        cargas[dia].append({**venda, "venda_id": f"X{numero:07d}", "produto_id": "P999"})
        cargas[dia].append({**venda, "venda_id": f"Y{numero:07d}", "dia_venda": "31/02/2026"})
    return cargas


def gravar_csv(caminho: Path, linhas: list[dict], campos: list[str]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def gravar_carga(pasta: Path, carga: date, linhas: list[dict]) -> None:
    gravar_csv(pasta / "vendas" / f"{carga.isoformat()}.csv", linhas, CAMPOS)


def main() -> None:
    ler = argparse.ArgumentParser(description=__doc__)
    ler.add_argument("--dias", type=int, default=60)
    ler.add_argument("--pasta", type=Path, default=Path("dados"))
    opcoes = ler.parse_args()
    cargas = gerar(opcoes.dias)
    for carga, linhas in cargas.items():
        gravar_carga(opcoes.pasta, carga, linhas)
    print(f"{len(cargas)} cargas, {sum(map(len, cargas.values()))} linhas em {opcoes.pasta / 'vendas'}")


if __name__ == "__main__":
    main()
