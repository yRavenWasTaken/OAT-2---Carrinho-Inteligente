import pandas as pd

from src.association import (
    construir_indice_regras,
    filtrar_sugestoes_carrinho,
    recomendar_produtos,
)


def regras_exemplo():
    return pd.DataFrame(
        [
            {
                "antecedents": frozenset({"XICARA"}),
                "consequents": frozenset({"TALHERES"}),
                "confidence": 0.95,
                "lift": 2.5,
                "support": 0.02,
            },
            {
                "antecedents": frozenset({"TALHERES"}),
                "consequents": frozenset({"XICARA"}),
                "confidence": 0.90,
                "lift": 2.2,
                "support": 0.02,
            },
            {
                "antecedents": frozenset({"XICARA", "TALHERES"}),
                "consequents": frozenset({"GUARDANAPO"}),
                "confidence": 0.40,
                "lift": 2.0,
                "support": 0.01,
            },
            {
                "antecedents": frozenset({"XICARA"}),
                "consequents": frozenset({"PRATO"}),
                "confidence": 0.85,
                "lift": 1.8,
                "support": 0.02,
            },
        ]
    )


def test_nao_recomenda_produtos_que_ja_estao_no_carrinho():
    regras = regras_exemplo()
    indice = construir_indice_regras(regras)

    sugestoes = recomendar_produtos(
        ["XICARA", "TALHERES"], indice=indice, limite=5
    )

    nomes = [item["product"] for item in sugestoes]
    assert "XICARA" not in nomes
    assert "TALHERES" not in nomes
    assert nomes == ["GUARDANAPO", "PRATO"]


def test_prioriza_regra_que_considera_a_combinacao_do_carrinho():
    indice = construir_indice_regras(regras_exemplo())
    sugestoes = recomendar_produtos(["XICARA", "TALHERES"], indice=indice)

    assert sugestoes[0]["product"] == "GUARDANAPO"
    assert len(sugestoes[0]["antecedent"]) == 2


def test_filtro_final_remove_itens_do_carrinho_e_repetidos():
    sugestoes = [
        {"product": "XICARA", "confidence": 0.9},
        {"product": "PRATO", "confidence": 0.8},
        {"product": "PRATO", "confidence": 0.7},
        {"product": "GUARDANAPO", "confidence": 0.6},
    ]

    resultado = filtrar_sugestoes_carrinho(
        sugestoes, [" xicara "], limite=5
    )

    assert [item["product"] for item in resultado] == ["PRATO", "GUARDANAPO"]


def test_filtro_respeita_limite_de_cinco():
    sugestoes = [{"product": f"ITEM {i}"} for i in range(8)]
    resultado = filtrar_sugestoes_carrinho(sugestoes, [], limite=5)
    assert len(resultado) == 5
