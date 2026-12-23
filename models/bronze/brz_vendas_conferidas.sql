-- Converte os tipos e dá o motivo da rejeição. Nada é descartado em silêncio.
with convertida as (
    select
        b.carga,
        b.venda_id,
        try_cast(b.dia_venda as date) as dia_venda,
        b.loja_id,
        b.produto_id,
        try_cast(b.quantidade as integer) as quantidade,
        try_cast(b.valor_unitario as decimal(12, 2)) as valor_unitario,
        b.situacao,
        l.loja_id is not null as loja_existe,
        p.produto_id is not null as produto_existe
    from {{ ref('brz_vendas') }} as b
    left join {{ ref('lojas') }} as l on l.loja_id = b.loja_id
    left join {{ ref('produtos') }} as p on p.produto_id = b.produto_id
)

select
    * exclude (loja_existe, produto_existe),
    case
        when venda_id is null then 'sem venda_id'
        when dia_venda is null then 'dia inválido'
        when dia_venda > carga then 'venda no futuro'
        when not loja_existe then 'loja desconhecida'
        when not produto_existe then 'produto desconhecido'
        when quantidade is null or quantidade <= 0 then 'quantidade inválida'
        when valor_unitario is null or valor_unitario < 0 then 'valor inválido'
        when situacao is null or situacao not in ('ok', 'cancelada') then 'situação desconhecida'
    end as motivo_rejeicao
from convertida
