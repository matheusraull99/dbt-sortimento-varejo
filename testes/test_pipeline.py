"""Roda o dbt de verdade contra cargas pequenas e compara os resultados."""

import json
import os
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
from dbt.cli.main import dbtRunner

from gerar_dados import INICIO, gerar, gravar_carga

RAIZ = Path(__file__).parents[1]
FATO = "select dia, loja_id, produto_id, vendas, unidades, receita from fct_vendas_diarias order by all"
PRATA = "select * exclude (dia_anterior, atualizado_em) from slv_vendas where ativa order by all"


def dia(n: int) -> date:
    return INICIO + timedelta(days=n - 1)


class Armazem:
    def __init__(self, pasta: Path):
        self.pasta = pasta
        self.dados = pasta / "dados"
        self.banco = (pasta / "teste.duckdb").as_posix()

    def carga(self, n: int, linhas: list[dict]) -> None:
        gravar_carga(self.dados, dia(n), linhas)

    def dbt(self, *extra: str, variaveis: dict | None = None, falha: bool = False) -> str:
        """Roda `dbt build` neste processo. Abrir um processo por chamada deixava a suíte várias vezes mais lenta."""
        os.environ["PASTA_DADOS"] = self.dados.as_posix()
        os.environ["BANCO"] = self.banco
        comando = ["build", "--project-dir", str(RAIZ), "--profiles-dir", str(RAIZ), "--no-use-colors"]
        comando += ["--target-path", str(self.pasta / "target"), "--log-path", str(self.pasta / "logs"), *extra]
        if variaveis:
            comando += ["--vars", json.dumps(variaveis)]
        mensagens: list[str] = []
        resultado = dbtRunner(callbacks=[lambda evento: mensagens.append(evento.info.msg)]).invoke(comando)
        saida = "\n".join([*mensagens, str(resultado.exception or "")])
        assert resultado.success != falha, saida
        return saida

    def sql(self, consulta: str) -> list[tuple]:
        with duckdb.connect(self.banco) as banco:
            return banco.execute(consulta).fetchall()


@pytest.fixture
def armazem(tmp_path):
    return Armazem(tmp_path)


def venda(numero: int, n: int, **mudancas) -> dict:
    base = {
        "venda_id": f"V{numero}",
        "dia_venda": dia(n).isoformat(),
        "loja_id": "L01",
        "produto_id": "P001",
        "quantidade": "2",
        "valor_unitario": "10.00",
        "situacao": "ok",
    }
    return base | mudancas


def test_carga_em_partes_da_o_mesmo_resultado_da_carga_completa(armazem):
    cargas = list(gerar(12, vendas_por_dia=300).values())
    for fim in (4, 5, 9, 12):
        for n in range(1, fim + 1):
            armazem.carga(n, cargas[n - 1])
        armazem.dbt()
    incremental = armazem.sql(FATO), armazem.sql(PRATA)
    armazem.dbt("--full-refresh")
    assert incremental == (armazem.sql(FATO), armazem.sql(PRATA))
    assert len(incremental[0]) > 1000


def test_rodar_de_novo_sem_carga_nova_nao_muda_nada(armazem):
    armazem.carga(1, [venda(1, 1), venda(2, 1)])
    armazem.dbt()
    antes = armazem.sql("select * from fct_vendas_diarias order by all")
    armazem.dbt()
    assert armazem.sql("select * from fct_vendas_diarias order by all") == antes
    assert armazem.sql("select count(*) from int_dias_afetados") == [(0,)]


def test_duas_versoes_da_mesma_venda_na_mesma_janela_viram_uma(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.dbt()
    armazem.carga(2, [venda(1, 1, quantidade="3")])
    armazem.carga(3, [venda(1, 1, quantidade="4")])
    armazem.dbt()
    assert armazem.sql("select venda_id, quantidade from slv_vendas") == [("V1", 4)]


def test_venda_atrasada_recalcula_so_o_dia_dela(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.carga(2, [venda(2, 2)])
    armazem.dbt()
    armazem.carga(3, [venda(3, 1)])
    armazem.dbt()
    assert armazem.sql("select dia from int_dias_afetados") == [(dia(1),)]
    assert armazem.sql("select dia, vendas from fct_vendas_diarias order by dia") == [(dia(1), 2), (dia(2), 1)]


def test_venda_que_muda_de_dia_sai_do_dia_antigo(armazem):
    armazem.carga(2, [venda(1, 2)])
    armazem.dbt()
    armazem.carga(3, [venda(1, 1)])
    armazem.dbt()
    assert armazem.sql("select dia, vendas from fct_vendas_diarias") == [(dia(1), 1)]


def test_arquivo_antigo_que_so_chegou_agora_nao_desfaz_a_correcao(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.carga(3, [venda(1, 1, quantidade="5")])
    saida = armazem.dbt()
    assert "WARN" in saida
    assert armazem.sql("select carga from mon_cargas where estado = 'ausente'") == [(dia(2),)]

    armazem.carga(2, [venda(1, 1, quantidade="9"), venda(2, 2)])
    armazem.dbt()
    assert armazem.sql("select venda_id, quantidade from slv_vendas order by 1") == [("V1", 5), ("V2", 2)]


def test_arquivo_corrigido_no_lugar_so_entra_com_backfill(armazem):
    armazem.carga(1, [venda(1, 1), venda(2, 1)])
    armazem.carga(2, [venda(3, 2)])
    armazem.dbt()
    # O sistema de origem regrava a carga 1: V1 muda e V2 não existe mais.
    armazem.carga(1, [venda(1, 1, quantidade="7")])
    armazem.dbt()
    assert armazem.sql("select sum(unidades) from fct_vendas_diarias where dia = '2026-01-01'") == [(4,)]

    intervalo = {"carga_inicio": dia(1).isoformat(), "carga_fim": dia(1).isoformat()}
    armazem.dbt(variaveis=intervalo)
    assert armazem.sql("select venda_id, ativa from slv_vendas order by 1") == [
        ("V1", True),
        ("V2", False),
        ("V3", True),
    ]
    primeira = armazem.sql(FATO)
    assert [linha[4] for linha in primeira] == [7, 2]

    armazem.dbt(variaveis=intervalo)
    assert armazem.sql(FATO) == primeira


def test_backfill_que_esvazia_um_dia_nao_deixa_linha_velha(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.carga(2, [venda(2, 2)])
    armazem.dbt()
    armazem.carga(1, [])
    armazem.dbt(variaveis={"carga_inicio": "2026-01-01", "carga_fim": "2026-01-01"})
    assert armazem.sql("select dia from fct_vendas_diarias") == [(dia(2),)]


def test_linha_ruim_e_rejeitada_com_motivo_e_nao_apaga_a_boa(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.carga(
        2,
        [
            venda(1, 1, quantidade="-1"),
            venda(2, 2, produto_id="P999"),
            venda(3, 2, dia_venda="31/02/2026"),
            venda(4, 5),
        ],
    )
    armazem.dbt()
    motivos = armazem.sql(
        "select motivo_rejeicao from brz_vendas_conferidas where motivo_rejeicao is not null order by 1"
    )
    assert [m for (m,) in motivos] == ["dia inválido", "produto desconhecido", "quantidade inválida", "venda no futuro"]
    assert armazem.sql("select venda_id, quantidade from slv_vendas") == [("V1", 2)]


def test_encontra_os_buracos_plantados(armazem):
    for n, linhas in enumerate(gerar(28).values(), start=1):
        armazem.carga(n, linhas)
    armazem.dbt()
    achados = set(armazem.sql("select loja_id, produto_id from mart_buracos_sortimento"))
    assert {("L04", f"P00{i}") for i in range(1, 6)} <= achados


def test_backfill_com_uma_ponta_so_e_recusado(armazem):
    armazem.carga(1, [venda(1, 1)])
    armazem.dbt()
    saida = armazem.dbt(variaveis={"carga_inicio": "2026-01-01"}, falha=True)
    assert "carga_inicio e carga_fim juntas" in saida
