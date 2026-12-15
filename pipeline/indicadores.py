"""Calcula os indicadores a partir das consultas SQL e monta o JSON consumido pelo painel."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .carregar import agora
from .config import CIDADE_DESTAQUE, MIN_COLETAS_RANKING, PARIDADE_ETANOL, PASTA_SQL, UF_DESTAQUE


def consultar(conexao: sqlite3.Connection, nome: str, **parametros) -> list[dict]:
    sql = (PASTA_SQL / "indicadores" / f"{nome}.sql").read_text(encoding="utf-8")
    return [dict(linha) for linha in conexao.execute(sql, parametros)]


def resumo(conexao: sqlite3.Connection) -> dict:
    historico = conexao.execute(
        """SELECT COALESCE(SUM(coletas), 0) AS coletas, COUNT(DISTINCT uf || '|' || municipio) AS municipios,
                  COUNT(DISTINCT semana) AS semanas, MIN(semana) AS primeira_semana, MAX(semana) AS ultima_semana
           FROM agregado_semanal"""
    ).fetchone()
    recente = conexao.execute(
        "SELECT COUNT(DISTINCT cnpj) AS postos, MAX(data_coleta) AS ultima_coleta FROM vw_coletas"
    ).fetchone()
    totais = {**dict(historico), **dict(recente)}
    execucoes = [dict(e) for e in conexao.execute(
        """SELECT id, iniciado_em, finalizado_em, status, linhas_lidas, aceitas, rejeitadas,
                  duplicadas, inseridas, atualizadas, detalhes
           FROM execucoes ORDER BY id DESC LIMIT 10"""
    )]
    for e in execucoes:
        e["detalhes"] = json.loads(e["detalhes"]) if e["detalhes"] else {}
    return {"totais": totais, "execucoes": execucoes}


def gerar_painel(conexao: sqlite3.Connection, demonstracao: bool = False) -> dict:
    return {
        "gerado_em": agora(),
        "demonstracao": demonstracao,
        "fonte": "ANP - Série Histórica de Preços de Combustíveis (Levantamento de Preços de Combustíveis)",
        "cidade_destaque": {"municipio": CIDADE_DESTAQUE, "uf": UF_DESTAQUE},
        "paridade_referencia": PARIDADE_ETANOL,
        "resumo": resumo(conexao),
        "serie_semanal": consultar(conexao, "serie_semanal"),
        "ranking_municipios": consultar(conexao, "ranking_municipios", min_coletas=MIN_COLETAS_RANKING, limite=10),
        "paridade_etanol": consultar(conexao, "paridade_etanol", paridade=PARIDADE_ETANOL),
        "postos_cidade": consultar(conexao, "postos_cidade", uf=UF_DESTAQUE, cidade=CIDADE_DESTAQUE, limite=10),
        "dispersao_uf": consultar(conexao, "dispersao_uf"),
        "bandeiras": consultar(conexao, "bandeiras", min_coletas=MIN_COLETAS_RANKING * 10),
    }


def exportar(conexao: sqlite3.Connection, destino: Path, demonstracao: bool = False) -> dict:
    painel = gerar_painel(conexao, demonstracao)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(painel, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return painel
