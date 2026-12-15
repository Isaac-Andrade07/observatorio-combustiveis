import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import carregar  # noqa: E402

CABECALHO = ("Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;"
             "Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;"
             "Unidade de Medida;Bandeira")


def linha(uf="PR", municipio="CURITIBA", revenda="POSTO A", cnpj="11.111.111/0001-11", produto="GASOLINA",
          data="02/12/2026", valor="6,29", bandeira="BRANCA", bairro="CENTRO", regiao="S"):
    return ";".join([regiao, uf, municipio, revenda, cnpj, "RUA", "1", "", bairro, "80000-000", produto,
                     data, valor, "", "R$ / litro", bandeira])


@pytest.fixture
def csv_anp(tmp_path):
    """Escreve um CSV no formato da ANP e devolve o caminho."""
    def _criar(linhas, nome="anp.csv", codificacao="utf-8"):
        caminho = tmp_path / nome
        caminho.write_text("\n".join([CABECALHO, *linhas]) + "\n", encoding=codificacao)
        return caminho
    return _criar


@pytest.fixture
def bruto():
    def _criar(linhas):
        dados = [item.split(";") for item in linhas]
        return pd.DataFrame(dados, columns=CABECALHO.split(";"))
    return _criar


@pytest.fixture
def conexao():
    con = carregar.conectar(":memory:")
    yield con
    con.close()
