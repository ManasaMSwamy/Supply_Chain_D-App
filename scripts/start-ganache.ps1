<#
.SYNOPSIS
    Starts the persistent SupplyChain D-App development Ganache 7 instance.

.DESCRIPTION
    - Loads the fixed mnemonic and settings from the gitignored .ganache.env file.
      The mnemonic is NEVER printed.
    - Launches Ganache 7.9.2 as a background process with a persistent on-disk
      database (.ganache/) so blockchain state survives stopping/restarting.
    - RPC:     http://127.0.0.1:8545
    - ChainId: 1337
    - Accounts are deterministic (10) from the fixed mnemonic.

.NOTES
    This script does NOT deploy any contract - it only starts the node.
    Restart any time with:  powershell -File scripts/start-ganache.ps1
#>

param(
    [switch]$ProbeOnly
)

# --- Resolve project root (this script lives in scripts/) ---
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

# --- Load .ganache.env (project-root, gitignored) ---
$EnvFile = Join-Path $ProjectRoot ".ganache.env"
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith('#') -and $line -match "^\s*([^=]+?)\s*=\s*(.*)$") {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim()
            Set-Item -Path "env:$name" -Value $value
        }
    }
} else {
    Write-Host "FATAL: .ganache.env not found at $EnvFile" -ForegroundColor Red
    exit 1
}

$Mnemonic = $env:GANACHE_MNEMONIC
$ChainId  = if ($env:GANACHE_CHAIN_ID)        { $env:GANACHE_CHAIN_ID }         else { "1337" }
$Port     = if ($env:GANACHE_PORT)            { $env:GANACHE_PORT }             else { "8545" }
$Total    = if ($env:GANACHE_TOTAL_ACCOUNTS) { $env:GANACHE_TOTAL_ACCOUNTS }   else { "10" }
$Balance  = if ($env:GANACHE_DEFAULT_BALANCE){ $env:GANACHE_DEFAULT_BALANCE }  else { "1000000" }

if (-not $Mnemonic) {
    Write-Host "FATAL: GANACHE_MNEMONIC is not set in .ganache.env" -ForegroundColor Red
    exit 1
}

# --- Resolve the ganache executable ---
$GanacheCmd = "ganache"
$where = (Get-Command ganache -ErrorAction SilentlyContinue)
if (-not $where) {
    $candidates = @(
        "D:\npm-global\ganache.cmd",
        "$env:APPDATA\npm\ganache.cmd",
        "$env:USERPROFILE\AppData\Roaming\npm\ganache.cmd"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $GanacheCmd = $c; break }
    }
}

# --- Persistent database directory (.ganache under project root) ---
$DbPath = Join-Path $ProjectRoot ".ganache"
$OutLog = Join-Path $DbPath "ganache.stdout.log"
$ErrLog = Join-Path $DbPath "ganache.stderr.log"
if (-not (Test-Path $DbPath)) { New-Item -ItemType Directory -Path $DbPath -Force | Out-Null }

Write-Host ">>> Starting Ganache (persistent DB at $DbPath)" -ForegroundColor Cyan
Write-Host "    RPC   : http://127.0.0.1:$Port" -ForegroundColor DarkGray
Write-Host "    Chain : $ChainId" -ForegroundColor DarkGray
Write-Host "    (mnemonic loaded from .ganache.env - not displayed)" -ForegroundColor DarkGray

if (-not $ProbeOnly) {
    $ganacheArgs = "--host 127.0.0.1 --port $Port --chain.chainId $ChainId --wallet.mnemonic `"$Mnemonic`" --wallet.totalAccounts $Total --wallet.defaultBalance $Balance --database.dbPath `"$DbPath`" --miner.instamine eager --logging.verbose"

    $proc = Start-Process -FilePath $GanacheCmd -ArgumentList $ganacheArgs `
        -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog `
        -WindowStyle Hidden -PassThru
    if ($proc) {
        Write-Host "    Ganache process started (PID $($proc.Id)). Logs: $OutLog / $ErrLog" -ForegroundColor DarkGray
    }
}

# --- Probe RPC ---
Write-Host "`n>>> Probing RPC..." -ForegroundColor Cyan

function Invoke-JsonRpc($method, $params) {
    $body = @{ jsonrpc = "2.0"; method = $method; params = $params; id = 1 } | ConvertTo-Json -Compress
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$Port" -Method Post `
            -ContentType "application/json" -Body $body -TimeoutSec 10
        return $resp.result
    } catch {
        return $null
    }
}

function Convert-EthBalance($hex) {
    if (-not $hex -or $hex.Length -le 2) { return "N/A" }
    try {
        $bi = [System.Numerics.BigInteger]::Parse($hex.Substring(2), [System.Numerics.NumberStyles]::HexNumber)
        $eth = [double]$bi / 1e18
        return [math]::Round($eth, 2)
    } catch {
        return "N/A"
    }
}

Start-Sleep -Seconds 3

$chainIdRpc = Invoke-JsonRpc "eth_chainId" @()
$block      = Invoke-JsonRpc "eth_blockNumber" @()
$accounts   = Invoke-JsonRpc "eth_accounts" @()

Write-Host "    eth_chainId   : $chainIdRpc" -ForegroundColor Green
Write-Host "    eth_blockNumber: $block" -ForegroundColor Green
Write-Host "    eth_accounts   : $accounts" -ForegroundColor Green

if ($accounts -and $accounts.Count -ge 2) {
    $acct0 = $accounts[0]
    $acct1 = $accounts[1]
    $b0 = Invoke-JsonRpc "eth_getBalance" @($acct0, "latest")
    $b1 = Invoke-JsonRpc "eth_getBalance" @($acct1, "latest")
    $b0dec = Convert-EthBalance $b0
    $b1dec = Convert-EthBalance $b1
    Write-Host "    ACCOUNT 0: $acct0  balance: $b0dec ETH" -ForegroundColor Yellow
    Write-Host "    ACCOUNT 1: $acct1  balance: $b1dec ETH" -ForegroundColor Yellow
} else {
    Write-Host "    WARNING: fewer than 2 accounts returned (Ganache may not be ready)." -ForegroundColor Red
}

Write-Host "`n>>> Persistent DB: $DbPath" -ForegroundColor Cyan
Write-Host "    Restart any time with: powershell -File scripts/start-ganache.ps1" -ForegroundColor DarkGray
