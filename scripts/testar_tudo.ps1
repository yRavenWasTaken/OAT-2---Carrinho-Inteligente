$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Ambiente virtual não encontrado. Execute primeiro: .\scripts\instalar.ps1"
}

Write-Host "[1/5] Conferindo Python e bibliotecas..." -ForegroundColor Cyan
& $Python scripts/verificar_ambiente.py
if ($LASTEXITCODE -ne 0) { throw "O diagnóstico do ambiente falhou." }

Write-Host "[2/5] Conferindo dependências..." -ForegroundColor Cyan
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw "Há dependências incompatíveis." }

Write-Host "[3/5] Executando testes automatizados..." -ForegroundColor Cyan
& $Python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Um ou mais testes automatizados falharam." }

Write-Host "[4/5] Obtendo a base UCI (ou o arquivo local) e treinando/avaliando o Apriori..." -ForegroundColor Cyan
& $Python -m src.train_model
if ($LASTEXITCODE -ne 0) { throw "O treinamento real falhou. Leia a mensagem acima." }

Write-Host "[5/5] Validando o modelo salvo..." -ForegroundColor Cyan
& $Python scripts/validar_modelo.py
if ($LASTEXITCODE -ne 0) { throw "Model artifact validation failed. Read the Python error above." }

Write-Host "Gerando carrinhos de exemplo para teste e iniciando o site..." -ForegroundColor Cyan
& $Python scripts/mostrar_exemplos.py
if ($LASTEXITCODE -ne 0) { throw "Não foi possível gerar exemplos de carrinho." }
Write-Host "O navegador deverá abrir. Teste os carrinhos mostrados acima. Para encerrar, pressione Ctrl+C nesta janela." -ForegroundColor Yellow
& $Python -m streamlit run app.py
