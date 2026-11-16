from __future__ import annotations

from itertools import combinations
from typing import Any, Iterable

MAX_CART_ITEMS = 10
MAX_RECOMMENDATIONS = 5


def _normalizar_produto(produto: Any) -> str:
    return " ".join(str(produto).strip().upper().split())


def validar_carrinho(
    carrinho: Iterable[str] | None,
    catalogo: Iterable[str],
    limite: int = MAX_CART_ITEMS,
) -> list[str]:
    """Valida e normaliza os produtos selecionados no carrinho."""
    if carrinho is None or isinstance(carrinho, (str, bytes)):
        raise ValueError("Selecione pelo menos um produto do catálogo.")

    try:
        itens = [_normalizar_produto(item) for item in carrinho]
    except TypeError as exc:
        raise ValueError("O carrinho precisa ser uma lista de produtos.") from exc

    itens = [item for item in itens if item]
    itens = list(dict.fromkeys(itens))

    if not itens:
        raise ValueError("Selecione pelo menos um produto do catálogo.")
    if limite < 1:
        raise ValueError("O limite de produtos precisa ser maior que zero.")
    if len(itens) > limite:
        raise ValueError(f"Selecione no máximo {limite} produtos por carrinho.")

    permitidos = {_normalizar_produto(produto) for produto in catalogo}
    desconhecidos = sorted(set(itens) - permitidos)
    if desconhecidos:
        nomes = ", ".join(desconhecidos[:5])
        raise ValueError(f"Produto(s) fora do catálogo: {nomes}.")

    return itens


def construir_indice_regras(regras) -> dict[frozenset[str], list[dict[str, Any]]]:
    """Indexa as regras pelo conjunto de produtos que ativa cada uma."""
    indice: dict[frozenset[str], list[dict[str, Any]]] = {}
    if regras is None or getattr(regras, "empty", True):
        return indice

    colunas = {"antecedents", "consequents", "confidence", "lift", "support"}
    if not colunas.issubset(set(regras.columns)):
        raise ValueError(f"DataFrame de regras precisa conter as colunas: {sorted(colunas)}")

    for regra in regras.itertuples(index=False):
        antecedente = frozenset(_normalizar_produto(item) for item in regra.antecedents)
        consequentes = frozenset(_normalizar_produto(item) for item in regra.consequents)
        if not antecedente or len(antecedente) > 2 or len(consequentes) != 1:
            continue

        item = {
            "product": next(iter(consequentes)),
            "confidence": float(regra.confidence),
            "lift": float(regra.lift),
            "support": float(regra.support),
            "antecedent": antecedente,
        }
        indice.setdefault(antecedente, []).append(item)

    return indice


def filtrar_sugestoes_carrinho(
    sugestoes: Iterable[dict[str, Any]] | None,
    carrinho: Iterable[str],
    limite: int = MAX_RECOMMENDATIONS,
) -> list[dict[str, Any]]:
    """Remove itens já selecionados e recomendações repetidas, inclusive na tela."""
    if sugestoes is None or limite < 1:
        return []

    itens_carrinho = {_normalizar_produto(item) for item in carrinho}
    itens_carrinho.discard("")
    vistos: set[str] = set()
    resultado: list[dict[str, Any]] = []

    for sugestao in sugestoes:
        if not isinstance(sugestao, dict):
            continue
        produto = _normalizar_produto(sugestao.get("product", ""))
        if not produto or produto in itens_carrinho or produto in vistos:
            continue

        item = dict(sugestao)
        item["product"] = produto
        resultado.append(item)
        vistos.add(produto)
        if len(resultado) >= limite:
            break

    return resultado


def recomendar_produtos(
    carrinho: Iterable[str],
    regras=None,
    limite: int = MAX_RECOMMENDATIONS,
    indice: dict[frozenset[str], list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    """Recomenda produtos novos, dando prioridade às regras da combinação do carrinho."""
    if isinstance(carrinho, (str, bytes)):
        raise ValueError("O carrinho deve ser uma lista de produtos, não um texto único.")
    if limite < 1:
        return []

    itens_carrinho = {_normalizar_produto(item) for item in carrinho}
    itens_carrinho.discard("")
    if not itens_carrinho:
        return []

    if indice is None:
        if regras is None:
            raise ValueError("Informe o DataFrame de regras ou o índice de regras.")
        indice = construir_indice_regras(regras)

    # Primeiro procura regras ativadas pela combinação de dois itens; depois,
    # regras individuais. Isso torna as sugestões mais específicas ao carrinho.
    antecedentes_candidatos = [
        frozenset(par) for par in combinations(sorted(itens_carrinho), 2)
    ]
    antecedentes_candidatos.extend(frozenset({item}) for item in sorted(itens_carrinho))

    melhores: dict[str, dict[str, Any]] = {}
    for antecedente in antecedentes_candidatos:
        for regra in indice.get(antecedente, []):
            produto = _normalizar_produto(regra["product"])
            if not produto or produto in itens_carrinho:
                continue

            sugestao = {
                **regra,
                "product": produto,
                "antecedent_text": " + ".join(sorted(regra["antecedent"])),
            }
            # Regras baseadas em dois itens vêm primeiro; os demais critérios
            # ordenam por confiança, lift e suporte.
            chave_nova = (
                len(sugestao["antecedent"]),
                sugestao["confidence"],
                sugestao["lift"],
                sugestao["support"],
            )
            atual = melhores.get(produto)
            if atual is None:
                melhores[produto] = sugestao
            else:
                chave_atual = (
                    len(atual["antecedent"]),
                    atual["confidence"],
                    atual["lift"],
                    atual["support"],
                )
                if chave_nova > chave_atual:
                    melhores[produto] = sugestao

    ordenadas = sorted(
        melhores.values(),
        key=lambda item: (
            len(item["antecedent"]),
            item["confidence"],
            item["lift"],
            item["support"],
        ),
        reverse=True,
    )
    return filtrar_sugestoes_carrinho(ordenadas, itens_carrinho, limite)
