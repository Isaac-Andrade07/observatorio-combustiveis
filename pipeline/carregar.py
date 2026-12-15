"""Etapa de carga: grava no SQLite de forma incremental e idempotente."""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from .config import PASTA_SQL
from .transformar import Relatorio


def agora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def conectar(caminho: Path | str) -> sqlite3.Connection:
    if str(caminho) != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    # Nem toda compilação do SQLite traz funções matemáticas; registramos sqrt para garantir.
    conexao.create_function("sqrt", 1, lambda x: math.sqrt(x) if x is not None and x >= 0 else None,
                            deterministic=True)
    conexao.execute("PRAGMA foreign_keys = ON")
    conexao.executescript((PASTA_SQL / "schema.sql").read_text(encoding="utf-8"))
    return conexao


def iniciar_execucao(conexao: sqlite3.Connection, fontes: list[str]) -> int:
    cursor = conexao.execute(
        "INSERT INTO execucoes (iniciado_em, fontes, status) VALUES (?, ?, 'em_andamento')",
        (agora(), json.dumps(fontes)),
    )
    conexao.commit()
    return cursor.lastrowid


def finalizar_execucao(conexao: sqlite3.Connection, execucao_id: int, status: str,
                       relatorio: Relatorio | None = None, inseridas: int = 0,
                       atualizadas: int = 0, erro: str | None = None) -> None:
    dados = relatorio.como_dict() if relatorio else {}
    detalhes = {"rejeicoes": dados.get("rejeicoes", {})}
    if erro:
        detalhes["erro"] = erro
    conexao.execute(
        """UPDATE execucoes SET finalizado_em = ?, status = ?, linhas_lidas = ?, aceitas = ?,
               rejeitadas = ?, duplicadas = ?, inseridas = ?, atualizadas = ?, detalhes = ?
           WHERE id = ?""",
        (agora(), status, dados.get("linhas_lidas", 0), dados.get("aceitas", 0),
         dados.get("rejeitadas", 0), dados.get("duplicadas", 0), inseridas, atualizadas,
         json.dumps(detalhes, ensure_ascii=False), execucao_id),
    )
    conexao.commit()


COLUNAS_AGREGADO = ["produto", "semana", "uf", "municipio", "coletas", "soma", "soma_quadrados", "minimo", "maximo"]
COLUNAS_EXECUCAO = ["id", "iniciado_em", "finalizado_em", "fontes", "linhas_lidas", "aceitas", "rejeitadas",
                    "duplicadas", "inseridas", "atualizadas", "status", "detalhes"]


def atualizar_agregado(conexao: sqlite3.Connection) -> int:
    """Recalcula o agregado das semanas presentes no detalhe. Semanas antigas ficam intactas."""
    with conexao:
        conexao.execute("DELETE FROM agregado_semanal WHERE semana IN (SELECT DISTINCT semana FROM vw_coletas)")
        cursor = conexao.execute(
            """INSERT INTO agregado_semanal
                   (produto, semana, uf, municipio, coletas, soma, soma_quadrados, minimo, maximo)
               SELECT produto, semana, uf, municipio, COUNT(*), SUM(valor_venda),
                      SUM(valor_venda * valor_venda), MIN(valor_venda), MAX(valor_venda)
               FROM vw_coletas
               GROUP BY produto, semana, uf, municipio"""
        )
    return cursor.rowcount


def importar_historico(conexao: sqlite3.Connection, caminho: Path) -> int:
    """Carrega o histórico agregado salvo no repositório (CSV), se existir."""
    if not caminho.exists():
        return 0
    df = pd.read_csv(caminho, dtype={"semana": str})
    with conexao:
        conexao.executemany(
            f"INSERT OR REPLACE INTO agregado_semanal ({', '.join(COLUNAS_AGREGADO)}) VALUES ({', '.join('?' * 9)})",
            df[COLUNAS_AGREGADO].itertuples(index=False, name=None),
        )
    return len(df)


def exportar_historico(conexao: sqlite3.Connection, caminho: Path) -> int:
    df = pd.read_sql_query(
        f"SELECT {', '.join(COLUNAS_AGREGADO)} FROM agregado_semanal ORDER BY semana, produto, uf, municipio",
        conexao,
    )
    for coluna in ("soma", "soma_quadrados", "minimo", "maximo"):
        df[coluna] = df[coluna].round(4)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(caminho, index=False)
    return len(df)


def importar_execucoes(conexao: sqlite3.Connection, caminho: Path) -> None:
    if not caminho.exists():
        return
    registros = json.loads(caminho.read_text(encoding="utf-8"))
    with conexao:
        conexao.executemany(
            f"INSERT OR IGNORE INTO execucoes ({', '.join(COLUNAS_EXECUCAO)}) VALUES ({', '.join('?' * 12)})",
            [tuple(r.get(c) for c in COLUNAS_EXECUCAO) for r in registros],
        )


def exportar_execucoes(conexao: sqlite3.Connection, caminho: Path) -> None:
    linhas = [dict(r) for r in conexao.execute(f"SELECT {', '.join(COLUNAS_EXECUCAO)} FROM execucoes ORDER BY id")]
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(linhas, ensure_ascii=False, indent=1), encoding="utf-8")


def carregar(conexao: sqlite3.Connection, validas: pd.DataFrame) -> tuple[int, int]:
    """Faz o upsert de postos e coletas numa única transação. Retorna (inseridas, atualizadas).

    Rodar o mesmo arquivo duas vezes não duplica nada: a chave da coleta é
    (cnpj, produto, data_coleta). Se a ANP corrigir um preço já publicado, a linha é atualizada.
    """
    if validas.empty:
        return 0, 0
    momento = agora()
    postos = validas.drop_duplicates(subset="cnpj", keep="last")
    registros_postos = [
        (r.cnpj, r.revenda, r.bandeira, r.regiao, r.uf, r.municipio, r.bairro, r.cep, momento)
        for r in postos.itertuples(index=False)
    ]
    registros_coletas = [
        (r.cnpj, r.produto, r.data_coleta, float(r.valor_venda), r.unidade)
        for r in validas.itertuples(index=False)
    ]
    with conexao:
        conexao.executemany(
            """INSERT INTO postos (cnpj, revenda, bandeira, regiao, uf, municipio, bairro, cep, atualizado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (cnpj) DO UPDATE SET revenda = excluded.revenda, bandeira = excluded.bandeira,
                   regiao = excluded.regiao, uf = excluded.uf, municipio = excluded.municipio,
                   bairro = excluded.bairro, cep = excluded.cep, atualizado_em = excluded.atualizado_em""",
            registros_postos,
        )
        antes = conexao.execute("SELECT COUNT(*) FROM coletas").fetchone()[0]
        conexao.executemany(
            "INSERT OR IGNORE INTO coletas (cnpj, produto, data_coleta, valor_venda, unidade) VALUES (?, ?, ?, ?, ?)",
            registros_coletas,
        )
        inseridas = conexao.execute("SELECT COUNT(*) FROM coletas").fetchone()[0] - antes
        mudancas_antes = conexao.total_changes
        conexao.executemany(
            """UPDATE coletas SET valor_venda = ?
               WHERE cnpj = ? AND produto = ? AND data_coleta = ? AND valor_venda <> ?""",
            [(v, c, p, d, v) for c, p, d, v, _ in registros_coletas],
        )
        atualizadas = conexao.total_changes - mudancas_antes
    return inseridas, atualizadas
