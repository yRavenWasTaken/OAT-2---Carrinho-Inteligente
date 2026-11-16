from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib

from src.association import construir_indice_regras, recomendar_produtos
from src.catalogo import traduzir_produto
from src.train_model import ARTIFACT_PATH


def main() -> None:
    if not ARTIFACT_PATH.exists():
        raise SystemExit(
            "Modelo ainda não existe. Execute primeiro: python -m src.train_model"
        )

    modelo = joblib.load(ARTIFACT_PATH)
    # Recria o índice com a lógica atual, mesmo em modelos salvos anteriormente.
    indice = construir_indice_regras(modelo["rules"])
    if not indice:
        raise SystemExit("O modelo não contém regras para gerar exemplos.")

    antecedentes = sorted(
        indice.items(),
        key=lambda par: (
            len(par[0]),
            max((regra["confidence"], regra["lift"], regra["support"]) for regra in par[1]),
        ),
        reverse=True,
    )

    exibidos = 0
    vistos: set[tuple[str, ...]] = set()
    print("\n=== Carrinhos para testar no site ===")
    for antecedente, _regras in antecedentes:
        carrinho = tuple(sorted(antecedente))
        if carrinho in vistos:
            continue
        vistos.add(carrinho)
        sugestoes = recomendar_produtos(carrinho, limite=5, indice=indice)
        if not sugestoes:
            continue

        exibidos += 1
        nomes_carrinho = " + ".join(traduzir_produto(item) for item in carrinho)
        print(f"\nExemplo {exibidos} | Carrinho: {nomes_carrinho}")
        for posicao, item in enumerate(sugestoes, start=1):
            print(
                f"  {posicao}. {traduzir_produto(item['product'])} | "
                f"Confiança: {item['confidence']:.1%} | Lift: {item['lift']:.2f}x"
            )
        if exibidos == 5:
            break

    if exibidos == 0:
        print("Nenhum exemplo gerou sugestões com os filtros atuais.")
    else:
        print("\nOs nomes acima aparecem em português na busca do site.")


if __name__ == "__main__":
    main()
