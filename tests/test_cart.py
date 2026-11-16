import pytest

from src.cart import adicionar_produto, remover_produto


def test_adicionar_segundo_produto_preserva_o_primeiro():
    catalogo = ["CUP A", "CUTLERY B", "PLATE C"]

    carrinho = adicionar_produto([], "CUP A", catalogo)
    carrinho = adicionar_produto(carrinho, "CUTLERY B", catalogo)

    assert carrinho == ["CUP A", "CUTLERY B"]


def test_nao_adiciona_produto_repetido():
    with pytest.raises(ValueError, match="já está no carrinho"):
        adicionar_produto(["CUP A"], "CUP A", ["CUP A", "PLATE B"])


def test_nao_adiciona_produto_fora_do_catalogo():
    with pytest.raises(ValueError, match="produto válido"):
        adicionar_produto([], "UNKNOWN", ["CUP A"])


def test_respeita_limite_do_carrinho():
    with pytest.raises(ValueError, match="no máximo 2"):
        adicionar_produto(["CUP A", "PLATE B"], "CUTLERY C", ["CUP A", "PLATE B", "CUTLERY C"], limite=2)


def test_remover_um_item_preserva_os_demais():
    assert remover_produto(["CUP A", "CUTLERY B", "PLATE C"], "CUTLERY B") == [
        "CUP A",
        "PLATE C",
    ]
