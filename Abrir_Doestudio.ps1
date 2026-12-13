# Opens a .doestudio project in DoE Studio (called by the file association).
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$ProjectPath
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Log = Join-Path $env:TEMP "doe_studio_open.log"
$Bat = Join-Path $Root "Iniciar_DoE.bat"

function Write-Log([string]$msg) {
    $line = "{0:yyyy-MM-dd HH:mm:ss} {1}" -f (Get-Date), $msg
    Add-Content -Path $Log -Value $line -Encoding UTF8
}

try {
    Write-Log "start: $ProjectPath"
    # Never inherit diagnostic flags from a previous terminal session.
    Remove-Item Env:DOE_DRY_RUN -ErrorAction SilentlyContinue
    Remove-Item Env:DOE_CHECK_ONLY -ErrorAction SilentlyContinue

    if (-not (Test-Path -LiteralPath $Bat)) {
        throw "Iniciar_DoE.bat nao encontrado em: $Root"
    }
    if (-not (Test-Path -LiteralPath $ProjectPath)) {
        throw "Arquivo nao encontrado: $ProjectPath"
    }
    $full = (Resolve-Path -LiteralPath $ProjectPath).Path
    try { Unblock-File -LiteralPath $full -ErrorAction SilentlyContinue } catch { }

    Set-Location -LiteralPath $Root
    $Host.UI.RawUI.WindowTitle = "DoE Studio - $([IO.Path]::GetFileName($full))"
    Write-Host "Abrindo DoE Studio com:"
    Write-Host "  $full"
    Write-Host ""
    Write-Host "Log: $Log"
    Write-Host "Deixe esta janela aberta enquanto o aplicativo estiver em uso."
    Write-Host "O navegador deve abrir sozinho em alguns segundos."
    Write-Host ""

    # Start the launcher in this console so errors are visible.
    & cmd.exe /c "`"$Bat`" `"$full`""
    Write-Log "launcher exit code=$LASTEXITCODE"
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "O lancador terminou com codigo $LASTEXITCODE."
        Read-Host "Pressione Enter para fechar"
    }
}
catch {
    Write-Log "ERROR: $_"
    Write-Host "ERRO ao abrir o projeto:"
    Write-Host $_
    Write-Host ""
    Write-Host "Log: $Log"
    Read-Host "Pressione Enter para fechar"
    exit 1
}
