{# Quais cargas esta execução processa.
   Backfill: o intervalo pedido em carga_inicio e carga_fim.
   Dia a dia: toda carga que a prata ainda não tem, inclusive um arquivo antigo que só chegou agora. #}
{% macro janela_de_carga(coluna) %}
    {%- set inicio, fim = var('carga_inicio'), var('carga_fim') -%}
    {%- if (inicio is none) != (fim is none) -%}
        {{ exceptions.raise_compiler_error("Informe carga_inicio e carga_fim juntas.") }}
    {%- endif -%}
    {%- if inicio is not none -%}
        {{ coluna }} between cast('{{ inicio }}' as date) and cast('{{ fim }}' as date)
    {%- else -%}
        {{ coluna }} not in (select distinct carga from {{ this }})
    {%- endif -%}
{% endmacro %}
