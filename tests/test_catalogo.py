from src.catalogo import filtrar_produtos, traduzir_produto


def test_traduz_produto_frequente_com_rotulo_em_portugues():
    assert traduzir_produto("JUMBO BAG RED RETROSPOT") == (
        "Sacola grande vermelha com estampa retrô de bolinhas"
    )


def test_traduz_expressao_generica():
    rotulo = traduzir_produto("WOODEN PHOTO FRAME WHITE")
    assert "madeira" in rotulo.lower()
    assert "porta-retrato" in rotulo.lower() or "moldura" in rotulo.lower()
    assert "branco" in rotulo.lower()


def test_busca_aceita_nome_traduzido_com_ou_sem_acento():
    produtos = [
        "JUMBO BAG RED RETROSPOT",
        "ROSES REGENCY TEACUP AND SAUCER",
        "PARTY BUNTING",
    ]
    assert filtrar_produtos(produtos, "sacola") == ["JUMBO BAG RED RETROSPOT"]
    assert filtrar_produtos(produtos, "xicara") == [
        "ROSES REGENCY TEACUP AND SAUCER"
    ]


def test_busca_tambem_aceita_descricao_original():
    produtos = ["JUMBO BAG RED RETROSPOT", "PARTY BUNTING"]
    assert filtrar_produtos(produtos, "bunting") == ["PARTY BUNTING"]


def test_consulta_vazia_retorna_catalogo_completo():
    produtos = ["JUMBO BAG RED RETROSPOT", "PARTY BUNTING"]
    assert filtrar_produtos(produtos, "") == produtos


def test_busca_encontra_talheres_e_xicaras_por_termos_em_portugues():
    produtos = [
        "CHILDRENS CUTLERY POLKADOT PINK",
        "ROSES REGENCY TEACUP AND SAUCER",
        "REGENCY TEA PLATE ROSES",
    ]

    assert filtrar_produtos(produtos, "talher") == ["CHILDRENS CUTLERY POLKADOT PINK"]
    assert filtrar_produtos(produtos, "xicara") == ["ROSES REGENCY TEACUP AND SAUCER"]
    assert filtrar_produtos(produtos, "prato") == ["REGENCY TEA PLATE ROSES"]
