import pytest

from src.train_model import avaliar_hit_rate, treinar_regras
from src.association import recomendar_produtos


def transacoes_de_teste():
    transacoes = []
    transacoes.extend([["TEA", "MUG"]] * 40)
    transacoes.extend([["TEA", "BISCUIT"]] * 10)
    transacoes.extend([["BISCUIT", "JAM"]] * 10)
    transacoes.extend([["COFFEE", "SUGAR"]] * 20)
    transacoes.extend([["SOAP", "TOWEL"]] * 20)
    return transacoes


def test_apriori_gera_regras_com_confianca_e_lift():
    pytest.importorskip("mlxtend")
    regras = treinar_regras(transacoes_de_teste())

    assert not regras.empty
    assert {"antecedents", "consequents", "confidence", "lift", "support"}.issubset(regras.columns)
    assert (regras["lift"] > 1).all()
    assert (regras["confidence"] >= 0.20).all()

    sugestoes = recomendar_produtos(["TEA"], regras=regras, limite=5)
    assert any(item["product"] == "MUG" for item in sugestoes)


def test_avaliacao_hit_rate_retorna_metricas_validas():
    pytest.importorskip("mlxtend")
    transacoes = transacoes_de_teste()
    regras = treinar_regras(transacoes)
    metricas = avaliar_hit_rate(transacoes, regras)

    assert metricas["evaluation_baskets"] == len(transacoes)
    assert 0.0 <= metricas["hit_rate_at_5"] <= 1.0
    assert 0.0 <= metricas["coverage_at_5"] <= 1.0
    assert 0 <= metricas["hits_at_5"] <= len(transacoes)
