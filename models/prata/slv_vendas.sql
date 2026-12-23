{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='venda_id') }}

-- Uma linha por venda, sempre na versão válida mais recente.
with versoes as (
    select * from {{ ref('brz_vendas_conferidas') }} where motivo_rejeicao is null
),

{% if is_incremental() %}
vendas_tocadas as (
    select distinct venda_id from versoes where {{ janela_de_carga('carga') }}
    {% if var('carga_inicio') is not none %}
    -- Venda que estava no arquivo antigo e sumiu do arquivo corrigido.
    union
    select venda_id from {{ this }} where {{ janela_de_carga('carga') }}
    {% endif %}
),
{% endif %}

-- Relê todas as versões das vendas tocadas, não só as da janela. Sem isso,
-- reprocessar uma carga antiga devolveria a versão velha por cima da nova.
ultima as (
    select *
    from versoes
    {% if is_incremental() %}
    where venda_id in (select venda_id from vendas_tocadas)
    {% endif %}
    qualify row_number() over (partition by venda_id order by carga desc, situacao, quantidade desc, dia_venda desc) = 1
)

{% if is_incremental() %}
select
    t.venda_id,
    coalesce(u.carga, a.carga) as carga,
    coalesce(u.dia_venda, a.dia_venda) as dia_venda,
    coalesce(u.loja_id, a.loja_id) as loja_id,
    coalesce(u.produto_id, a.produto_id) as produto_id,
    coalesce(u.quantidade, a.quantidade) as quantidade,
    coalesce(u.valor_unitario, a.valor_unitario) as valor_unitario,
    -- Sem versão no bronze, a venda fica marcada como inativa em vez de sumir.
    coalesce(u.situacao = 'ok', false) as ativa,
    a.dia_venda as dia_anterior,
    cast('{{ run_started_at.isoformat() }}' as timestamptz) as atualizado_em
from vendas_tocadas as t
left join ultima as u on u.venda_id = t.venda_id
left join {{ this }} as a on a.venda_id = t.venda_id
{% else %}
select
    venda_id,
    carga,
    dia_venda,
    loja_id,
    produto_id,
    quantidade,
    valor_unitario,
    situacao = 'ok' as ativa,
    cast(null as date) as dia_anterior,
    cast('{{ run_started_at.isoformat() }}' as timestamptz) as atualizado_em
from ultima
{% endif %}
