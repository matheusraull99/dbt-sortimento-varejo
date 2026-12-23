{{ config(materialized='table') }}

-- Dias que o fato precisa recalcular: o dia atual e o dia antigo de cada venda alterada.
-- A marca d'água vem do próprio fato. Um ref() criaria um ciclo, por isso a relação é buscada no banco.
{% set fato = adapter.get_relation(this.database, this.schema, 'fct_vendas_diarias') %}
with alteradas as (
    select * from {{ ref('slv_vendas') }}
    {% if fato is not none and not flags.FULL_REFRESH %}
    where atualizado_em > (select coalesce(max(atualizado_em), timestamptz '1970-01-01 00:00:00+00') from {{ fato }})
    {% endif %}
)

select dia_venda as dia from alteradas
union
select dia_anterior from alteradas where dia_anterior is not null
