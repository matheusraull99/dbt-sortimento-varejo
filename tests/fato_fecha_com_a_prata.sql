-- Compara os totais por dia. Qualquer dia que o incremental esqueceu de recalcular aparece aqui.
with prata as (
    select dia_venda as dia, count(*) as vendas, sum(quantidade * valor_unitario) as receita
    from {{ ref('slv_vendas') }}
    where ativa
    group by dia_venda
),

ouro as (
    select dia, sum(vendas) as vendas, sum(receita) as receita from {{ ref('fct_vendas_diarias') }} group by dia
)

select *
from prata
full join ouro using (dia)
where prata.vendas is distinct from ouro.vendas or prata.receita is distinct from ouro.receita
