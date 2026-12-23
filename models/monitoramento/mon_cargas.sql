-- Uma linha por dia esperado de carga. Dia sem arquivo aparece como ausente, em vez de não aparecer.
with contagem as (
    select
        carga,
        count(*) as linhas,
        count(motivo_rejeicao) as rejeitadas
    from {{ ref('brz_vendas_conferidas') }}
    group by carga
),

esperadas as (
    select cast(unnest(generate_series(min(carga), max(carga), interval 1 day)) as date) as carga from contagem
),

comparada as (
    select
        e.carga,
        coalesce(c.linhas, 0) as linhas,
        coalesce(c.rejeitadas, 0) as rejeitadas,
        median(c.linhas) over (order by e.carga rows between 7 preceding and 1 preceding) as mediana_7_cargas
    from esperadas as e
    left join contagem as c on c.carga = e.carga
)

select
    *,
    case
        when linhas = 0 then 'ausente'
        when linhas < 0.5 * mediana_7_cargas then 'baixa'
        when rejeitadas > 0.05 * linhas then 'muita rejeição'
        else 'ok'
    end as estado
from comparada
