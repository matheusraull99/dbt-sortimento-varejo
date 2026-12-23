{{ config(
    materialized='incremental',
    incremental_strategy='append',
    pre_hook="{% if is_incremental() %}delete from {{ this }} where dia in (select dia from {{ ref('int_dias_afetados') }}){% endif %}"
) }}

-- depends_on: {{ ref('int_dias_afetados') }}
-- Apaga e regrava só os dias afetados. Apagar pelo dia, e não pela chave, cobre o dia que ficou sem venda nenhuma.
select
    dia_venda as dia,
    loja_id,
    produto_id,
    count(*) as vendas,
    sum(quantidade) as unidades,
    sum(quantidade * valor_unitario) as receita,
    max(atualizado_em) as atualizado_em
from {{ ref('slv_vendas') }}
where ativa
{% if is_incremental() %}
    and dia_venda in (select dia from {{ ref('int_dias_afetados') }})
{% endif %}
group by all
