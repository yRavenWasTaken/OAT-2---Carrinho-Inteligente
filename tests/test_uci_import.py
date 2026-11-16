from types import SimpleNamespace

import pandas as pd

from src import train_model


def test_loader_usa_original_para_preservar_invoiceno(monkeypatch):
    original = pd.DataFrame(
        {
            "InvoiceNo": ["100001", "100001"],
            "StockCode": ["A", "B"],
            "Description": ["Tea", "Mug"],
            "Quantity": [1, 2],
        }
    )
    features = pd.DataFrame({"Description": ["Tea", "Mug"], "Quantity": [1, 2]})
    fake_dataset = SimpleNamespace(
        data=SimpleNamespace(original=original, features=features, ids=None, targets=None)
    )

    fake_module = SimpleNamespace(fetch_ucirepo=lambda id: fake_dataset)
    monkeypatch.setitem(__import__("sys").modules, "ucimlrepo", fake_module)

    resultado = train_model.carregar_dataset_uci()

    assert "InvoiceNo" in resultado.columns
    assert resultado.equals(original)


def test_loader_monta_original_com_ids_e_features_quando_necessario(monkeypatch):
    ids = pd.DataFrame({"InvoiceNo": ["100001", "100001"], "StockCode": ["A", "B"]})
    features = pd.DataFrame({"Description": ["Tea", "Mug"], "Quantity": [1, 2]})
    fake_dataset = SimpleNamespace(
        data=SimpleNamespace(original=None, ids=ids, features=features, targets=None)
    )
    fake_module = SimpleNamespace(fetch_ucirepo=lambda id: fake_dataset)
    monkeypatch.setitem(__import__("sys").modules, "ucimlrepo", fake_module)

    resultado = train_model.carregar_dataset_uci()

    assert list(resultado.columns) == ["InvoiceNo", "StockCode", "Description", "Quantity"]
    assert resultado["InvoiceNo"].tolist() == ["100001", "100001"]
