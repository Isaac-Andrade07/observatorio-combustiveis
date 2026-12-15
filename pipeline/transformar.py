"""Etapa de transformação: padroniza colunas, valida cada linha e registra o motivo das rejeições."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .config import FAIXAS_PRECO, PRODUTOS

# Nomes de coluna normalizados -> nome interno. Cobre as variações já publicadas pela ANP.
MAPA_COLUNAS = {
    "regiao_sigla": "regiao",
    "regiao": "regiao",
    "estado_sigla": "uf",
    "sigla_estado": "uf",
    "estado": "uf",
    "municipio": "municipio",
    "sigla_municipio": "municipio",
    "revenda": "revenda",
    "cnpj_da_revenda": "cnpj",
    "cnpj": "cnpj",
    "bairro": "bairro",
    "cep": "cep",
    "produto": "produto",
    "data_da_coleta": "data_coleta",
    "valor_de_venda": "valor_venda",
    "unidade_de_medida": "unidade",
    "bandeira": "bandeira",
}
OBRIGATORIAS = ["uf", "municipio", "cnpj", "produto", "data_coleta", "valor_venda"]
SAIDA = ["cnpj", "revenda", "bandeira", "regiao", "uf", "municipio", "bairro", "cep",
         "produto", "data_coleta", "valor_venda", "unidade"]


@dataclass
class Relatorio:
    linhas_lidas: int = 0
    aceitas: int = 0
    duplicadas: int = 0
    rejeicoes: Counter = field(default_factory=Counter)

    @property
    def rejeitadas(self) -> int:
        return sum(self.rejeicoes.values())

    def como_dict(self) -> dict:
        return {
            "linhas_lidas": self.linhas_lidas,
            "aceitas": self.aceitas,
            "rejeitadas": self.rejeitadas,
            "duplicadas": self.duplicadas,
            "rejeicoes": dict(self.rejeicoes),
        }


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")


def normalizar_coluna(nome: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", sem_acento(nome).lower()).strip("_")


def normalizar_texto(serie: pd.Series) -> pd.Series:
    return serie.fillna("").map(lambda v: re.sub(r"\s+", " ", sem_acento(str(v))).strip().upper())


def converter_preco(serie: pd.Series) -> pd.Series:
    """'6,29' -> 6.29; '1.234,50' -> 1234.5; '6.29' -> 6.29. Texto inválido vira NaN."""
    texto = serie.fillna("").astype(str).str.strip()
    com_virgula = texto.str.contains(",", regex=False)
    texto = texto.where(~com_virgula, texto.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(texto, errors="coerce")


def padronizar_colunas(bruto: pd.DataFrame) -> pd.DataFrame:
    renomear = {}
    for coluna in bruto.columns:
        chave = normalizar_coluna(coluna)
        if chave in MAPA_COLUNAS and MAPA_COLUNAS[chave] not in renomear.values():
            renomear[coluna] = MAPA_COLUNAS[chave]
    df = bruto.rename(columns=renomear)
    faltando = [c for c in OBRIGATORIAS if c not in df.columns]
    if faltando:
        raise ValueError(f"Arquivo sem as colunas obrigatórias: {', '.join(faltando)}")
    for coluna in SAIDA:
        if coluna not in df.columns:
            df[coluna] = ""
    return df[SAIDA].copy()


def transformar(bruto: pd.DataFrame, hoje: date | None = None) -> tuple[pd.DataFrame, Relatorio]:
    """Retorna as linhas válidas e um relatório com a contagem de cada motivo de rejeição."""
    hoje = hoje or date.today()
    relatorio = Relatorio(linhas_lidas=len(bruto))
    df = padronizar_colunas(bruto)

    for coluna in ("revenda", "bandeira", "regiao", "uf", "municipio", "bairro", "unidade"):
        df[coluna] = normalizar_texto(df[coluna])
    df["cnpj"] = df["cnpj"].fillna("").astype(str).str.replace(r"\D", "", regex=True)
    df["cep"] = df["cep"].fillna("").astype(str).str.replace(r"\D", "", regex=True)
    df["produto"] = normalizar_texto(df["produto"]).map(lambda p: PRODUTOS.get(p, p))
    df["data_coleta"] = pd.to_datetime(df["data_coleta"].astype(str).str.strip(), format="%d/%m/%Y", errors="coerce")
    df["valor_venda"] = converter_preco(df["valor_venda"])
    df["bandeira"] = df["bandeira"].replace("", "NAO INFORMADA")

    faixa_min = df["produto"].map(lambda p: FAIXAS_PRECO.get(p, (float("nan"),) * 2)[0])
    faixa_max = df["produto"].map(lambda p: FAIXAS_PRECO.get(p, (float("nan"),) * 2)[1])

    # A ordem importa: cada linha recebe apenas o primeiro motivo que a reprova.
    regras = [
        ("cnpj_invalido", df["cnpj"].str.len() != 14),
        ("uf_invalida", ~df["uf"].str.fullmatch(r"[A-Z]{2}")),
        ("municipio_vazio", df["municipio"] == ""),
        ("produto_desconhecido", ~df["produto"].isin(FAIXAS_PRECO.keys())),
        ("data_invalida", df["data_coleta"].isna()),
        ("data_futura", df["data_coleta"] > pd.Timestamp(hoje)),
        ("preco_invalido", df["valor_venda"].isna()),
        ("preco_fora_da_faixa", (df["valor_venda"] < faixa_min) | (df["valor_venda"] > faixa_max)),
    ]
    rejeitada = pd.Series(False, index=df.index)
    for motivo, condicao in regras:
        nova = condicao.fillna(False) & ~rejeitada
        if nova.any():
            relatorio.rejeicoes[motivo] += int(nova.sum())
        rejeitada |= nova

    validas = df[~rejeitada].copy()
    antes = len(validas)
    validas = validas.drop_duplicates(subset=["cnpj", "produto", "data_coleta"], keep="last")
    relatorio.duplicadas = antes - len(validas)
    validas["data_coleta"] = validas["data_coleta"].dt.strftime("%Y-%m-%d")
    validas["valor_venda"] = validas["valor_venda"].round(3)
    relatorio.aceitas = len(validas)
    return validas.reset_index(drop=True), relatorio
