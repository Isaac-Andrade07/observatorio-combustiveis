"""Gera um CSV de demonstração no mesmo formato publicado pela ANP.

Serve para testar o pipeline e visualizar o painel sem acesso à internet.
Os valores são sintéticos: não use este arquivo como informação real de preços.

    python scripts/gerar_amostra.py data/amostra.csv --semanas 12
"""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

CABECALHO = ("Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;"
             "Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;"
             "Unidade de Medida;Bandeira")

# (região, UF, municípios, fator de preço regional)
ESTADOS = [
    ("S", "PR", ["CURITIBA", "LONDRINA", "MARINGA", "PONTA GROSSA", "CASCAVEL", "SAO JOSE DOS PINHAIS"], 1.00),
    ("S", "SC", ["FLORIANOPOLIS", "JOINVILLE", "BLUMENAU"], 1.02),
    ("S", "RS", ["PORTO ALEGRE", "CAXIAS DO SUL", "PELOTAS"], 1.03),
    ("SE", "SP", ["SAO PAULO", "CAMPINAS", "SANTOS", "RIBEIRAO PRETO"], 0.97),
    ("SE", "RJ", ["RIO DE JANEIRO", "NITEROI", "PETROPOLIS"], 1.04),
    ("SE", "MG", ["BELO HORIZONTE", "UBERLANDIA", "JUIZ DE FORA"], 1.01),
    ("CO", "GO", ["GOIANIA", "ANAPOLIS"], 0.99),
    ("CO", "DF", ["BRASILIA"], 1.02),
    ("NE", "BA", ["SALVADOR", "FEIRA DE SANTANA"], 1.03),
    ("NE", "PE", ["RECIFE", "OLINDA"], 1.02),
    ("N", "AM", ["MANAUS"], 1.08),
    ("N", "PA", ["BELEM"], 1.05),
]
# Estados produtores de etanol tendem a ter o produto relativamente mais barato.
ETANOL_UF = {"SP": 0.90, "GO": 0.91, "MG": 0.95, "PR": 0.98, "DF": 1.0}
BANDEIRAS = ["IPIRANGA", "VIBRA ENERGIA", "RAIZEN", "BRANCA", "BRANCA", "ALESAT"]
BAIRROS = ["CENTRO", "BATEL", "AGUA VERDE", "PORTAO", "CAJURU", "BOQUEIRAO", "SITIO CERCADO", "JARDIM BOTANICO"]
NOMES = ["AUTO POSTO", "POSTO", "COMERCIAL DE COMBUSTIVEIS", "POSTO DE SERVICOS"]
SUFIXOS = ["AVENIDA", "CENTRAL", "DO TREVO", "NOVA ERA", "BOA VISTA", "PARANA", "SAO JORGE", "ESTRELA",
           "JARDIM", "RODOVIA", "PRIMAVERA", "AMERICA"]
# (produto, preço base, unidade, tendência semanal)
PRODUTOS = [
    ("GASOLINA", 6.25, "R$ / litro", 0.004),
    ("ETANOL", 4.55, "R$ / litro", -0.003),
    ("DIESEL S10", 6.05, "R$ / litro", 0.002),
    ("GNV", 4.90, "R$ / m³", 0.0),
]


def cnpj(gerador: random.Random) -> str:
    n = f"{gerador.randrange(10**13, 10**14):014d}"
    return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}"


def preco(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def gerar(destino: Path, semanas: int, semente: int, fim: date) -> int:
    gerador = random.Random(semente)
    postos = []
    for regiao, uf, municipios, fator in ESTADOS:
        for municipio in municipios:
            quantidade = 14 if municipio == "CURITIBA" else gerador.randint(4, 8)
            for _ in range(quantidade):
                nome = f"{gerador.choice(NOMES)} {gerador.choice(SUFIXOS)} LTDA"
                desvio = gerador.gauss(0, 0.035)
                postos.append((regiao, uf, municipio, nome, cnpj(gerador), gerador.choice(BAIRROS),
                               gerador.choice(BANDEIRAS), fator * (1 + desvio)))

    linhas = [CABECALHO]
    ultimo_sabado = fim - timedelta(days=(fim.weekday() - 5) % 7)
    for semana in range(semanas):
        sabado = ultimo_sabado - timedelta(weeks=semanas - 1 - semana)
        for regiao, uf, municipio, nome, numero, bairro, bandeira, fator in postos:
            if gerador.random() < 0.25:  # a pesquisa não passa em todos os postos toda semana
                continue
            dia = sabado - timedelta(days=gerador.randint(1, 5))
            for produto, base, unidade, tendencia in PRODUTOS:
                if produto == "GNV" and gerador.random() < 0.8:
                    continue
                ajuste_etanol = ETANOL_UF.get(uf, 1.08) if produto == "ETANOL" else 1.0
                ajuste_bandeira = 0.985 if bandeira == "BRANCA" else 1.0
                valor = (base * fator * ajuste_etanol * ajuste_bandeira * (1 + tendencia * semana)
                         + gerador.gauss(0, 0.05))
                linhas.append(";".join([
                    regiao, uf, municipio, nome, numero, "RUA EXEMPLO", str(gerador.randint(10, 3000)), "",
                    bairro, f"{gerador.randint(80000, 89999)}{gerador.randint(100, 999)}", produto,
                    dia.strftime("%d/%m/%Y"), preco(valor), "", unidade, bandeira,
                ]))
    # Algumas linhas com problemas reais de origem, para exercitar a validação.
    linhas.append(f"S;PR;CURITIBA;POSTO TESTE;{postos[0][4]};RUA;1;;CENTRO;80000000;GASOLINA;"
                  f"{ultimo_sabado.strftime('%d/%m/%Y')};62,90;;R$ / litro;BRANCA")
    linhas.append("S;PR;CURITIBA;POSTO SEM CNPJ;;RUA;1;;CENTRO;80000000;ETANOL;01/01/2026;4,10;;R$ / litro;BRANCA")
    linhas.append(f"S;PR;CURITIBA;POSTO DATA;{postos[1][4]};RUA;1;;CENTRO;80000000;ETANOL;31/02/2026;4,10;;"
                  "R$ / litro;BRANCA")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return len(linhas) - 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destino", type=Path)
    parser.add_argument("--semanas", type=int, default=12)
    parser.add_argument("--semente", type=int, default=42)
    args = parser.parse_args()
    total = gerar(args.destino, args.semanas, args.semente, date.today())
    print(f"{total} linhas geradas em {args.destino}")
