# Carrinho Inteligente

## Como executar o projeto

Requisito: Python 3.12 de 64 bits.

Na pasta principal do projeto, abra o PowerShell e execute:

```powershell
# Criar o ambiente virtual
py -3.12 -m venv .venv

# Atualizar as ferramentas de instalação
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel

# Instalar as dependências
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Treinar o Apriori e salvar o modelo
.\.venv\Scripts\python.exe -m src.train_model

# Executar o site
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Para gerar novamente a base simulada, com o arquivo `data/raw/Online Retail.xlsx` disponível, execute:

```powershell
.\.venv\Scripts\python.exe -m scripts.gerar_dataset_simulado
```

O modelo treinado é salvo em `artifacts/modelo_associacao.joblib`. O treinamento deve ser executado novamente quando a base ou os parâmetros forem alterados, ou quando o arquivo do modelo não estiver disponível.

## Uso de ferramentas de IA

O **ChatGPT (OpenAI)** foi utilizado como ferramenta de apoio principalmente no desenvolvimento da interface com Streamlit, implementação da busca de produtos, organização visual das recomendações, criação dos filtros de confiança e elevação, barra de ordenação, configurações avançadas, diagnóstico de erros e revisão de trechos de código.

Os integrantes ficaram responsáveis pelas decisões relacionadas à mineração de dados, definição dos parâmetros do algoritmo Apriori, preparação dos dados, análise das regras de associação e interpretação dos resultados. Também participaram da definição dos requisitos, dos testes e da validação do funcionamento do recomendador. A ferramenta foi utilizada como apoio técnico durante o desenvolvimento, enquanto as decisões sobre o funcionamento e os resultados do projeto foram avaliadas pelos integrantes.
