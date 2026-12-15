from datetime import date

import pytest

from pipeline.extrair import extrair
from pipeline.transformar import normalizar_coluna, transformar
from tests.conftest import CABECALHO, linha

HOJE = date(2026, 12, 14)


def test_linha_valida_e_padronizada(bruto):
    validas, rel = transformar(bruto([linha(produto="Gasolina Comum", valor="6,29", municipio="São José")]), HOJE)
    assert rel.aceitas == 1 and rel.rejeitadas == 0
    registro = validas.iloc[0]
    assert registro.cnpj == "11111111000111"
    assert registro.produto == "GASOLINA"
    assert registro.municipio == "SAO JOSE"
    assert registro.data_coleta == "2026-12-02"
    assert registro.valor_venda == pytest.approx(6.29)


@pytest.mark.parametrize("campos, motivo", [
    ({"cnpj": "123"}, "cnpj_invalido"),
    ({"uf": "PRX"}, "uf_invalida"),
    ({"municipio": ""}, "municipio_vazio"),
    ({"produto": "QUEROSENE"}, "produto_desconhecido"),
    ({"data": "31/02/2026"}, "data_invalida"),
    ({"data": "20/12/2026"}, "data_futura"),
    ({"valor": "abc"}, "preco_invalido"),
    ({"valor": "62,90"}, "preco_fora_da_faixa"),
])
def test_rejeicoes_tem_motivo(bruto, campos, motivo):
    validas, rel = transformar(bruto([linha(**campos)]), HOJE)
    assert validas.empty
    assert rel.rejeicoes == {motivo: 1}


def test_primeiro_motivo_e_o_unico_contado(bruto):
    _, rel = transformar(bruto([linha(cnpj="", valor="abc")]), HOJE)
    assert rel.rejeicoes == {"cnpj_invalido": 1}


def test_duplicadas_mantem_a_ultima(bruto):
    validas, rel = transformar(bruto([linha(valor="6,10"), linha(valor="6,20")]), HOJE)
    assert rel.duplicadas == 1 and len(validas) == 1
    assert validas.iloc[0].valor_venda == pytest.approx(6.20)


def test_bandeira_vazia_vira_nao_informada(bruto):
    validas, _ = transformar(bruto([linha(bandeira="")]), HOJE)
    assert validas.iloc[0].bandeira == "NAO INFORMADA"


def test_coluna_obrigatoria_ausente(bruto):
    df = bruto([linha()]).drop(columns=["Valor de Venda"])
    with pytest.raises(ValueError, match="valor_venda"):
        transformar(df, HOJE)


def test_cabecalho_com_acentos_e_variacoes():
    assert normalizar_coluna("Região - Sigla") == "regiao_sigla"
    assert normalizar_coluna(" Valor de Venda ") == "valor_de_venda"


@pytest.mark.parametrize("codificacao", ["utf-8", "latin-1"])
def test_extrai_arquivo_nas_duas_codificacoes(csv_anp, codificacao):
    caminho = csv_anp([linha(municipio="SÃO JOSÉ DOS PINHAIS")], codificacao=codificacao)
    df = extrair(str(caminho))
    assert list(df.columns) == CABECALHO.split(";")
    assert df.iloc[0]["Municipio"] == "SÃO JOSÉ DOS PINHAIS"


@pytest.mark.parametrize("texto, esperado", [("6,29", 6.29), ("6.29", 6.29), ("1.234,50", 1234.5), (" 4,1 ", 4.1)])
def test_conversao_de_preco(texto, esperado):
    import pandas as pd

    from pipeline.transformar import converter_preco
    assert converter_preco(pd.Series([texto])).iloc[0] == pytest.approx(esperado)
