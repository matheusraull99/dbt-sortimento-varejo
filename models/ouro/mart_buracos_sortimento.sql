{{ config(materialized='table') }}

-- Produto que quase todas as lojas do mesmo porte vendem e esta não vendeu na janela.
with fim as (
    select max(dia) as dia from {{ ref('fct_vendas_diarias') }}
),

vendido as (
    select f.loja_id, l.porte, f.produto_id, sum(f.unidades) as unidades
    from {{ ref('fct_vendas_diarias') }} as f
    inner join {{ ref('lojas') }} as l on l.loja_id = f.loja_id
    where f.dia > (select dia from fim) - {{ var('dias_analise') }}
    group by all
),

lojas_por_porte as (
    select porte, count(*) as lojas from {{ ref('lojas') }} group by porte
),

no_porte as (
    select v.porte, v.produto_id, count(*) / any_value(p.lojas) as presenca, median(v.unidades) as unidades_medianas
    from vendido as v
    inner join lojas_por_porte as p on p.porte = v.porte
    group by v.porte, v.produto_id
)

select
    l.loja_id,
    l.porte,
    n.produto_id,
    p.categoria,
    round(n.presenca, 2) as presenca_no_porte,
    n.unidades_medianas
from {{ ref('lojas') }} as l
inner join no_porte as n on n.porte = l.porte
inner join {{ ref('produtos') }} as p on p.produto_id = n.produto_id
left join vendido as v on v.loja_id = l.loja_id and v.produto_id = n.produto_id
where v.loja_id is null and n.presenca >= {{ var('presenca_minima') }}
order by n.unidades_medianas desc, l.loja_id, n.produto_id
