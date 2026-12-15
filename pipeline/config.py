"""Configurações centrais do pipeline."""

from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_SQL = RAIZ / "sql"
# O banco SQLite é a área de trabalho de cada execução e não vai para o Git.
# O que persiste entre execuções fica em arquivos de texto versionados:
#   data/historico_semanal.csv  -> agregado semanal por município (cresce a cada semana)
#   data/execucoes.json         -> registro de todas as execuções e da qualidade dos dados
BANCO_PADRAO = RAIZ / "data" / "trabalho.db"
HISTORICO_PADRAO = RAIZ / "data" / "historico_semanal.csv"
EXECUCOES_PADRAO = RAIZ / "data" / "execucoes.json"
SAIDA_PADRAO = RAIZ / "docs" / "data" / "painel.json"

# Arquivos publicados pela ANP na página "Série Histórica de Preços de Combustíveis".
# Cada grupo lista endereços alternativos, do preferido ao reserva: a ANP já mudou nomes e pastas
# desses arquivos, então o pipeline usa o primeiro que responder em vez de depender de um só.
BASE_ANP = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc"


def fontes_padrao(hoje: date | None = None) -> list[list[str]]:
    hoje = hoje or date.today()
    mes_anterior = (hoje.replace(day=1) - timedelta(days=1))
    grupos = []
    for arquivo in ("gasolina-etanol", "diesel-gnv"):
        grupos.append([
            f"{BASE_ANP}/qus/ultimas-4-semanas-{arquivo}.csv",
            f"{BASE_ANP}/dsan/{hoje.year}/{hoje.month:02d}-dados-abertos-precos-{arquivo}.csv",
            f"{BASE_ANP}/dsan/{mes_anterior.year}/{mes_anterior.month:02d}-dados-abertos-precos-{arquivo}.csv",
        ])
    return grupos


# Cidade em destaque no painel.
CIDADE_DESTAQUE = "CURITIBA"
UF_DESTAQUE = "PR"

# Nomes de produto padronizados. A chave é o texto já normalizado (sem acento, maiúsculo).
PRODUTOS = {
    "GASOLINA": "GASOLINA",
    "GASOLINA COMUM": "GASOLINA",
    "GASOLINA ADITIVADA": "GASOLINA ADITIVADA",
    "ETANOL": "ETANOL",
    "ETANOL HIDRATADO": "ETANOL",
    "DIESEL": "DIESEL",
    "OLEO DIESEL": "DIESEL",
    "DIESEL S10": "DIESEL S10",
    "OLEO DIESEL S10": "DIESEL S10",
    "DIESEL S-10": "DIESEL S10",
    "GNV": "GNV",
    "GLP": "GLP",
}

# Faixas de preço plausíveis (R$ por unidade). Valores fora delas são rejeitados
# como erro de digitação na origem, e não descartados em silêncio: entram no relatório.
FAIXAS_PRECO = {
    "GASOLINA": (3.0, 15.0),
    "GASOLINA ADITIVADA": (3.0, 15.0),
    "ETANOL": (2.0, 12.0),
    "DIESEL": (3.0, 15.0),
    "DIESEL S10": (3.0, 15.0),
    "GNV": (2.0, 12.0),
    "GLP": (60.0, 250.0),
}

# Proporção de referência: o etanol compensa quando custa até 70% da gasolina.
PARIDADE_ETANOL = 0.70

# Número mínimo de coletas para um município entrar nos rankings.
MIN_COLETAS_RANKING = 3
