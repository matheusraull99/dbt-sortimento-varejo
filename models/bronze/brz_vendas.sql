-- Os arquivos como chegaram, tudo texto. O nome do arquivo é a data da carga.
select
    cast(regexp_extract(filename, '(\d{4}-\d{2}-\d{2})\.csv$', 1) as date) as carga,
    venda_id,
    dia_venda,
    loja_id,
    produto_id,
    quantidade,
    valor_unitario,
    situacao
from read_csv('{{ var("pasta_dados") }}/vendas/*.csv', all_varchar = true, header = true, filename = true)
