# dbt-sortimento-varejo

**Vendas de varejo em dbt + DuckDB, com foco no que quebra carga incremental: venda atrasada, correção, cancelamento e arquivo regravado.**

A pergunta que o projeto responde: *a carga incremental dá o mesmo resultado de refazer tudo do zero?* Um teste carrega os dados em partes, refaz com `--full-refresh` e compara linha a linha.

No fim da linha há um uso de negócio: apontar o produto que quase todas as lojas do mesmo porte vendem e uma delas não.

## Rodar

```bash
pip install -e .
python gerar_dados.py          # 60 dias de vendas fictícias em dados/
dbt build --profiles-dir .
```

Não precisa de banco nem de nuvem. O resultado fica em `sortimento.duckdb`.

## Camadas

| Camada | Modelo | O que faz |
|---|---|---|
| Bronze | `brz_vendas` | Os arquivos como chegaram |
| Bronze | `brz_vendas_conferidas` | Converte tipos e dá o motivo de cada rejeição |
| Prata | `slv_vendas` | Uma linha por venda, na versão válida mais recente (incremental) |
| Prata | `int_dias_afetados` | Quais dias precisam ser recalculados |
| Ouro | `fct_vendas_diarias` | Vendas por dia, loja e produto (incremental) |
| Ouro | `mart_buracos_sortimento` | Produto comum no porte e sem venda nesta loja |
| Monitoramento | `mon_cargas` | Carga ausente, volume baixo ou rejeição alta |

## Reprocessar um intervalo

Se a origem regravar um arquivo já carregado, a execução normal não percebe. Peça o intervalo:

```bash
dbt build --profiles-dir . --vars '{carga_inicio: 2026-01-10, carga_fim: 2026-01-12}'
```

Dá para repetir à vontade: o resultado é o mesmo.

## Decisões

- **O backfill relê todas as versões das vendas tocadas.** Processar só o arquivo antigo devolveria a versão velha por cima da correção que veio depois.
- **Arquivo atrasado entra sozinho.** A execução normal pega toda carga que a prata ainda não tem, em vez de olhar só para depois da última data.
- **O fato apaga por dia, não por chave.** Se uma correção muda a venda de dia, o dia antigo também é recalculado, mesmo que fique vazio.
- **Linha ruim não apaga a boa.** Uma correção com quantidade -1 é rejeitada com motivo, e a versão anterior continua valendo.
- **Venda que sumiu do arquivo corrigido vira inativa**, em vez de ser apagada sem rastro.
- **Os totais do ouro são comparados com os da prata em toda execução**, dia a dia.

## Limites

- Os dados são fictícios, e os buracos de sortimento da loja L04 foram plantados para conferir se o modelo os encontra.
- "Não vendeu" não é o mesmo que "não tem no sortimento": pode ser falta de estoque. Sem dado de estoque, o modelo não separa os dois casos.
- O bronze é uma view sobre os CSVs, então cada execução relê todos os arquivos. Com volume grande, ele precisaria ser uma tabela particionada.
- Se o ouro falhar e a mesma venda mudar de dia de novo antes da próxima execução, o dia do meio fica desatualizado. O teste de fechamento acusa, e `--full-refresh` resolve.
- Só foi executado no DuckDB. Em BigQuery ou outro banco, a leitura dos arquivos e parte das funções mudam.

## Testes

```bash
pip install -e ".[dev]"
pytest -n auto
```

São 11 testes que rodam o dbt de verdade contra cargas pequenas, além dos testes do próprio dbt.

Licença MIT.
