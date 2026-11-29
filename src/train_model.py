from __future__ import annotations

import random
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SIMULATED_DIR = ROOT / "data" / "simulados"
SIMULATED_FILE = SIMULATED_DIR / "compras_simuladas.csv"
ARTIFACT_DIR = ROOT / "artifacts"
ARTIFACT_PATH = ARTIFACT_DIR / "modelo_associacao.joblib"

RANDOM_STATE = 42
MAX_PRODUCTS = 60
MIN_SUPPORT = 0.0035
MIN_CONFIDENCE = 0.20
MAX_ITEMSET_SIZE = 3
TEST_SIZE = 0.20
MODEL_VERSION = 4


def carregar_dataset_simulado() -> pd.DataFrame:
    """Carrega a base sintética em português gerada a partir do Online Retail."""
    if not SIMULATED_FILE.exists():
        raise FileNotFoundError(
            f"Dataset simulado não encontrado: {SIMULATED_FILE}. "
            "Execute primeiro: python -m scripts.gerar_dataset_simulado"
        )

    dados = pd.read_csv(SIMULATED_FILE, encoding="utf-8-sig")
    if not _tem_colunas_essenciais(dados):
        raise ValueError(
            "A base simulada precisa conter ID_Compra, Produto e Quantidade."
        )
    dados.attrs["dataset_source"] = "simulado"
    dados.attrs["dataset_name"] = "Compras simuladas baseadas no Online Retail (UCI)"
    dados.attrs["source_reference"] = "UCI Machine Learning Repository, Online Retail, DOI 10.24432/C5BW33"
    return dados


def _tem_colunas_essenciais(dados: Any) -> bool:
    if not isinstance(dados, pd.DataFrame):
        return False
    nomes = {
        str(coluna).strip().lower().replace("_", "").replace(" ", "")
        for coluna in dados.columns
    }
    tem_compra = bool({"invoiceno", "idcompra", "compraid"} & nomes)
    tem_produto = bool({"description", "produto"} & nomes)
    tem_quantidade = bool({"quantity", "quantidade"} & nomes)
    return tem_compra and tem_produto and tem_quantidade


def _normalizar_colunas(df: pd.DataFrame) -> pd.DataFrame:
    mapa = {
        str(coluna).strip().lower().replace("_", "").replace(" ", ""): coluna
        for coluna in df.columns
    }
    aliases = {
        "invoiceno": "InvoiceNo",
        "idcompra": "InvoiceNo",
        "compraid": "InvoiceNo",
        "description": "Description",
        "produto": "Description",
        "quantity": "Quantity",
        "quantidade": "Quantity",
    }
    renomear = {
        coluna_original: nome_padrao
        for chave, nome_padrao in aliases.items()
        if (coluna_original := mapa.get(chave)) is not None
    }
    return df.rename(columns=renomear)


def preparar_transacoes(
    base: pd.DataFrame | Path,
) -> tuple[list[list[str]], dict[str, int]]:
    """Limpa o CSV e transforma cada compra simulada em uma cesta.

    Remove campos ausentes e quantidades inválidas. Cada tipo de produto aparece
    no máximo uma vez por compra.
    """
    if isinstance(base, pd.DataFrame):
        df = base.copy()
    else:
        caminho = Path(base)
        if caminho.suffix.lower() == ".csv":
            df = pd.read_csv(caminho, encoding="utf-8-sig")
        else:
            raise ValueError("O treinamento atual espera o CSV simulado em português.")

    df = _normalizar_colunas(df)
    raw_rows = int(len(df))

    colunas_necessarias = {"InvoiceNo", "Description", "Quantity"}
    ausentes = colunas_necessarias - set(df.columns)
    if ausentes:
        raise ValueError(f"Colunas obrigatórias ausentes no dataset: {sorted(ausentes)}")

    df = df[["InvoiceNo", "Description", "Quantity"]].copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype("string").str.strip()
    df["Description"] = df["Description"].astype("string").str.upper().str.strip()
    df["Description"] = df["Description"].str.replace(r"\s+", " ", regex=True)
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")

    df = df.dropna(subset=["InvoiceNo", "Description", "Quantity"])
    df = df[(df["InvoiceNo"] != "") & (df["Description"] != "")]
    df = df[~df["InvoiceNo"].str.upper().str.startswith("C", na=False)]
    df = df[df["Quantity"] > 0]

    # Linhas de serviço, taxas e ajustes não representam produtos compráveis.
    termos_nao_produto = (
        r"POSTAGE|BANK CHARGES|AMAZON FEE|MANUAL|ADJUST|CRUK COMMISSION"
    )
    df = df[~df["Description"].str.contains(termos_nao_produto, na=False, regex=True)]

    if df.empty:
        raise ValueError("Nenhuma linha válida restou depois da limpeza dos dados.")

    transacoes = (
        df.groupby("InvoiceNo")["Description"]
        .agg(lambda valores: sorted(set(valores.astype(str))))
        .tolist()
    )
    transacoes = [transacao for transacao in transacoes if len(transacao) >= 2]

    if not transacoes:
        raise ValueError("Nenhuma nota fiscal contém pelo menos dois produtos válidos.")

    stats = {
        "raw_rows": raw_rows,
        "clean_rows": int(len(df)),
        "transactions_before_catalog": len(transacoes),
        "products_before_filter": int(df["Description"].nunique()),
    }
    return transacoes, stats


def separar_treino_teste(
    transacoes: list[list[str]],
) -> tuple[list[list[str]], list[list[str]]]:
    """Divide as notas fiscais aleatoriamente em treino (80%) e teste (20%)."""
    if len(transacoes) < 5:
        raise ValueError("São necessárias pelo menos cinco notas para treino e teste.")

    dados = list(transacoes)
    random.Random(RANDOM_STATE).shuffle(dados)
    ponto_corte = int(len(dados) * (1 - TEST_SIZE))
    treino = dados[:ponto_corte]
    teste = dados[ponto_corte:]
    if not treino or not teste:
        raise ValueError("Não foi possível criar conjuntos de treino e teste.")
    return treino, teste


def treinar_regras(transacoes_treino: list[list[str]]) -> pd.DataFrame:
    """Aplica Apriori e gera regras com consequente de um único produto."""
    try:
        from mlxtend.frequent_patterns import apriori, association_rules
        from mlxtend.preprocessing import TransactionEncoder
    except ImportError as exc:
        raise RuntimeError(
            "A biblioteca mlxtend não está instalada. Execute: "
            "python -m pip install -r requirements.txt"
        ) from exc

    if not transacoes_treino:
        raise ValueError("O conjunto de treinamento está vazio.")

    codificador = TransactionEncoder()
    matriz = codificador.fit(transacoes_treino).transform(transacoes_treino)
    cesta_binaria = pd.DataFrame(matriz, columns=codificador.columns_, dtype=bool)

    conjuntos_frequentes = apriori(
        cesta_binaria,
        min_support=MIN_SUPPORT,
        use_colnames=True,
        max_len=MAX_ITEMSET_SIZE,
        low_memory=True,
    )
    if conjuntos_frequentes.empty:
        raise RuntimeError(
            "O Apriori não encontrou conjuntos frequentes. Diminua MIN_SUPPORT "
            "em src/train_model.py e execute o treinamento novamente."
        )

    regras = association_rules(
        conjuntos_frequentes,
        metric="confidence",
        min_threshold=MIN_CONFIDENCE,
    )
    if regras.empty:
        raise RuntimeError(
            "Nenhuma regra atingiu a confiança mínima. Diminua MIN_CONFIDENCE "
            "em src/train_model.py."
        )

    regras = regras[
        regras["antecedents"].map(lambda conjunto: 1 <= len(conjunto) <= 2)
        & regras["consequents"].map(lambda conjunto: len(conjunto) == 1)
        & (regras["lift"] > 1.0)
    ].copy()

    if regras.empty:
        raise RuntimeError(
            "Nenhuma regra de associação positiva restou após os filtros. "
            "Tente diminuir MIN_SUPPORT ou MIN_CONFIDENCE."
        )

    regras = regras.sort_values(
        ["confidence", "lift", "support"], ascending=[False, False, False]
    ).reset_index(drop=True)
    return regras


def avaliar_hit_rate(
    transacoes_teste: list[list[str]],
    regras: pd.DataFrame,
    limite: int = 5,
) -> dict[str, float | int]:
    """Oculta um item de cada cesta de teste e verifica se ele é recomendado."""
    from src.association import construir_indice_regras, recomendar_produtos

    rng = random.Random(RANDOM_STATE + 1)
    indice_regras = construir_indice_regras(regras)
    avaliadas = 0
    acertos = 0
    cestas_com_sugestao = 0

    for transacao in transacoes_teste:
        if len(transacao) < 2:
            continue
        itens = list(transacao)
        alvo = rng.choice(itens)
        entrada = [item for item in itens if item != alvo]
        sugestoes = recomendar_produtos(entrada, limite=limite, indice=indice_regras)
        avaliadas += 1
        if sugestoes:
            cestas_com_sugestao += 1
        if any(sugestao["product"] == alvo for sugestao in sugestoes):
            acertos += 1

    return {
        "hit_rate_at_5": (acertos / avaliadas) if avaliadas else 0.0,
        "evaluation_baskets": avaliadas,
        "coverage_at_5": (cestas_com_sugestao / avaliadas) if avaliadas else 0.0,
        "hits_at_5": acertos,
    }


def treinar_e_salvar() -> dict:
    """Treina, avalia e salva o modelo para reutilização pelo site."""
    from src.association import construir_indice_regras

    base = carregar_dataset_simulado()
    transacoes, stats = preparar_transacoes(base)
    treino_bruto, teste_bruto = separar_treino_teste(transacoes)

    # O catálogo é selecionado apenas no treino para evitar vazamento do teste.
    frequencia_treino = Counter(
        produto for transacao in treino_bruto for produto in set(transacao)
    )
    produtos = [produto for produto, _ in frequencia_treino.most_common(MAX_PRODUCTS)]
    catalogo = set(produtos)

    treino = [sorted(set(transacao) & catalogo) for transacao in treino_bruto]
    teste = [sorted(set(transacao) & catalogo) for transacao in teste_bruto]
    treino = [transacao for transacao in treino if len(transacao) >= 2]
    teste = [transacao for transacao in teste if len(transacao) >= 2]

    total_transacoes_validas = len(treino) + len(teste)
    if stats["raw_rows"] < 300 or total_transacoes_validas < 300 or len(treino) < 2:
        raise ValueError(
            f"Após a preparação restaram {total_transacoes_validas} notas válidas. "
            "O projeto precisa de pelo menos 300 registros para esta validação."
        )

    stats.update(
        {
            "dataset_source": base.attrs.get("dataset_source", "simulado"),
            "dataset_name": base.attrs.get("dataset_name", "Compras simuladas"),
            "transactions": total_transacoes_validas,
            "train_transactions": len(treino),
            "test_transactions": len(teste),
            "excluded_after_catalog": stats["transactions_before_catalog"] - total_transacoes_validas,
        }
    )

    regras = treinar_regras(treino)
    metricas = avaliar_hit_rate(teste, regras, limite=5)
    indice_regras = construir_indice_regras(regras)

    pacote = {
        "model_version": MODEL_VERSION,
        "products": produtos,
        "rules": regras,
        "rule_index": indice_regras,
        "metrics": metricas,
        "stats": stats,
        "parameters": {
            "max_products": MAX_PRODUCTS,
            "min_support": MIN_SUPPORT,
            "min_confidence": MIN_CONFIDENCE,
            "max_itemset_size": MAX_ITEMSET_SIZE,
            "test_size": TEST_SIZE,
            "random_state": RANDOM_STATE,
        },
        "source": (
            "Base simulada gerada por script a partir de frequências e coocorrências "
            "agregadas do UCI Machine Learning Repository — Online Retail — DOI 10.24432/C5BW33"
        ),
    }

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pacote, ARTIFACT_PATH, compress=3)
    return pacote


def carregar_ou_treinar() -> dict:
    """Carrega o artefato existente ou treina um modelo novo."""
    if ARTIFACT_PATH.exists():
        try:
            modelo = joblib.load(ARTIFACT_PATH)
            campos = {"products", "rules", "metrics", "stats", "parameters"}
            if (
                isinstance(modelo, dict)
                and modelo.get("model_version") == MODEL_VERSION
                and campos.issubset(modelo)
            ):
                return modelo
        except Exception:
            # Artefato corrompido/incompatível: será recriado abaixo.
            pass
    return treinar_e_salvar()


if __name__ == "__main__":
    print("Treinando recomendador com a base simulada em português...")
    modelo = treinar_e_salvar()
    print(f"Modelo salvo em: {ARTIFACT_PATH}")
    print("Fonte dos dados: base simulada baseada em padrões agregados do Online Retail (UCI)")
    print(f"Linhas da base: {modelo['stats']['raw_rows']:,}".replace(",", "."))
    print(f"Notas válidas: {modelo['stats']['transactions']:,}".replace(",", "."))
    print(f"Produtos no catálogo: {len(modelo['products'])}")
    print(f"Regras: {len(modelo['rules']):,}".replace(",", "."))
    print(f"Hit Rate@5: {modelo['metrics']['hit_rate_at_5']:.1%}")
    print(f"Cobertura de carrinhos: {modelo['metrics']['coverage_at_5']:.1%}")
