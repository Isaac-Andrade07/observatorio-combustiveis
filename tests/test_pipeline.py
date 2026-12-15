"""Testes de ponta a ponta: arquivo CSV -> pipeline -> painel.json."""

import json
from datetime import date

import pytest

from pipeline.__main__ import main
from scripts.gerar_amostra import gerar
from tests.conftest import linha


@pytest.fixture
def caminhos(tmp_path):
    return {
        "banco": tmp_path / "trabalho.db",
        "historico": tmp_path / "historico.csv",
        "execucoes": tmp_path / "execucoes.json",
        "saida": tmp_path / "painel.json",
    }


def rodar(caminhos, *fontes, novo_banco=True):
    if novo_banco and caminhos["banco"].exists():
        caminhos["banco"].unlink()
    argumentos = []
    for fonte in fontes:
        argumentos += ["--fonte", str(fonte)]
    for chave, valor in caminhos.items():
        argumentos += [f"--{chave}", str(valor)]
    return main(argumentos)


def test_pipeline_completo_com_amostra(tmp_path, caminhos):
    amostra = tmp_path / "amostra.csv"
    gerar(amostra, semanas=6, semente=1, fim=date(2026, 12, 12))
    assert rodar(caminhos, amostra) == 0

    painel = json.loads(caminhos["saida"].read_text(encoding="utf-8"))
    assert painel["resumo"]["totais"]["semanas"] == 6
    assert painel["resumo"]["execucoes"][0]["status"] == "sucesso"
    # As 3 linhas com problema plantadas no gerador são rejeitadas, cada uma com seu motivo.
    assert painel["resumo"]["execucoes"][0]["rejeitadas"] == 3

    br = [r for r in painel["serie_semanal"] if r["produto"] == "GASOLINA" and r["escopo"] == "BR"]
    assert len(br) == 6 and br[0]["variacao_pct"] is None and br[1]["variacao_pct"] is not None

    for item in painel["paridade_etanol"]:
        assert item["compensa"] == ("ETANOL" if item["relacao"] <= 0.70 else "GASOLINA")

    baratos = [r["preco_medio"] for r in painel["ranking_municipios"]
               if r["produto"] == "GASOLINA" and r["grupo"] == "barato"]
    assert baratos == sorted(baratos)

    postos = [r for r in painel["postos_cidade"] if r["produto"] == "GASOLINA"]
    assert postos and [p["valor_venda"] for p in postos] == sorted(p["valor_venda"] for p in postos)


def test_execucoes_seguidas_acumulam_historico(tmp_path, caminhos):
    antigo, novo = tmp_path / "antigo.csv", tmp_path / "novo.csv"
    gerar(antigo, semanas=8, semente=1, fim=date(2026, 12, 12))
    gerar(novo, semanas=4, semente=2, fim=date(2026, 12, 12))
    assert rodar(caminhos, antigo) == 0
    assert rodar(caminhos, novo) == 0  # banco novo, como acontece no GitHub Actions

    painel = json.loads(caminhos["saida"].read_text(encoding="utf-8"))
    assert painel["resumo"]["totais"]["semanas"] == 8
    assert [e["id"] for e in painel["resumo"]["execucoes"]] == [2, 1]


def test_fonte_em_formato_inesperado_falha_e_fica_registrada(csv_anp, caminhos):
    arquivo = csv_anp([linha(valor="sem preco") for _ in range(5)])
    assert rodar(caminhos, arquivo) == 1
    execucoes = json.loads(caminhos["execucoes"].read_text(encoding="utf-8"))
    assert execucoes[-1]["status"] == "falha"
    assert not caminhos["saida"].exists()


def test_usa_fonte_alternativa_quando_a_principal_falha(tmp_path, caminhos):
    amostra = tmp_path / "amostra.csv"
    gerar(amostra, semanas=2, semente=3, fim=date(2026, 12, 12))
    pagina = tmp_path / "pagina.html"
    pagina.write_text("<html>Página não encontrada</html>", encoding="utf-8")

    from pipeline.__main__ import executar
    codigo = executar([[str(tmp_path / "nao-existe.csv"), str(pagina), str(amostra)]], caminhos["banco"],
                      caminhos["historico"], caminhos["execucoes"], caminhos["saida"])
    assert codigo == 0
    assert json.loads(caminhos["saida"].read_text(encoding="utf-8"))["resumo"]["totais"]["semanas"] == 2
