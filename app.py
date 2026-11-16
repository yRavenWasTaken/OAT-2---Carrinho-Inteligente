from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.association import (  # noqa: E402
    MAX_CART_ITEMS,
    construir_indice_regras,
    filtrar_sugestoes_carrinho,
    recomendar_produtos,
    validar_carrinho,
)
from src.cart import adicionar_produto, remover_produto  # noqa: E402
from src.catalogo import filtrar_produtos, traduzir_produto  # noqa: E402
from src.train_model import carregar_ou_treinar  # noqa: E402

st.set_page_config(
    page_title="Carrinho Inteligente",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .main .block-container {
        max-width: 880px;
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
      }
      .page-subtitle {
        color: #655D6E;
        font-size: .98rem;
        margin-top: -.45rem;
        margin-bottom: 1.2rem;
      }
      div[data-testid="stMetric"] label { color: #675D70; }
      div[data-testid="stMetricValue"] { color: #3F2D55; }
      .stTabs [data-baseweb="tab-list"] { gap: 1rem; }
      .stTabs [data-baseweb="tab"] { padding: .35rem .2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Carrinho inteligente")
st.markdown(
    '<p class="page-subtitle">Adicione produtos ao carrinho e descubra o que costuma ser comprado junto.</p>',
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner=False)
def obter_modelo():
    return carregar_ou_treinar()


try:
    with st.spinner("Carregando o recomendador..."):
        modelo = obter_modelo()
        # Sempre reconstrói o índice a partir das regras atuais para não usar
        # um índice antigo guardado dentro de um modelo anterior.
        modelo["rule_index"] = construir_indice_regras(modelo["rules"])
except Exception as exc:
    st.error("Não foi possível carregar o recomendador.")
    st.write(
        "Confira se as bibliotecas foram instaladas e se o arquivo de segurança "
        "Online Retail.xlsx está na pasta data/raw/."
    )
    st.code(str(exc))
    st.stop()

produtos = modelo["products"]
regras = modelo["rules"]
metricas = modelo["metrics"]

# Mantém o carrinho independente do campo de busca e da lista de resultados.
if "carrinho_produtos" not in st.session_state:
    antigos = st.session_state.pop("itens_carrinho", [])
    if isinstance(antigos, list):
        antigos = [item for item in antigos if item in produtos][:MAX_CART_ITEMS]
    else:
        antigos = []
    st.session_state["carrinho_produtos"] = antigos

if "sugestoes_atuais" not in st.session_state:
    st.session_state["sugestoes_atuais"] = None

aba_carrinho, aba_como_funciona = st.tabs(["Carrinho", "Como funciona"])

with aba_carrinho:
    st.subheader("Adicionar produtos")
    st.write(
        "Pesquise um produto, escolha um resultado e clique em **Adicionar ao carrinho**. "
        "Depois, repita a busca para incluir outros itens."
    )

    busca = st.text_input(
        "Buscar produto",
        placeholder="Ex.: xícara, talher, prato, vela...",
        key="busca_catalogo",
    )

    carrinho = st.session_state["carrinho_produtos"]

    if not busca.strip():
        st.info("Digite o nome de um produto para ver as opções disponíveis.")
    else:
        encontrados = filtrar_produtos(produtos, busca)
        disponiveis = [produto for produto in encontrados if produto not in carrinho]

        if not encontrados:
            st.warning("Nenhum produto encontrado. Tente outro termo.")
        elif not disponiveis:
            st.info("Você já adicionou ao carrinho todos os produtos encontrados nesta busca.")
        else:
            with st.form("form_adicionar_produto", clear_on_submit=True):
                produto_escolhido = st.selectbox(
                    "Produtos encontrados",
                    options=disponiveis,
                    format_func=traduzir_produto,
                    help="Escolha um produto por vez. Você pode repetir a busca quantas vezes quiser.",
                )
                adicionar = st.form_submit_button(
                    "Adicionar ao carrinho", type="primary", use_container_width=True
                )

            if adicionar:
                try:
                    st.session_state["carrinho_produtos"] = adicionar_produto(
                        st.session_state["carrinho_produtos"],
                        produto_escolhido,
                        produtos,
                        limite=MAX_CART_ITEMS,
                    )
                    st.session_state["sugestoes_atuais"] = None
                    st.success(f"{traduzir_produto(produto_escolhido)} adicionado ao carrinho.")
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))

    st.divider()
    carrinho = st.session_state["carrinho_produtos"]
    st.subheader(f"Seu carrinho ({len(carrinho)}/{MAX_CART_ITEMS})")

    if carrinho:
        for indice, produto in enumerate(list(carrinho)):
            col_nome, col_remover = st.columns([5, 1])
            with col_nome:
                st.write(traduzir_produto(produto))
            with col_remover:
                if st.button("Remover", key=f"remover_produto_{indice}"):
                    st.session_state["carrinho_produtos"] = remover_produto(
                        st.session_state["carrinho_produtos"], produto
                    )
                    st.session_state["sugestoes_atuais"] = None
                    st.rerun()

        col_sugerir, col_limpar = st.columns([3, 1])
        with col_sugerir:
            buscar_sugestoes = st.button(
                "Encontrar sugestões",
                type="primary",
                use_container_width=True,
            )
        with col_limpar:
            limpar = st.button("Limpar", use_container_width=True)

        if limpar:
            st.session_state["carrinho_produtos"] = []
            st.session_state["sugestoes_atuais"] = None
            st.rerun()

        if buscar_sugestoes:
            try:
                carrinho_validado = validar_carrinho(carrinho, produtos)
                resultado = recomendar_produtos(
                    carrinho_validado,
                    limite=5,
                    indice=modelo["rule_index"],
                )
                st.session_state["sugestoes_atuais"] = filtrar_sugestoes_carrinho(
                    resultado, carrinho_validado, limite=5
                )
            except ValueError as exc:
                st.warning(str(exc))
    else:
        st.caption("Os produtos que você adicionar aparecerão aqui.")

    sugestoes_salvas = st.session_state.get("sugestoes_atuais")
    sugestoes = (
        filtrar_sugestoes_carrinho(
            sugestoes_salvas,
            st.session_state["carrinho_produtos"],
            limite=5,
        )
        if sugestoes_salvas is not None
        else None
    )
    if sugestoes is not None:
        st.divider()
        st.subheader("Sugestões para este carrinho")
        if sugestoes:
            st.caption(
                "As sugestões são produtos adicionais. A indicação 'Baseado em' mostra "
                "quais itens do carrinho ativaram cada regra."
            )
            for posicao, sugestao in enumerate(sugestoes, start=1):
                col_produto, col_conf, col_lift = st.columns([5, 1.35, 1.1])
                with col_produto:
                    st.markdown(f"**{posicao}. {traduzir_produto(sugestao['product'])}**")
                    antecedente = " + ".join(
                        traduzir_produto(item)
                        for item in sugestao["antecedent_text"].split(" + ")
                    )
                    st.caption(f"Baseado em: {antecedente}")
                with col_conf:
                    st.metric("Confiança", f"{sugestao['confidence']:.1%}")
                with col_lift:
                    st.metric("Lift", f"{sugestao['lift']:.2f}")
                if posicao < len(sugestoes):
                    st.divider()
        else:
            st.info(
                "Não foram encontradas sugestões para essa combinação. "
                "Experimente adicionar ou retirar algum produto."
            )

with aba_como_funciona:
    st.subheader("Como funciona")
    st.markdown(
        "O site utiliza **regras de associação (Apriori)** para identificar produtos "
        "que aparecem juntos em compras anteriores. Ao informar um carrinho, o sistema "
        "procura associações compatíveis e apresenta até cinco sugestões."
    )

    st.markdown("**Dados utilizados**")
    st.write(
        "Dataset **Online Retail**, do UCI Machine Learning Repository. São 541.909 "
        "registros de itens de notas fiscais de uma loja britânica, referentes ao período "
        "de dezembro de 2010 a dezembro de 2011. A loja vende artigos para casa, cozinha, "
        "decoração e presentes; as associações refletem esse perfil de compras."
    )
    st.markdown(
        "Fonte: [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/352/online+retail)."
    )

    st.markdown("**Preparação e avaliação**")
    st.write(
        "Registros inválidos, pedidos cancelados e cobranças que não representam produtos "
        "são removidos. Os itens são agrupados por nota fiscal para formar cada carrinho. "
        "A base é dividida em 80% para treinamento e 20% para teste."
    )
    total_notas = f"{modelo['stats']['transactions']:,}".replace(",", ".")
    total_regras = f"{len(regras):,}".replace(",", ".")
    st.write(
        f"Foram consideradas {total_notas} notas válidas, "
        f"com {len(produtos)} produtos no catálogo e {total_regras} regras encontradas."
    )

    st.markdown("**Confiança, lift e resultado**")
    st.write(
        "A confiança mostra a frequência com que um produto aparece quando os itens "
        "da regra estão no carrinho. O lift compara essa associação com a frequência "
        "normal do produto: valores acima de 1 indicam uma associação positiva."
    )
    met_col1, met_col2 = st.columns(2)
    met_col1.metric(
        "Hit Rate@5",
        f"{metricas['hit_rate_at_5']:.1%}"
        if metricas.get("evaluation_baskets", 0)
        else "N/D",
    )
    met_col2.metric(
        "Carrinhos de teste",
        f"{metricas.get('evaluation_baskets', 0):,}".replace(",", "."),
    )
    st.caption(
        "O Hit Rate@5 mede em quantos carrinhos de teste o produto retirado para avaliação "
        "foi encontrado entre as cinco sugestões."
    )

st.caption("Projeto acadêmico demonstrativo. As sugestões representam associações encontradas em compras anteriores.")
