import pandas as pd

from src.train_model import preparar_transacoes


def test_limpeza_remove_cancelamentos_e_notas_com_um_so_produto(tmp_path):
    linhas = []
    for numero in range(310):
        linhas.append({"InvoiceNo": str(100000 + numero), "Description": "PRODUCT A", "Quantity": 1})
        linhas.append({"InvoiceNo": str(100000 + numero), "Description": "PRODUCT B", "Quantity": 2})

    linhas.extend(
        [
            {"InvoiceNo": "C100001", "Description": "PRODUCT A", "Quantity": -1},
            {"InvoiceNo": "100999", "Description": "PRODUCT A", "Quantity": 1},
            {"InvoiceNo": "101000", "Description": None, "Quantity": 1},
        ]
    )
    arquivo = tmp_path / "base_teste.xlsx"
    pd.DataFrame(linhas).to_excel(arquivo, index=False)

    transacoes, stats = preparar_transacoes(arquivo)

    assert len(transacoes) == 310
    assert all(set(cesta) == {"PRODUCT A", "PRODUCT B"} for cesta in transacoes)
    assert stats["raw_rows"] == len(linhas)
    assert stats["transactions_before_catalog"] == 310


def test_prepara_dataframe_com_colunas_de_id_da_uci():
    base = pd.DataFrame(
        [
            {"InvoiceNo": "500001", "StockCode": "10001", "Description": "Tea", "Quantity": 1},
            {"InvoiceNo": "500001", "StockCode": "10002", "Description": "Mug", "Quantity": 2},
            {"InvoiceNo": "500002", "StockCode": "10001", "Description": "Tea", "Quantity": 1},
            {"InvoiceNo": "500002", "StockCode": "10003", "Description": "Biscuit", "Quantity": 1},
        ]
    )

    transacoes, stats = preparar_transacoes(base)

    assert transacoes == [["MUG", "TEA"], ["BISCUIT", "TEA"]]
    assert stats["raw_rows"] == 4
    assert stats["transactions_before_catalog"] == 2
