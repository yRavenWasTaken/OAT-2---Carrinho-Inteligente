from __future__ import annotations

from collections.abc import Iterable


def adicionar_produto(
    carrinho: Iterable[str] | None,
    produto: str,
    catalogo: Iterable[str],
    limite: int = 10,
) -> list[str]:
    """Adiciona um produto ao carrinho sem remover os itens existentes."""
    itens = list(carrinho or [])
    produto = str(produto).strip()
    permitidos = {str(item).strip() for item in catalogo}

    if not produto or produto not in permitidos:
        raise ValueError("Selecione um produto válido do catálogo.")
    if produto in itens:
        raise ValueError("Esse produto já está no carrinho.")
    if len(itens) >= limite:
        raise ValueError(f"O carrinho aceita no máximo {limite} produtos.")

    return [*itens, produto]


def remover_produto(carrinho: Iterable[str], produto: str) -> list[str]:
    """Remove apenas o produto informado e mantém os demais itens."""
    return [item for item in carrinho if item != produto]
