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
from src.catalogo import traduzir_produto  # noqa: E402
from src.train_model import carregar_ou_treinar  # noqa: E402

st.set_page_config(
    page_title="Carrinho Inteligente",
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

      /* Cabeçalho de ordenação das sugestões, inspirado em cabeçalhos de tabela. */
      .sort-table-heading {
        color: #81798A;
        font-size: .70rem;
        font-weight: 650;
        letter-spacing: .045em;
        text-transform: uppercase;
        padding: .40rem .15rem .58rem .15rem;
        border-bottom: 1px solid #DED8E5;
        min-height: 2.45rem;
        display: flex;
        align-items: center;
      }
      .sort-table-value {
        color: #3F2D55;
        font-size: .94rem;
        font-weight: 650;
        text-align: right;
        padding: .35rem .12rem;
        font-variant-numeric: tabular-nums;
      }
      .st-key-sort_confidence_header button,
      .st-key-sort_lift_header button {
        width: 100%;
        min-height: 2.45rem;
        padding: .40rem .15rem .58rem .15rem;
        border: 0 !important;
        border-bottom: 1px solid #DED8E5 !important;
        border-radius: 0 !important;
        box-shadow: none !important;
        background: transparent !important;
        color: #81798A !important;
        font-size: .70rem !important;
        font-weight: 650 !important;
        letter-spacing: .045em;
        text-transform: uppercase;
        justify-content: center;
        white-space: nowrap;
      }
      .st-key-sort_confidence_header button > div,
      .st-key-sort_lift_header button > div {
        white-space: nowrap;
        flex-wrap: nowrap;
      }
      .st-key-sort_confidence_header button:hover,
      .st-key-sort_lift_header button:hover {
        color: #7652A8 !important;
        border-bottom: 2px solid #A78BC7 !important;
        background: rgba(118, 82, 168, .035) !important;
      }
      .st-key-sort_confidence_header button[data-testid="stBaseButton-primary"],
      .st-key-sort_lift_header button[data-testid="stBaseButton-primary"] {
        color: #7652A8 !important;
        border-bottom: 2px solid #7652A8 !important;
        background: rgba(118, 82, 168, .045) !important;
      }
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
        "Confira se as bibliotecas foram instaladas e se o arquivo "
        "data/simulados/compras_simuladas.csv está presente."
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

if "produto_busca" not in st.session_state:
    st.session_state["produto_busca"] = None


def adicionar_produto_selecionado() -> None:
    """Adiciona ao carrinho assim que o usuário clica em uma opção da busca."""
    produto = st.session_state.get("produto_busca")
    if not produto:
        return

    try:
        st.session_state["carrinho_produtos"] = adicionar_produto(
            st.session_state["carrinho_produtos"],
            produto,
            produtos,
            limite=MAX_CART_ITEMS,
        )
        st.session_state["sugestoes_atuais"] = None
        st.session_state["feedback_adicao"] = (
            "success",
            f"{traduzir_produto(produto)} adicionado ao carrinho.",
        )
    except ValueError as exc:
        st.session_state["feedback_adicao"] = ("warning", str(exc))
    finally:
        # Limpa o campo para permitir outra busca sem afetar os itens já adicionados.
        st.session_state["produto_busca"] = None


def alternar_ordenacao(campo: str) -> None:
    """Seleciona o campo e alterna entre ordem crescente e decrescente."""
    campo_atual = st.session_state.get("campo_ordenacao_sugestoes", "lift")
    if campo_atual == campo:
        st.session_state["ordem_decrescente_sugestoes"] = not st.session_state.get(
            "ordem_decrescente_sugestoes", True
        )
    else:
        st.session_state["campo_ordenacao_sugestoes"] = campo
        # Ao trocar de métrica, começa mostrando o maior valor.
        st.session_state["ordem_decrescente_sugestoes"] = True


if "campo_ordenacao_sugestoes" not in st.session_state:
    st.session_state["campo_ordenacao_sugestoes"] = "lift"
if "ordem_decrescente_sugestoes" not in st.session_state:
    st.session_state["ordem_decrescente_sugestoes"] = True


aba_carrinho, aba_como_funciona = st.tabs(["Carrinho", "Como funciona"])

with aba_carrinho:
    st.subheader("Adicionar produtos")
    st.write(
        "Comece a digitar o nome do produto. As opções são filtradas na hora; "
        "clique em um resultado para adicioná-lo diretamente ao carrinho."
    )

    carrinho = st.session_state["carrinho_produtos"]
    disponiveis = [produto for produto in produtos if produto not in carrinho]

    st.selectbox(
        "Buscar produto",
        options=disponiveis,
        index=None,
        format_func=traduzir_produto,
        placeholder="Digite para encontrar um produto...",
        key="produto_busca",
        on_change=adicionar_produto_selecionado,
        disabled=len(carrinho) >= MAX_CART_ITEMS,
        help=(
            "Digite para filtrar os produtos e clique em uma opção. "
            "O produto será adicionado sem precisar pressionar Enter ou outro botão."
        ),
    )

    if len(carrinho) >= MAX_CART_ITEMS:
        st.info(f"O carrinho atingiu o limite de {MAX_CART_ITEMS} produtos.")

    feedback = st.session_state.pop("feedback_adicao", None)
    if feedback:
        tipo, mensagem = feedback
        if tipo == "success":
            st.success(mensagem)
        else:
            st.warning(mensagem)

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

            campo_ordenacao = st.session_state["campo_ordenacao_sugestoes"]
            ordem_decrescente = st.session_state["ordem_decrescente_sugestoes"]

            col_produto, col_conf, col_lift = st.columns([5, 1.4, 1.4])
            with col_produto:
                st.markdown('<div class="sort-table-heading">Produto</div>', unsafe_allow_html=True)
            with col_conf:
                seta_conf = (
                    ("▼" if ordem_decrescente else "▲")
                    if campo_ordenacao == "confidence"
                    else "↕"
                )
                st.button(
                    f"Confiança {seta_conf}",
                    key="sort_confidence_header",
                    type="primary" if campo_ordenacao == "confidence" else "secondary",
                    use_container_width=True,
                    on_click=alternar_ordenacao,
                    args=("confidence",),
                    help="Clique para ordenar pela confiança. Clique novamente para inverter a ordem.",
                )
            with col_lift:
                seta_lift = (
                    ("▼" if ordem_decrescente else "▲")
                    if campo_ordenacao == "lift"
                    else "↕"
                )
                st.button(
                    f"Elevação {seta_lift}",
                    key="sort_lift_header",
                    type="primary" if campo_ordenacao == "lift" else "secondary",
                    use_container_width=True,
                    on_click=alternar_ordenacao,
                    args=("lift",),
                    help="Clique para ordenar pela elevação. Clique novamente para inverter a ordem.",
                )

            sugestoes_ordenadas = sorted(
                sugestoes,
                key=lambda item: float(item[campo_ordenacao]),
                reverse=ordem_decrescente,
            )

            for posicao, sugestao in enumerate(sugestoes_ordenadas, start=1):
                col_produto, col_conf, col_lift = st.columns([5, 1.4, 1.4])
                with col_produto:
                    st.markdown(f"**{posicao}. {traduzir_produto(sugestao['product'])}**")
                    antecedente = " + ".join(
                        traduzir_produto(item)
                        for item in sugestao["antecedent_text"].split(" + ")
                    )
                    st.caption(f"Baseado em: {antecedente}")
                with col_conf:
                    st.markdown(
                        f'<div class="sort-table-value">{sugestao["confidence"]:.1%}</div>',
                        unsafe_allow_html=True,
                    )
                with col_lift:
                    st.markdown(
                        f'<div class="sort-table-value">{sugestao["lift"]:.2f}x</div>',
                        unsafe_allow_html=True,
                    )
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
        "que aparecem juntos nas compras simuladas. Ao informar um carrinho, o sistema "
        "procura associações compatíveis e apresenta até cinco sugestões."
    )

    st.markdown("**Dados utilizados**")
    st.write(
        "O site utiliza uma **base simulada**, criada por um script a partir dos padrões "
        "de compra do dataset público Online Retail, do UCI Machine Learning Repository. "
        "As descrições originais foram agrupadas em tipos genéricos de produtos em português, "
        "sem marcas, cores ou variações de estampa como itens separados."
    )
    total_linhas = f"{modelo['stats']['raw_rows']:,}".replace(",", ".")
    total_compras = f"{modelo['stats']['transactions']:,}".replace(",", ".")
    st.write(
        f"A base contém {total_linhas} registros de produtos, organizados em "
        f"{total_compras} compras simuladas e {len(produtos)} tipos padronizados."
    )
    st.write(
        "O gerador utiliza frequências e coocorrências observadas no conjunto original "
        "para montar novas compras. O tamanho das compras varia de 2 a 6 tipos de produto, "
        "com 15% de escolhas com ruído controlado. Cada registro recebe uma quantidade "
        "simulada de 1 a 4 unidades. Nenhum número de nota ou identificador de cliente "
        "original é reutilizado."
    )
    st.markdown(
        "**Fonte de referência:** [UCI Machine Learning Repository – Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), DOI 10.24432/C5BW33. "
        "Os dados usados pelo recomendador são simulados, não são as transações originais."
    )

    st.markdown("**Preparação e avaliação**")
    st.write(
        "Cada compra simulada é agrupada pelo seu identificador e contém tipos de produto "
        "sem repetição. A base é dividida em 80% para treinamento e 20% para teste."
    )
    total_notas = f"{modelo['stats']['transactions']:,}".replace(",", ".")
    total_regras = f"{len(regras):,}".replace(",", ".")
    st.write(
        f"Foram consideradas {total_notas} compras válidas, "
        f"com {len(produtos)} produtos no catálogo e {total_regras} regras encontradas."
    )

    st.markdown("**Confiança, elevação e resultado**")
    st.write(
        "A confiança mostra a frequência com que um produto aparece quando os itens "
        "da regra estão no carrinho. A elevação compara essa associação com a frequência "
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

