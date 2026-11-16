import sys

import pandas as pd

import src.train_model as train_model


def test_arquivo_backup_original_esta_no_projeto():
    assert train_model.RAW_FILE.is_file()
    assert train_model.RAW_FILE.name == "Online Retail.xlsx"


def test_leitura_local_marca_a_origem(monkeypatch):
    dados = pd.DataFrame(
        {
            "InvoiceNo": ["10001"],
            "Description": ["TEST PRODUCT"],
            "Quantity": [1],
        }
    )
    monkeypatch.setattr(train_model.pd, "read_excel", lambda *args, **kwargs: dados.copy())

    resultado = train_model._ler_excel_local()

    assert resultado.attrs["dataset_source"] == "backup_local"
    assert list(resultado.columns) == ["InvoiceNo", "Description", "Quantity"]


def test_usa_arquivo_local_quando_ucimlrepo_nao_esta_instalado(monkeypatch):
    dados = pd.DataFrame(
        {
            "InvoiceNo": ["10001"],
            "Description": ["TEST PRODUCT"],
            "Quantity": [1],
        }
    )
    monkeypatch.setitem(sys.modules, "ucimlrepo", None)
    monkeypatch.setattr(train_model, "_ler_excel_local", lambda: dados.copy())

    resultado = train_model.carregar_dataset_uci()

    assert len(resultado) == 1
    assert resultado.loc[0, "InvoiceNo"] == "10001"
