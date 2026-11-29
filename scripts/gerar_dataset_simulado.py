from __future__ import annotations

"""Gera compras sintéticas em português a partir de padrões agregados do Online Retail.

O script lê o Excel original, agrupa variações comerciais em tipos genéricos,
mede frequências e coocorrências entre tipos de produto e cria novas cestas.
Nenhuma nota fiscal, cliente ou cesta original é copiada para o arquivo final.
"""

import csv
import random
import re
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[1]
SOURCE_XLSX = ROOT / "data" / "raw" / "Online Retail.xlsx"
OUTPUT_CSV = ROOT / "data" / "simulados" / "compras_simuladas.csv"
CATALOG_CSV = ROOT / "data" / "simulados" / "catalogo_simulado.csv"
METADATA_JSON = ROOT / "data" / "simulados" / "metadados_simulacao.json"

SEED = 42
NUM_ORDERS = 6000
NOISE_RATE = 0.15
MIN_SOURCE_OCCURRENCES = 60
MIN_ITEMS_PER_ORDER = 2
MAX_ITEMS_PER_ORDER = 6

# Cada família representa um único tipo genérico. Cores, estampas, coleções,
# tamanhos comerciais e nomes de linhas não são levados para o catálogo final.
PRODUCT_RULES: list[tuple[str, str, tuple[str, ...]]] = [
    ("Acessórios", "Sacola reutilizável", ("JUMBO BAG", "SHOPPER BAG", "CHARLOTTE BAG", "RECYCLING BAG", "STORAGE BAG")),
    ("Acessórios", "Lancheira", ("LUNCH BAG", "LUNCH BOX")),
    ("Presentes", "Sacola para presente", ("GIFT BAG", "PARTY BAG")),
    ("Decoração", "Suporte para vela", ("T LIGHT HOLDER", "TEALIGHT HOLDER", "CANDLE HOLDER")),
    ("Decoração", "Vela aromática", ("CANDLE",)),
    ("Cozinha", "Xícara", ("TEACUP", "TEA CUP", "CUP AND SAUCER", "COFFEE CUP")),
    ("Cozinha", "Caneca", ("MUG",)),
    ("Cozinha", "Bule", ("TEAPOT", "TEA POT")),
    ("Cozinha", "Jarra", ("MILK JUG", "JUG")),
    ("Cozinha", "Conjunto para chá", ("TEA SET",)),
    ("Cozinha", "Prato", ("PLATE",)),
    ("Cozinha", "Tigela", ("BOWL",)),
    ("Cozinha", "Talheres", ("CUTLERY", "SPOON", "FORK")),
    ("Cozinha", "Bandeja", ("TRAY",)),
    ("Confeitaria", "Suporte para bolo", ("CAKESTAND", "CAKE STAND")),
    ("Confeitaria", "Forminhas para cupcake", ("CAKE CASE", "BAKING CASE", "MUFFIN CASE")),
    ("Confeitaria", "Cortador de biscoito", ("COOKIE CUTTER",)),
    ("Confeitaria", "Forma para gelatina", ("JELLY MOULD", "JELLY MOLD")),
    ("Confeitaria", "Lata para confeitaria", ("CAKE TIN",)),
    ("Cozinha", "Kit para geleia", ("JAM MAKING SET",)),
    ("Cozinha", "Lata para temperos", ("SPICE TIN",)),
    ("Mesa posta", "Guardanapo", ("NAPKIN",)),
    ("Festas", "Bandeirolas decorativas", ("BUNTING",)),
    ("Festas", "Corrente decorativa de papel", ("PAPER CHAIN",)),
    ("Decoração", "Enfeite decorativo", ("ORNAMENT", "HANGING DECORATION", "HEART DECORATION", "CHRISTMAS DECORATION")),
    ("Decoração", "Porta-retrato", ("PICTURE FRAME", "PHOTO FRAME")),
    ("Casa", "Capacho", ("DOORMAT",)),
    ("Casa", "Despertador", ("ALARM CLOCK",)),
    ("Conforto", "Bolsa de água quente", ("HOT WATER BOTTLE",)),
    ("Conforto", "Aquecedor de mãos", ("HAND WARMER",)),
    ("Organização", "Caixa para receitas", ("RECIPE BOX",)),
    ("Organização", "Caixa organizadora", ("STORAGE BOX", "WOODEN BOX")),
    ("Organização", "Porta-objetos", ("TRINKET BOX", "TRINKET POT")),
    ("Organização", "Pote organizador", ("GLASS JAR", "STORAGE JAR")),
    ("Cozinha", "Balança de cozinha", ("KITCHEN SCALES",)),
    ("Decoração", "Placa decorativa", ("METAL SIGN",)),
    ("Jardinagem", "Acessório de jardinagem", ("GARDENERS", "GARDENING", "KNEELING PAD", "TROWEL")),
    ("Cuidados", "Kit de curativos", ("PLASTERS",)),
    ("Lazer", "Jogo de cartas", ("CARD GAME", "SNAP CARDS")),
    ("Lazer", "Jogo de dominó", ("DOMINO",)),
    ("Lazer", "Quebra-cabeça", ("JIGSAW",)),
    ("Lazer", "Brinquedo", ("TOY", "GLIDER")),
    ("Artesanato", "Kit de artesanato", ("FELTCRAFT", "CHRISTMAS CRAFT", "CRAFT KIT", "PAINT SET")),
    ("Casa", "Peso de porta", ("DOORSTOP",)),
    ("Casa", "Almofada decorativa", ("CUSHION",)),
    ("Banho", "Toalha", ("FLANNEL", "TOWEL")),
    ("Acessórios", "Guarda-chuva", ("UMBRELLA", "PARASOL")),
    ("Iluminação", "Luminária", ("NIGHT LIGHT", "LED LIGHT", "LIGHT STRING", "LIGHTS STRING")),
    ("Cozinha", "Garrafa", ("BOTTLE",)),
    ("Decoração", "Espelho decorativo", ("MIRROR",)),
    ("Casa", "Lousa decorativa", ("CHALKBOARD",)),
    ("Organização", "Acessório organizador", ("CLOTHES PEG", "PEG BAG", "HANGER", "HOOK")),
    ("Festas", "Porta-pipoca", ("POPCORN HOLDER",)),
    ("Mesa posta", "Porta-copos", ("COASTER",)),
]


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _column_index(cell_reference: str) -> int:
    letters = re.match(r"[A-Z]+", cell_reference or "")
    if not letters:
        return -1
    value = 0
    for char in letters.group(0):
        value = value * 26 + ord(char) - 64
    return value - 1


def _load_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    strings_path = "xl/sharedStrings.xml"
    if strings_path not in archive.namelist():
        return []

    values: list[str] = []
    with archive.open(strings_path) as stream:
        for _, element in ET.iterparse(stream, events=("end",)):
            if _local_name(element.tag) == "si":
                values.append(
                    "".join(
                        child.text or ""
                        for child in element.iter()
                        if _local_name(child.tag) == "t"
                    )
                )
                element.clear()
    return values


def _read_cell(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        return "".join(
            child.text or ""
            for child in cell.iter()
            if _local_name(child.tag) == "t"
        )
    value = next((child.text for child in cell if _local_name(child.tag) == "v"), None)
    if value is None:
        return ""
    if cell_type == "s":
        try:
            return shared_strings[int(value)]
        except (ValueError, IndexError):
            return ""
    return value


def iter_source_rows(path: Path) -> Iterator[tuple[str, str, float]]:
    """Lê somente InvoiceNo, Description e Quantity do Excel original."""
    if not path.exists():
        raise FileNotFoundError(
            f"Arquivo original não encontrado: {path}\n"
            "Coloque o Online Retail.xlsx em data/raw/ e execute novamente."
        )

    with zipfile.ZipFile(path) as archive:
        shared_strings = _load_shared_strings(archive)
        sheet_path = "xl/worksheets/sheet1.xml"
        if sheet_path not in archive.namelist():
            raise ValueError("Não foi encontrada a primeira planilha do arquivo Excel.")

        header_map: dict[int, str] = {}
        with archive.open(sheet_path) as stream:
            for _, row in ET.iterparse(stream, events=("end",)):
                if _local_name(row.tag) != "row":
                    continue
                cells: dict[int, str] = {}
                for cell in row:
                    if _local_name(cell.tag) != "c":
                        continue
                    col_idx = _column_index(cell.attrib.get("r", ""))
                    if col_idx >= 0:
                        cells[col_idx] = _read_cell(cell, shared_strings)

                if not header_map:
                    expected = {"InvoiceNo", "Description", "Quantity"}
                    header_map = {
                        index: value.strip()
                        for index, value in cells.items()
                        if value.strip() in expected
                    }
                    if not expected.issubset(set(header_map.values())):
                        raise ValueError(
                            "O Excel precisa conter InvoiceNo, Description e Quantity."
                        )
                else:
                    values = {name: cells.get(index, "") for index, name in header_map.items()}
                    invoice = str(values.get("InvoiceNo", "")).strip()
                    description = str(values.get("Description", "")).strip()
                    try:
                        quantity = float(values.get("Quantity", ""))
                    except (TypeError, ValueError):
                        quantity = 0.0
                    if invoice and description and quantity > 0 and not invoice.upper().startswith("C"):
                        yield invoice, description, quantity
                row.clear()


def map_product(description: str) -> tuple[str, str] | None:
    """Converte uma descrição comercial em um tipo genérico sem marca/cor."""
    text = re.sub(r"\s+", " ", str(description)).upper().strip()
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    text = re.sub(r"\s+", " ", text)
    for category, product, patterns in PRODUCT_RULES:
        if any(pattern in text for pattern in patterns):
            return product, category
    return None


def build_source_baskets(path: Path) -> tuple[list[set[str]], Counter, dict[str, str], Counter]:
    baskets: dict[str, set[str]] = defaultdict(set)
    product_categories: dict[str, str] = {}
    source_quantity: Counter = Counter()
    source_lines = 0

    for invoice, description, quantity in iter_source_rows(path):
        source_lines += 1
        mapped = map_product(description)
        if mapped is None:
            continue
        product, category = mapped
        baskets[invoice].add(product)
        product_categories[product] = category
        source_quantity[product] += max(1, int(round(quantity)))

    source_baskets = [basket for basket in baskets.values() if len(basket) >= MIN_ITEMS_PER_ORDER]
    if not source_baskets:
        raise ValueError("Não foi possível formar carrinhos com os produtos mapeados.")

    product_frequency: Counter = Counter()
    for basket in source_baskets:
        product_frequency.update(basket)

    # Remove produtos muito raros para reduzir ruído e manter o catálogo consistente.
    eligible = {
        product
        for product, count in product_frequency.items()
        if count >= MIN_SOURCE_OCCURRENCES
    }
    source_baskets = [basket & eligible for basket in source_baskets]
    source_baskets = [basket for basket in source_baskets if len(basket) >= MIN_ITEMS_PER_ORDER]

    product_frequency = Counter()
    for basket in source_baskets:
        product_frequency.update(basket)

    # A quantidade é usada apenas para produzir valores plausíveis no CSV.
    return source_baskets, product_frequency, product_categories, source_quantity


def _weighted_choice(rng: random.Random, candidates: list[str], weights: list[float]) -> str:
    total = sum(weights)
    if not candidates or total <= 0:
        return rng.choice(candidates)
    return rng.choices(candidates, weights=weights, k=1)[0]


def generate_synthetic_baskets(
    source_baskets: list[set[str]],
    product_frequency: Counter,
    orders: int = NUM_ORDERS,
    seed: int = SEED,
) -> list[list[str]]:
    """Cria novas compras a partir de subcombinações e coocorrências originais.

    O script sorteia um carrinho de referência, seleciona uma parte dos seus
    produtos e completa o carrinho com itens associados quando necessário.
    Há 15% de chance de uma inclusão usar a popularidade geral (ruído). Se a
    combinação final coincidir com uma cesta inteira original, um item é
    substituído por outro associado para não copiar aquela compra.
    """
    rng = random.Random(seed)
    products = sorted(product_frequency)
    total_source_orders = len(source_baskets)

    pair_counts: Counter = Counter()
    for basket in source_baskets:
        items = sorted(basket)
        for i, first in enumerate(items):
            for second in items[i + 1 :]:
                pair_counts[(first, second)] += 1
                pair_counts[(second, first)] += 1

    size_counts = Counter(
        min(MAX_ITEMS_PER_ORDER, max(MIN_ITEMS_PER_ORDER, len(basket)))
        for basket in source_baskets
    )
    size_values = sorted(size_counts)
    size_weights = [size_counts[value] for value in size_values]
    global_weights = [product_frequency[product] ** 0.75 for product in products]
    frequency_lookup = dict(product_frequency)
    original_signatures = {frozenset(basket) for basket in source_baskets}

    generated: list[list[str]] = []
    for _ in range(orders):
        target_size = rng.choices(size_values, weights=size_weights, k=1)[0]
        reference_basket = sorted(rng.choice(source_baskets))

        # A compra nova começa com uma subcombinação de uma cesta observada.
        if len(reference_basket) >= target_size:
            selected = rng.sample(reference_basket, target_size)
        else:
            selected = list(reference_basket)

        while len(selected) < target_size:
            candidates = [product for product in products if product not in selected]
            if not candidates:
                break

            if rng.random() < NOISE_RATE:
                # Ruído controlado: escolha pela popularidade global, sem exigir
                # associação direta com os itens que já foram escolhidos.
                weights = [frequency_lookup[p] ** 0.75 for p in candidates]
            else:
                weights = []
                for candidate in candidates:
                    conditionals = [
                        pair_counts[(chosen, candidate)] / max(1, frequency_lookup[chosen])
                        for chosen in selected
                    ]
                    association_strength = max(conditionals, default=0.0)
                    popularity = frequency_lookup[candidate] / max(1, total_source_orders)
                    weight = (association_strength + 0.015 * popularity) ** 1.35
                    weights.append(max(weight, 1e-10))

            selected.append(_weighted_choice(rng, candidates, weights))

        # Impede que uma cesta completa do arquivo original seja copiada sem
        # alteração. A substituição continua guiada pelas coocorrências.
        if frozenset(selected) in original_signatures:
            index_to_replace = rng.randrange(len(selected))
            anchors = [item for index, item in enumerate(selected) if index != index_to_replace]
            candidates = [product for product in products if product not in selected]
            weights = []
            for candidate in candidates:
                association_strength = max(
                    (pair_counts[(anchor, candidate)] / max(1, frequency_lookup[anchor]) for anchor in anchors),
                    default=0.0,
                )
                weights.append(max(association_strength ** 1.35, 1e-10))
            selected[index_to_replace] = _weighted_choice(rng, candidates, weights)

        generated.append(sorted(set(selected)))

    return generated


def write_outputs(
    baskets: list[list[str]],
    categories: dict[str, str],
    output_csv: Path = OUTPUT_CSV,
    catalog_csv: Path = CATALOG_CSV,
) -> tuple[int, int]:
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    catalog_csv.parent.mkdir(parents=True, exist_ok=True)

    row_count = 0
    quantity_rng = random.Random(SEED + 10_000)
    with output_csv.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream, delimiter=",")
        writer.writerow(["ID_Compra", "Produto", "Quantidade", "Categoria"])
        for order_number, basket in enumerate(baskets, start=1):
            invoice = f"SIM{order_number:06d}"
            for product in basket:
                quantity = quantity_rng.choices(
                    [1, 2, 3, 4], weights=[0.68, 0.20, 0.08, 0.04], k=1
                )[0]
                writer.writerow([invoice, product, quantity, categories[product]])
                row_count += 1

    unique_products = sorted({product for basket in baskets for product in basket})
    with catalog_csv.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream, delimiter=",")
        writer.writerow(["Produto", "Categoria"])
        for product in unique_products:
            writer.writerow([product, categories[product]])

    metadata = {
        "tipo_de_dados": "simulado",
        "fonte_de_referencia": "UCI Machine Learning Repository - Online Retail",
        "doi": "10.24432/C5BW33",
        "seed": SEED,
        "compras_simuladas": len(baskets),
        "linhas_de_produtos": row_count,
        "tipos_de_produtos": len(unique_products),
        "itens_por_compra": [MIN_ITEMS_PER_ORDER, MAX_ITEMS_PER_ORDER],
        "quantidade_por_item": {"minimo": 1, "maximo": 4, "probabilidades": {"1": 0.68, "2": 0.20, "3": 0.08, "4": 0.04}},
        "ruido_controlado": NOISE_RATE,
        "minimo_de_ocorrencias_no_original": MIN_SOURCE_OCCURRENCES,
        "observacao": "As compras são novas combinações sintéticas; IDs, clientes e cestas originais não são copiados."
    }
    METADATA_JSON.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    return row_count, len(unique_products)


def validate_outputs(path: Path = OUTPUT_CSV) -> dict[str, int]:
    orders: dict[str, set[str]] = defaultdict(set)
    products: set[str] = set()
    rows = 0
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"ID_Compra", "Produto", "Quantidade", "Categoria"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("O CSV gerado não contém todas as colunas obrigatórias.")
        for row in reader:
            invoice = row["ID_Compra"].strip()
            product = row["Produto"].strip()
            quantity = int(row["Quantidade"])
            if not invoice or not product or quantity <= 0:
                raise ValueError("Foi encontrado um registro inválido no CSV simulado.")
            if product in orders[invoice]:
                raise ValueError(f"Produto repetido na mesma compra: {invoice} / {product}")
            orders[invoice].add(product)
            products.add(product)
            rows += 1

    if rows < 300:
        raise ValueError(f"O dataset possui apenas {rows} linhas; são necessárias pelo menos 300.")
    if len(orders) < 300:
        raise ValueError("O dataset precisa conter pelo menos 300 compras simuladas.")
    if len(products) < 10:
        raise ValueError("O catálogo simulado ficou pequeno demais para o recomendador.")
    if any(re.search(r"\b(RED|BLUE|GREEN|PINK|WHITE|BLACK|YELLOW|SUKI|SPACEBOY|REGENCY|RETROSPOT)\b", p, re.I) for p in products):
        raise ValueError("O catálogo ainda contém cores, marcas ou nomes de linhas comerciais.")

    return {"rows": rows, "orders": len(orders), "products": len(products)}


def main() -> None:
    print("Lendo o Online Retail original e extraindo padrões agregados...")
    source_baskets, product_frequency, product_categories, _ = build_source_baskets(SOURCE_XLSX)
    print(f"Carrinhos de origem com pelo menos dois tipos genéricos: {len(source_baskets):,}".replace(",", "."))
    print(f"Tipos de produto elegíveis: {len(product_frequency)}")

    generated = generate_synthetic_baskets(source_baskets, product_frequency)
    rows, product_count = write_outputs(generated, product_categories)
    stats = validate_outputs()

    print("\nDataset simulado gerado com sucesso.")
    print(f"Compras simuladas: {stats['orders']:,}".replace(",", "."))
    print(f"Linhas de produtos: {stats['rows']:,}".replace(",", "."))
    print(f"Tipos padronizados: {stats['products']}")
    print(f"Ruído controlado: {NOISE_RATE:.0%}")
    print(f"Arquivo principal: {OUTPUT_CSV}")
    print(f"Catálogo: {CATALOG_CSV}")
    print(f"Metadados: {METADATA_JSON}")
    print("Cada compra possui tipos de produtos únicos, sem variantes de cor ou nomes comerciais.")


if __name__ == "__main__":
    main()
