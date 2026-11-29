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

# Visual simples, com roxo como cor de destaque e sem elementos decorativos excessivos.
st.markdown(
    """
    <style>
      .main .block-container {
        max-width: 920px;
        padding-top: 1.6rem;
        padding-bottom: 3rem;
      }
      .page-subtitle {
        color: #655D6E;
        font-size: .98rem;
        margin-top: -.45rem;
        margin-bottom: 1.35rem;
      }
      .section-hint {
        color: #716879;
        font-size: .9rem;
        margin-top: -.55rem;
      }
      .cart-count {
        color: #716879;
        font-size: .86rem;
        font-weight: 600;
        white-space: nowrap;
      }
      div[data-testid="stMetric"] {
        background: #F8F5FA;
        border: 1px solid #E9E1EF;
        border-radius: 10px;
        padding: .55rem .72rem;
      }
      div[data-testid="stMetricLabel"] { color: #655D6E; }
      div[data-testid="stMetricValue"] {
        color: #3F2D55;
        font-size: 1.45rem !important;
        white-space: nowrap !important;
        overflow: visible !important;
        text-overflow: clip !important;
      }
      div[data-testid="stMetricValue"] > div {
        white-space: nowrap !important;
        overflow: visible !important;
        text-overflow: clip !important;
      }
      .stTabs [data-baseweb="tab-list"] { gap: 1rem; }
      .stTabs [data-baseweb="tab"] { padding: .4rem .2rem; }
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
      div[data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #E9E1EF;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Carrinho inteligente")
st.markdown(
    '<p class="page-subtitle">Monte seu carrinho e descubra outros produtos que costumam aparecer nas mesmas compras.</p>',
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner=False)
def obter_modelo():
    """Carrega o modelo salvo; treina apenas se ele não existir ou estiver incompatível."""
    return carregar_ou_treinar()


try:
    with st.spinner("Preparando as sugestões..."):
        modelo = obter_modelo()
        # Reconstrói o índice usando as regras do modelo carregado.
        modelo["rule_index"] = construir_indice_regras(modelo["rules"])
except Exception as exc:
    st.error("Não foi possível carregar o sistema de recomendações.")
    st.write(
        "Verifique se as dependências estão instaladas e se o arquivo de dados "
        "da base simulada está presente no projeto."
    )
    with st.expander("Ver detalhes do erro"):
        st.code(str(exc))
    st.stop()

produtos = modelo["products"]
regras = modelo["rules"]
metricas = modelo["metrics"]
parametros_treino = modelo.get("parameters", {})

# Estado da sessão: a busca não substitui nem apaga os itens já adicionados.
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
if "campo_ordenacao_sugestoes" not in st.session_state:
    st.session_state["campo_ordenacao_sugestoes"] = "lift"
if "ordem_decrescente_sugestoes" not in st.session_state:
    st.session_state["ordem_decrescente_sugestoes"] = True


def adicionar_produto_selecionado() -> None:
    """Adiciona o produto assim que o usuário escolhe uma opção na busca."""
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
            f"{traduzir_produto(produto)} foi adicionado ao carrinho.",
        )
    except ValueError as exc:
        st.session_state["feedback_adicao"] = ("warning", str(exc))
    finally:
        st.session_state["produto_busca"] = None


def alternar_ordenacao(campo: str) -> None:
    """Alterna a ordenação entre maior e menor valor para a métrica escolhida."""
    campo_atual = st.session_state.get("campo_ordenacao_sugestoes", "lift")
    if campo_atual == campo:
        st.session_state["ordem_decrescente_sugestoes"] = not st.session_state.get(
            "ordem_decrescente_sugestoes", True
        )
    else:
        st.session_state["campo_ordenacao_sugestoes"] = campo
        st.session_state["ordem_decrescente_sugestoes"] = True


def filtrar_por_configuracoes(
    sugestoes: list[dict], confianca_minima: float, elevacao_minima: float
) -> list[dict]:
    """Aplica os limites escolhidos na interface às regras já treinadas."""
    return [
        sugestao
        for sugestao in sugestoes
        if float(sugestao.get("confidence", 0.0)) >= confianca_minima
        and float(sugestao.get("lift", 0.0)) >= elevacao_minima
    ]


# Os controles avançados ficam fora do fluxo principal para não confundir novos usuários.
confianca_minima_treino = float(parametros_treino.get("min_confidence", 0.20))
confianca_minima_percentual = max(
    0.0, min(100.0, round(confianca_minima_treino * 100, 1))
)
maior_elevacao_disponivel = float(regras["lift"].max()) if not regras.empty else 1.0
limite_superior_elevacao = max(10.0, round(maior_elevacao_disponivel, 1))

configuracoes_padrao = {
    "dev_confianca_minima": confianca_minima_percentual,
    "dev_elevacao_minima": 1.0,
    "dev_quantidade_sugestoes": 5,
}
for chave, valor in configuracoes_padrao.items():
    if chave not in st.session_state:
        st.session_state[chave] = valor

st.session_state["dev_confianca_minima"] = max(
    confianca_minima_percentual,
    min(100.0, float(st.session_state["dev_confianca_minima"])),
)
st.session_state["dev_elevacao_minima"] = max(
    1.0,
    min(limite_superior_elevacao, float(st.session_state["dev_elevacao_minima"])),
)
st.session_state["dev_quantidade_sugestoes"] = max(
    1, min(5, int(st.session_state["dev_quantidade_sugestoes"]))
)

with st.expander("Configurações avançadas", expanded=False):
    st.caption(
        "Ajuste os critérios das recomendações. Essas mudanças não treinam o modelo novamente."
    )
    if st.button("Restaurar padrões", key="dev_reset_defaults"):
        st.session_state["dev_confianca_minima"] = confianca_minima_percentual
        st.session_state["dev_elevacao_minima"] = 1.0
        st.session_state["dev_quantidade_sugestoes"] = 5
        st.rerun()

    col_conf, col_elevacao = st.columns(2)
    with col_conf:
        st.slider(
            "Confiança mínima",
            min_value=confianca_minima_percentual,
            max_value=100.0,
            step=0.5,
            format="%.1f%%",
            key="dev_confianca_minima",
            help="O menor valor permitido é o que foi utilizado no treinamento do modelo salvo.",
        )
    with col_elevacao:
        st.slider(
            "Elevação mínima",
            min_value=1.0,
            max_value=limite_superior_elevacao,
            step=0.1,
            format="%.1fx",
            key="dev_elevacao_minima",
            help="A elevação deve ser maior ou igual a 1 para indicar associação positiva.",
        )
    st.slider(
        "Quantidade máxima de sugestões",
        min_value=1,
        max_value=5,
        step=1,
        key="dev_quantidade_sugestoes",
    )
    st.caption(
        "Para incluir regras que ficaram fora do treinamento, é necessário alterar os "
        "parâmetros em src/train_model.py e gerar um novo modelo."
    )


aba_carrinho, aba_como_funciona = st.tabs(["Montar carrinho", "Como funciona"])

with aba_carrinho:
    st.subheader("1. Escolha os produtos")
    st.markdown(
        '<p class="section-hint">Digite o nome de um produto e selecione uma opção. Ele será adicionado automaticamente.</p>',
        unsafe_allow_html=True,
    )

    carrinho = st.session_state["carrinho_produtos"]
    disponiveis = [produto for produto in produtos if produto not in carrinho]

    st.selectbox(
        "Buscar no catálogo",
        options=disponiveis,
        index=None,
        format_func=traduzir_produto,
        placeholder="Ex.: caneca, jarra, vela, prato...",
        key="produto_busca",
        on_change=adicionar_produto_selecionado,
        disabled=len(carrinho) >= MAX_CART_ITEMS,
        help="As opções aparecem enquanto você digita. Clique no produto para adicioná-lo.",
    )

    feedback = st.session_state.pop("feedback_adicao", None)
    if feedback:
        tipo, mensagem = feedback
        if tipo == "success":
            st.success(mensagem)
        else:
            st.warning(mensagem)

    if len(carrinho) >= MAX_CART_ITEMS:
        st.info(f"Seu carrinho atingiu o limite de {MAX_CART_ITEMS} produtos.")

    st.divider()
    col_titulo, col_contagem = st.columns([4, 1])
    with col_titulo:
        st.subheader("2. Seu carrinho")
    with col_contagem:
        st.markdown(
            f'<div class="cart-count" style="text-align:right;padding-top:.65rem">'
            f'{len(carrinho)} de {MAX_CART_ITEMS} itens</div>',
            unsafe_allow_html=True,
        )

    if carrinho:
        with st.container(border=True):
            for indice, produto in enumerate(list(carrinho)):
                col_nome, col_remover = st.columns([6, 1.2])
                with col_nome:
                    st.markdown(f"**{traduzir_produto(produto)}**")
                with col_remover:
                    if st.button(
                        "Remover", key=f"remover_produto_{indice}", use_container_width=True
                    ):
                        st.session_state["carrinho_produtos"] = remover_produto(
                            st.session_state["carrinho_produtos"], produto
                        )
                        st.session_state["sugestoes_atuais"] = None
                        st.rerun()

        col_sugerir, col_limpar = st.columns([3, 1])
        with col_sugerir:
            buscar_sugestoes = st.button(
                "Ver produtos que combinam",
                type="primary",
                use_container_width=True,
            )
        with col_limpar:
            limpar = st.button("Limpar carrinho", use_container_width=True)

        if limpar:
            st.session_state["carrinho_produtos"] = []
            st.session_state["sugestoes_atuais"] = None
            st.rerun()

        if buscar_sugestoes:
            try:
                carrinho_validado = validar_carrinho(carrinho, produtos)
                # Busca candidatos até o limite do catálogo. Os filtros avançados
                # podem ser ajustados depois sem executar novamente o Apriori.
                resultado = recomendar_produtos(
                    carrinho_validado,
                    limite=max(1, len(produtos)),
                    indice=modelo["rule_index"],
                )
                st.session_state["sugestoes_atuais"] = filtrar_sugestoes_carrinho(
                    resultado, carrinho_validado, limite=max(1, len(produtos))
                )
            except ValueError as exc:
                st.warning(str(exc))
    else:
        st.info("Seu carrinho está vazio. Pesquise um produto acima para começar.")
        st.caption("Você pode adicionar até 10 tipos diferentes de produtos.")

    sugestoes_salvas = st.session_state.get("sugestoes_atuais")
    sugestoes = (
        filtrar_sugestoes_carrinho(
            sugestoes_salvas,
            st.session_state["carrinho_produtos"],
            limite=max(1, len(produtos)),
        )
        if sugestoes_salvas is not None
        else None
    )

    if sugestoes is not None:
        sugestoes = filtrar_por_configuracoes(
            sugestoes,
            confianca_minima=st.session_state.get("dev_confianca_minima", float(parametros_treino.get("min_confidence", 0.20)) * 100) / 100.0,
            elevacao_minima=float(st.session_state.get("dev_elevacao_minima", 1.0)),
        )
        st.divider()
        st.subheader("3. Produtos que combinam com seu carrinho")
        st.caption(
            "Estas sugestões aparecem em outras compras que também continham os produtos indicados."
        )
        with st.expander("O que significam confiança e elevação?", expanded=False):
            st.markdown(
                "**Confiança** mostra em quantas compras que continham os produtos indicados "
                "também apareceu o produto sugerido. Por exemplo, 40% significa que isso ocorreu "
                "em 40 de cada 100 compras com aquela combinação."
            )
            st.markdown(
                "**Elevação** compara essa associação com a frequência normal do produto. "
                "Uma elevação de 2x significa que ele aparece duas vezes mais frequentemente "
                "nessa combinação do que seria esperado pela frequência geral dele. Valores "
                "acima de 1 indicam uma associação positiva."
            )

        if sugestoes:
            campo_ordenacao = st.session_state["campo_ordenacao_sugestoes"]
            ordem_decrescente = st.session_state["ordem_decrescente_sugestoes"]

            col_produto, col_conf, col_elevacao = st.columns([4.1, 1.95, 1.95])
            with col_produto:
                st.markdown(
                    '<div class="sort-table-heading">Produto recomendado</div>',
                    unsafe_allow_html=True,
                )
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
                    help="Ordena pela frequência com que o produto também apareceu nas compras com os itens indicados.",
                )
            with col_elevacao:
                seta_elevacao = (
                    ("▼" if ordem_decrescente else "▲")
                    if campo_ordenacao == "lift"
                    else "↕"
                )
                st.button(
                    f"Elevação {seta_elevacao}",
                    key="sort_lift_header",
                    type="primary" if campo_ordenacao == "lift" else "secondary",
                    use_container_width=True,
                    on_click=alternar_ordenacao,
                    args=("lift",),
                    help="Ordena pela força da associação em relação à frequência normal do produto.",
                )

            sugestoes_ordenadas = sorted(
                sugestoes,
                key=lambda item: float(item[campo_ordenacao]),
                reverse=ordem_decrescente,
            )
            quantidade_exibida = min(
                len(sugestoes_ordenadas),
                int(st.session_state.get("dev_quantidade_sugestoes", 5)),
            )

            for posicao, sugestao in enumerate(
                sugestoes_ordenadas[:quantidade_exibida], start=1
            ):
                antecedente = " + ".join(
                    traduzir_produto(item)
                    for item in sugestao["antecedent_text"].split(" + ")
                )
                produto_sugerido = traduzir_produto(sugestao["product"])
                confianca = float(sugestao["confidence"])
                elevacao = float(sugestao["lift"])

                with st.container(border=True):
                    col_nome, col_conf, col_elevacao = st.columns([4.1, 1.95, 1.95])
                    with col_nome:
                        st.markdown(f"**{posicao}. {produto_sugerido}**")
                        st.caption(f"Relacionado aos produtos: {antecedente}")
                    with col_conf:
                        st.metric(
                            "Confiança",
                            f"{confianca:.1%}",
                            help="Percentual das compras com os produtos indicados em que também apareceu esta sugestão.",
                        )
                    with col_elevacao:
                        st.metric(
                            "Elevação",
                            f"{elevacao:.2f}x",
                            help="Quantas vezes a associação é mais frequente do que a frequência normal do produto.",
                        )
                    st.caption(
                        f"Em {confianca:.1%} das compras com {antecedente}, "
                        f"também apareceu {produto_sugerido}."
                    )
        else:
            st.info(
                "Não encontramos sugestões com os critérios atuais. Você pode reduzir "
                "os limites nas configurações avançadas ou experimentar outra combinação."
            )


with aba_como_funciona:
    st.subheader("Como funciona")
    st.write(
        "Escolha produtos para o carrinho. O sistema procura produtos que apareceram "
        "nas mesmas compras da base de dados e apresenta até cinco sugestões."
    )

    st.markdown("#### Técnica utilizada")
    st.write(
        "Utilizamos **regras de associação com o algoritmo Apriori**. Ele identifica "
        "combinações de produtos que aparecem juntas com frequência nas compras."
    )

    st.markdown("#### Dados utilizados")
    st.info(
        "O site utiliza uma **base simulada**. Ela foi gerada por um script a partir de "
        "frequências e combinações observadas no dataset público Online Retail, da UCI. "
        "As compras do site são novas combinações sintéticas; não são transações originais."
    )
    total_linhas = int(modelo["stats"].get("raw_rows", 0))
    total_compras = int(modelo["stats"].get("transactions", 0))
    col_dados1, col_dados2, col_dados3 = st.columns(3)
    col_dados1.metric("Compras simuladas", f"{total_compras:,}".replace(",", "."))
    col_dados2.metric("Registros de produtos", f"{total_linhas:,}".replace(",", "."))
    col_dados3.metric("Tipos no catálogo", f"{len(produtos):,}".replace(",", "."))
    st.write(
        "O gerador cria compras com 2 a 6 tipos de produtos e quantidades de 1 a 4 unidades. "
        "Ele utiliza 15% de ruído controlado e a semente aleatória 42 para permitir a reprodução. "
        "IDs de clientes e notas fiscais originais não são reutilizados."
    )
    st.markdown(
        "**Fonte de referência:** [UCI Machine Learning Repository – Online Retail]"
        "(https://archive.ics.uci.edu/dataset/352/online+retail), DOI 10.24432/C5BW33."
    )

    st.markdown("#### Preparação dos dados")
    st.write(
        "O código verifica as colunas obrigatórias, converte quantidade para valor numérico, "
        "remove registros com identificador, produto ou quantidade ausentes, elimina valores "
        "vazios e quantidades não positivas, normaliza os nomes dos produtos e agrupa os itens "
        "por compra sem repetir o mesmo tipo no carrinho. Também descarta registros identificados "
        "como cancelamentos, serviços ou ajustes."
    )
    treino = int(modelo["stats"].get("train_transactions", 0))
    teste = int(modelo["stats"].get("test_transactions", 0))
    col_div1, col_div2 = st.columns(2)
    col_div1.metric("Treinamento", f"{treino:,}".replace(",", "."), "80%")
    col_div2.metric("Teste", f"{teste:,}".replace(",", "."), "20%")

    st.markdown("#### Como entendemos os resultados")
    col_conf, col_lift = st.columns(2)
    col_conf.markdown("**Confiança**")
    col_conf.write(
        "Mostra em quantas compras que continham os produtos iniciais também apareceu o produto sugerido."
    )
    col_lift.markdown("**Elevação**")
    col_lift.write(
        "Compara a associação com a frequência normal do produto. Acima de 1 indica que os produtos aparecem juntos mais vezes do que seria esperado pela frequência geral."
    )

    st.markdown("#### Avaliação do recomendador")
    hit_rate = metricas.get("hit_rate_at_5")
    coverage = metricas.get("coverage_at_5")
    carrinhos_avaliados = int(metricas.get("evaluation_baskets", 0))
    met_col1, met_col2, met_col3 = st.columns(3)
    met_col1.metric("Hit Rate@5", f"{hit_rate:.1%}" if hit_rate is not None and carrinhos_avaliados else "N/D")
    met_col2.metric("Cobertura@5", f"{coverage:.1%}" if coverage is not None and carrinhos_avaliados else "N/D")
    met_col3.metric("Compras avaliadas", f"{carrinhos_avaliados:,}".replace(",", "."))
    st.caption(
        "No teste, um produto é retirado de cada compra e o sistema tenta encontrá-lo entre as cinco sugestões. "
        "Hit Rate@5 é a proporção de acertos. Cobertura@5 é a proporção de compras para as quais houve pelo menos uma sugestão."
    )

    st.markdown("#### Modelo salvo")
    st.write(
        "Depois do treinamento, as regras são salvas em `artifacts/modelo_associacao.joblib`. "
        "O site carrega esse arquivo para responder às consultas, sem treinar o Apriori a cada acesso. "
        "Um novo treinamento só é necessário quando a base ou os parâmetros do modelo mudam, "
        "ou quando o arquivo salvo não existe ou é incompatível."
    )

    with st.expander("Detalhes técnicos"):
        st.write(
            f"Suporte mínimo: {float(parametros_treino.get('min_support', 0.0035)):.2%}. "
            f"Confiança mínima no treinamento: {float(parametros_treino.get('min_confidence', 0.20)):.0%}. "
            f"Tamanho máximo do conjunto: {int(parametros_treino.get('max_itemset_size', 3))}. "
            f"Estado aleatório: {int(parametros_treino.get('random_state', 42))}."
        )
        st.write(
            f"O treinamento encontrou {len(regras):,} regras de associação, com antecedente de um ou dois produtos, "
            "consequente de um produto e elevação maior que 1."
        )

    with st.expander("Validação das entradas"):
        st.write(
            f"O sistema aceita apenas produtos do catálogo, não permite itens duplicados e limita o carrinho a "
            f"{MAX_CART_ITEMS} produtos. Antes de consultar as regras, a seleção é validada novamente."
        )
