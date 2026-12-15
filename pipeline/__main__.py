"""Linha de comando do pipeline.

Exemplos:
    python -m pipeline                        # baixa os arquivos semanais da ANP
    python -m pipeline --fonte dados.csv      # usa um arquivo local
    python -m pipeline --apenas-exportar      # recalcula o painel a partir do que já está salvo
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

from . import carregar, extrair, indicadores, transformar
from .config import BANCO_PADRAO, EXECUCOES_PADRAO, HISTORICO_PADRAO, SAIDA_PADRAO, fontes_padrao

log = logging.getLogger("pipeline")

# Se menos que isso das linhas passar na validação, é mais provável que o formato da fonte
# tenha mudado do que os dados estarem ruins; a execução falha em vez de publicar algo errado.
MINIMO_ACEITO = 0.5


def preparar(banco: Path, historico: Path, execucoes: Path):
    conexao = carregar.conectar(banco)
    total = carregar.importar_historico(conexao, historico)
    carregar.importar_execucoes(conexao, execucoes)
    log.info("Histórico carregado: %d linhas agregadas", total)
    return conexao


def salvar(conexao, historico: Path, execucoes: Path, saida: Path, demonstracao: bool) -> None:
    linhas = carregar.exportar_historico(conexao, historico)
    carregar.exportar_execucoes(conexao, execucoes)
    indicadores.exportar(conexao, saida, demonstracao)
    log.info("Histórico salvo (%d linhas) e painel exportado em %s", linhas, saida)


def executar(fontes: list, banco: Path, historico: Path, execucoes: Path, saida: Path,
             demonstracao: bool = False) -> int:
    conexao = preparar(banco, historico, execucoes)
    execucao = carregar.iniciar_execucao(conexao, [g[0] if isinstance(g, list) else g for g in fontes])
    try:
        partes = []
        for grupo in fontes:
            alternativas = grupo if isinstance(grupo, list) else [grupo]
            for indice, fonte in enumerate(alternativas):
                try:
                    log.info("Extraindo %s", fonte)
                    partes.append(extrair.extrair(fonte))
                    break
                except Exception as erro:
                    if indice == len(alternativas) - 1:
                        raise
                    log.warning("Fonte indisponível (%s); tentando a alternativa seguinte", erro)
        bruto = pd.concat(partes, ignore_index=True)
        validas, relatorio = transformar.transformar(bruto)
        log.info("Linhas lidas: %d | aceitas: %d | rejeitadas: %d | duplicadas: %d",
                 relatorio.linhas_lidas, relatorio.aceitas, relatorio.rejeitadas, relatorio.duplicadas)
        for motivo, total in relatorio.rejeicoes.most_common():
            log.info("  rejeitadas por %s: %d", motivo, total)
        if not relatorio.linhas_lidas or relatorio.aceitas / relatorio.linhas_lidas < MINIMO_ACEITO:
            raise RuntimeError("Poucas linhas passaram na validação; o formato da fonte pode ter mudado.")
        inseridas, atualizadas = carregar.carregar(conexao, validas)
        agregadas = carregar.atualizar_agregado(conexao)
        log.info("Coletas novas: %d | corrigidas: %d | linhas agregadas recalculadas: %d",
                 inseridas, atualizadas, agregadas)
        carregar.finalizar_execucao(conexao, execucao, "sucesso", relatorio, inseridas, atualizadas)
    except Exception as erro:  # registra a falha no histórico de execuções antes de encerrar
        carregar.finalizar_execucao(conexao, execucao, "falha", erro=str(erro))
        carregar.exportar_execucoes(conexao, execucoes)
        log.error("Execução %d falhou: %s", execucao, erro)
        return 1
    salvar(conexao, historico, execucoes, saida, demonstracao)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline", description="Pipeline de preços de combustíveis da ANP")
    parser.add_argument("--fonte", action="append", help="URL ou arquivo CSV (pode repetir)")
    parser.add_argument("--banco", type=Path, default=BANCO_PADRAO)
    parser.add_argument("--historico", type=Path, default=HISTORICO_PADRAO)
    parser.add_argument("--execucoes", type=Path, default=EXECUCOES_PADRAO)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    parser.add_argument("--apenas-exportar", action="store_true")
    parser.add_argument("--demonstracao", action="store_true", help="marca o painel como dados de demonstração")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.apenas_exportar:
        conexao = preparar(args.banco, args.historico, args.execucoes)
        indicadores.exportar(conexao, args.saida, args.demonstracao)
        log.info("Painel exportado em %s", args.saida)
        return 0
    return executar(args.fonte or fontes_padrao(), args.banco, args.historico, args.execucoes,
                    args.saida, args.demonstracao)


if __name__ == "__main__":
    sys.exit(main())
