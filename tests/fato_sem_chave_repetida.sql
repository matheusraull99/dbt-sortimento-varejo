select dia, loja_id, produto_id
from {{ ref('fct_vendas_diarias') }}
group by all
having count(*) > 1
