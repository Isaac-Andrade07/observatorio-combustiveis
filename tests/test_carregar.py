from datetime import date

from pipeline import carregar
from pipeline.transformar import transformar
from tests.conftest import linha

HOJE = date(2026, 12, 14)


def preparar(bruto, linhas):
    validas, _ = transformar(bruto(linhas), HOJE)
    return validas


def test_carga_e_idempotente(conexao, bruto):
    validas = preparar(bruto, [linha(), linha(produto="ETANOL", valor="4,19")])
    assert carregar.carregar(conexao, validas) == (2, 0)
    assert carregar.carregar(conexao, validas) == (0, 0)
    assert conexao.execute("SELECT COUNT(*) FROM coletas").fetchone()[0] == 2


def test_correcao_de_preco_atualiza_linha(conexao, bruto):
    carregar.carregar(conexao, preparar(bruto, [linha(valor="6,29")]))
    assert carregar.carregar(conexao, preparar(bruto, [linha(valor="6,39")])) == (0, 1)
    assert conexao.execute("SELECT valor_venda FROM coletas").fetchone()[0] == 6.39


def test_agregado_preserva_semanas_antigas(conexao, bruto):
    carregar.carregar(conexao, preparar(bruto, [linha(data="18/11/2026"), linha(data="02/12/2026")]))
    carregar.atualizar_agregado(conexao)
    # Nova execução em banco limpo: só a semana mais recente chega no arquivo.
    conexao.execute("DELETE FROM coletas")
    carregar.carregar(conexao, preparar(bruto, [linha(data="02/12/2026", valor="6,49")]))
    carregar.atualizar_agregado(conexao)
    semanas = dict(conexao.execute("SELECT semana, soma FROM agregado_semanal").fetchall())
    assert semanas == {"2026-11-21": 6.29, "2026-12-05": 6.49}


def test_semana_termina_no_sabado(conexao, bruto):
    carregar.carregar(conexao, preparar(bruto, [linha(data="05/12/2026"), linha(cnpj="22.222.222/0001-22",
                                                                                  data="06/12/2026")]))
    semanas = [r[0] for r in conexao.execute("SELECT semana FROM vw_coletas ORDER BY data_coleta")]
    assert semanas == ["2026-12-05", "2026-12-12"]


def test_historico_e_execucoes_sobrevivem_ao_banco_novo(tmp_path, bruto):
    historico, execucoes = tmp_path / "h.csv", tmp_path / "e.json"
    con = carregar.conectar(":memory:")
    execucao = carregar.iniciar_execucao(con, ["teste"])
    carregar.carregar(con, preparar(bruto, [linha()]))
    carregar.atualizar_agregado(con)
    carregar.finalizar_execucao(con, execucao, "sucesso")
    carregar.exportar_historico(con, historico)
    carregar.exportar_execucoes(con, execucoes)

    novo = carregar.conectar(":memory:")
    assert carregar.importar_historico(novo, historico) == 1
    carregar.importar_execucoes(novo, execucoes)
    assert carregar.iniciar_execucao(novo, ["outra"]) == 2
