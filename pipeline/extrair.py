"""Etapa de extração: obtém os CSVs da ANP (URL ou arquivo local) e lê para um DataFrame."""

from __future__ import annotations

import io
import logging
import time
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)

TENTATIVAS = 3
TIMEOUT = 60


def baixar(url: str) -> bytes:
    """Baixa um arquivo com novas tentativas em caso de falha temporária."""
    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": "observatorio-combustiveis/1.0"})
            resposta.raise_for_status()
            log.info("Baixado %s (%d bytes)", url, len(resposta.content))
            return resposta.content
        except requests.RequestException as erro:
            ultimo_erro = erro
            log.warning("Tentativa %d de %d falhou para %s: %s", tentativa, TENTATIVAS, url, erro)
            time.sleep(2 * tentativa)
    raise RuntimeError(f"Não foi possível baixar {url}") from ultimo_erro


def ler_bytes(conteudo: bytes) -> pd.DataFrame:
    """Lê o CSV da ANP. Os arquivos usam ';' e já apareceram em UTF-8 e em Latin-1."""
    for codificacao in ("utf-8-sig", "latin-1"):
        try:
            texto = conteudo.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    if texto.lstrip()[:1] == "<":
        raise ValueError("A fonte devolveu uma página HTML em vez de um CSV")
    separador = ";" if texto.split("\n", 1)[0].count(";") >= texto.split("\n", 1)[0].count(",") else ","
    return pd.read_csv(io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False)


def extrair(fonte: str) -> pd.DataFrame:
    """Aceita uma URL (http/https) ou o caminho de um arquivo local."""
    if fonte.startswith(("http://", "https://")):
        return ler_bytes(baixar(fonte))
    return ler_bytes(Path(fonte).read_bytes())
