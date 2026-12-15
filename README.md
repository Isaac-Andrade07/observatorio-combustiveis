# Observatório de Preços de Combustíveis

Pipeline de dados que coleta, valida e organiza os preços de combustíveis pesquisados semanalmente pela ANP, e um painel web que apresenta os resultados. A atualização é automática: toda semana o GitHub Actions baixa os dados novos, executa o pipeline e publica o painel atualizado.

**Painel:** https://isaac-andrade07.github.io/observatorio-combustiveis/

## Perguntas que o painel responde

- Qual é o preço médio de cada combustível no Brasil e em cada estado, e quanto ele variou na semana?
- Em quais estados o etanol compensa mais que a gasolina (relação de preço até 70%)?
- Quais são os postos mais baratos de Curitiba no momento?
- Quais municípios estão com o combustível mais barato e mais caro?
- Em quais estados vale mais a pena pesquisar antes de abastecer (maior diferença entre postos)?
- Postos de bandeira branca são mais baratos que os de bandeira?

## Arquitetura

```
ANP (CSV semanal)
      |
      v
  Extração  ---- várias fontes alternativas, novas tentativas em caso de falha
      |
      v
Transformação --- padroniza colunas, converte tipos e valida cada linha
      |           (as rejeitadas são contadas por motivo)
      v
    Carga   ---- SQLite com upsert: rodar duas vezes não duplica dados
      |
      v
  Agregado  ---- histórico semanal por município, que cresce a cada execução
      |
      v
Indicadores ---- consultas SQL com CTEs e funções de janela
      |
      v
painel.json ---> painel web (GitHub Pages)
```

### Extração

O arquivo "últimas 4 semanas" da ANP é substituído toda semana. Para cada arquivo, o pipeline conhece endereços alternativos (arquivo semanal e arquivos mensais) e usa o primeiro que responder. Ele também reconhece quando a fonte devolve uma página HTML no lugar do CSV e aceita arquivos em UTF-8 ou Latin-1.

### Transformação e qualidade dos dados

Cada linha passa por regras de validação. A linha rejeitada é contada pelo primeiro motivo que a reprovar:

| Regra | Exemplo de problema |
|---|---|
| CNPJ com 14 dígitos | CNPJ vazio ou incompleto |
| UF com duas letras | sigla digitada errada |
| Município preenchido | campo em branco |
| Produto conhecido | combustível fora da pesquisa |
| Data válida e não futura | 31/02, data no ano seguinte |
| Preço numérico | texto no lugar do valor |
| Preço dentro da faixa plausível | R$ 62,90 por litro de gasolina |

Coletas repetidas do mesmo posto, produto e dia são removidas. Se menos da metade das linhas passar na validação, a execução falha em vez de publicar dados errados: nesse caso, é mais provável que o formato da fonte tenha mudado. Toda execução, com sucesso ou falha, fica registrada em `data/execucoes.json` e aparece no painel.

### Modelo de dados

| Tabela | Conteúdo |
|---|---|
| `postos` | Dimensão: CNPJ, nome, bandeira, município, UF e bairro |
| `coletas` | Fato: preço de venda por posto, produto e data (chave composta) |
| `agregado_semanal` | Histórico permanente: por produto, semana e município, guarda quantidade, soma, soma dos quadrados, mínimo e máximo |
| `execucoes` | Registro de cada execução e da qualidade dos dados |

O agregado guarda somas, e não médias prontas. Assim, a média e o desvio padrão podem ser recalculados corretamente em qualquer nível (município, estado ou Brasil), sem distorcer o peso de cada local.

O banco SQLite é só a área de trabalho de cada execução. O que precisa persistir fica em arquivos de texto versionados no repositório: `data/historico_semanal.csv` e `data/execucoes.json`.

### Indicadores em SQL

As consultas estão em [`sql/indicadores`](sql/indicadores):

| Arquivo | O que calcula | Técnicas |
|---|---|---|
| `serie_semanal.sql` | Preço médio semanal e variação sobre a semana anterior | CTE, `UNION ALL`, `LAG` com janela nomeada |
| `ranking_municipios.sql` | 10 municípios mais baratos e 10 mais caros | `RANK` particionado por produto |
| `paridade_etanol.sql` | Relação etanol/gasolina por UF | agregação condicional com `CASE` |
| `postos_cidade.sql` | Postos mais baratos de Curitiba | `ROW_NUMBER` para pegar o último preço de cada posto |
| `dispersao_uf.sql` | Menor, maior, amplitude e coeficiente de variação | variância a partir das somas |
| `bandeiras.sql` | Preço por bandeira comparado à média nacional | `JOIN` entre agregações |

## Como executar

Requisitos: Python 3.11 ou superior.

```bash
pip install -r requirements-dev.txt

# Baixa os dados atuais da ANP e gera o painel
python -m pipeline

# Ou, sem internet, com um arquivo de demonstração no mesmo formato da ANP
python scripts/gerar_amostra.py data/amostra.csv --semanas 12
python -m pipeline --fonte data/amostra.csv --demonstracao

# Para abrir o painel localmente
python -m http.server --directory docs 8000
```

## Testes

```bash
pytest -q
ruff check .
```

Os testes cobrem as regras de validação, a conversão de preços e datas, as duas codificações de arquivo, a idempotência da carga, a correção de preços já publicados, a preservação do histórico entre execuções, o uso de fontes alternativas e o pipeline completo de ponta a ponta.

## Automação

- `.github/workflows/ci.yml`: lint e testes a cada envio de código.
- `.github/workflows/atualizar-dados.yml`: toda segunda-feira executa os testes e o pipeline, e publica no repositório o histórico, o registro de execuções e o `painel.json`. Também pode ser disparado manualmente na aba Actions.

## Estrutura

```
pipeline/      extração, transformação, carga, indicadores e linha de comando
sql/           modelo do banco e consultas dos indicadores
scripts/       gerador de dados de demonstração
tests/         testes automatizados
docs/          painel web publicado no GitHub Pages
data/          histórico agregado e registro de execuções
```

## Fonte dos dados

Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Série Histórica de Preços de Combustíveis (Levantamento de Preços de Combustíveis), publicada sob licença Creative Commons Attribution. Os preços são de venda ao consumidor, coletados por empresa contratada pela ANP em uma amostra de postos.

## Tecnologias

Python, pandas, SQL (SQLite), pytest, Ruff, GitHub Actions, GitHub Pages, HTML, CSS, JavaScript e Chart.js.

## Licença

MIT
