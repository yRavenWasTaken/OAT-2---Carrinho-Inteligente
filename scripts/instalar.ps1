$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "O Python Launcher (comando 'py') não foi encontrado. Instale o Python 3.12 x64 pelo site oficial do Python."
}

Write-Host "Verificando Python 3.12..." -ForegroundColor Cyan
& py -3.12 -c "import sys; print(sys.version); print('Arquitetura:', __import__('struct').calcsize('P') * 8, 'bits')"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.12 não está instalado. Execute: py install 3.12"
}

$Bits = & py -3.12 -c "import struct; print(struct.calcsize('P') * 8)"
if ($LASTEXITCODE -ne 0 -or $Bits.Trim() -ne "64") {
    throw "Este projeto requer Python 3.12 de 64 bits (x64). O interpretador encontrado não é x64."
}

if (Test-Path ".venv") {
    Write-Host "Removendo o ambiente virtual anterior (.venv)..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force ".venv"
}

Write-Host "Criando ambiente virtual..." -ForegroundColor Cyan
& py -3.12 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "Falha ao criar o ambiente virtual." }

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Write-Host "Atualizando ferramentas de instalação..." -ForegroundColor Cyan
& $Python -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { throw "Falha ao atualizar pip/setuptools/wheel. Confira a conexão com a internet." }

Write-Host "Instalando dependências usando somente wheels pré-compilados..." -ForegroundColor Cyan
& $Python -m pip install --only-binary=:all: -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "Falha ao instalar dependências. Confira a conexão, o Python 3.12 x64 e a mensagem completa do pip acima."
}

Write-Host "Verificando dependências..." -ForegroundColor Cyan
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw "O pip encontrou dependências incompatíveis." }

Write-Host "Instalação concluída. Próximo passo: .\scripts\testar_tudo.ps1" -ForegroundColor Green
