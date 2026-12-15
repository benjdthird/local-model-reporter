<#
.SYNOPSIS
Launch NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2) with llama-server for the Local Model Reporter bot.

.PARAMETER ModelDir
Directory containing NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf (default: .\models\nemotron-bolt).

.PARAMETER Port
HTTP port for the OpenAI-compatible server (default: 8080).

.PARAMETER Download
Download the official 24GB GGUF (and optional LiLiCorr drafter if -WithDrafter is set) via Hugging Face CLI.

.PARAMETER WithDrafter
Enable NVIDIA's DFlash LiLiCorr speculative drafter + mmproj vision projector + 96K context (recommended for 32GB+ GPUs).
#>
param(
    [string]$ModelDir = ".\models\nemotron-bolt",
    [int]$Port = 8080,
    [switch]$Download,
    [switch]$WithDrafter
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null

$ModelFile = Join-Path $ModelDir "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
$MmprojFile = Join-Path $ModelDir "mmproj-NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
$DrafterFile = Join-Path $ModelDir "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr.gguf"

if ($Download) {
    $hfCmd = Get-Command hf -ErrorAction SilentlyContinue
    if (-not $hfCmd) {
        $hfCmd = Get-Command huggingface-cli -ErrorAction SilentlyContinue
    }
    if (-not $hfCmd) {
        throw "Hugging Face CLI ('hf' or 'huggingface-cli') not found. Install with: uv tool install huggingface_hub"
    }

    Write-Host "Downloading NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf into $ModelDir..." -ForegroundColor Cyan
    & $hfCmd.Source download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF `
        NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf `
        --local-dir $ModelDir

    if ($WithDrafter) {
        & $hfCmd.Source download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF `
            mmproj-NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf `
            --local-dir $ModelDir
        & $hfCmd.Source download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr-GGUF `
            NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr.gguf `
            --local-dir $ModelDir
    }
}

if (-not (Test-Path $ModelFile)) {
    throw "Model weight not found at '$ModelFile'. Run with -Download first."
}

$llamaServer = Get-Command llama-server -ErrorAction SilentlyContinue
if (-not $llamaServer) {
    throw "llama-server not found on PATH. Install llama.cpp (with CUDA) and ensure llama-server is on PATH."
}

$argsList = @(
    "--model", $ModelFile,
    "--alias", "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB",
    "--host", "127.0.0.1",
    "--port", "$Port",
    "--batch-size", "2048",
    "--ubatch-size", "512",
    "--parallel", "1",
    "-ngl", "999",
    "--cache-type-k", "q8_0",
    "--cache-type-v", "q8_0",
    "--temp", "1.0",
    "--top-p", "0.95",
    "--flash-attn", "on",
    "--jinja"
)

if ($WithDrafter -and (Test-Path $DrafterFile)) {
    Write-Host "Starting Nemotron 3.5 Bolt 74B-A9B in 32GB+ DFlash LiLiCorr mode..." -ForegroundColor Green
    $argsList += @("--ctx-size", "98304", "--spec-type", "draft-dflash", "--spec-draft-n-max", "6", "--spec-draft-model", $DrafterFile, "--spec-draft-ngl", "999")
    if (Test-Path $MmprojFile) {
        $argsList += @("--mmproj", $MmprojFile)
    }
} else {
    Write-Host "Starting Nemotron 3.5 Bolt 74B-A9B in strict 24GB VRAM mode (ctx=24576, q8_0 KV cache)..." -ForegroundColor Green
    $argsList += @("--ctx-size", "24576")
}

& $llamaServer.Source @argsList
