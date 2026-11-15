<#
.SYNOPSIS
  Runs every local AğNöbet quality gate in order and stops at the first failure.
.DESCRIPTION
  Requires: uv, pnpm, Docker Desktop running, and a populated .env.
  Usage:  pwsh -File scripts/check.ps1  [-SkipE2E]
#>
param([switch]$SkipE2E)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

function Step([string]$name, [scriptblock]$cmd) {
  Write-Host "==> $name" -ForegroundColor Cyan
  & $cmd
  if ($LASTEXITCODE -ne 0) { throw "FAILED: $name (exit $LASTEXITCODE)" }
}

# `.env.local` (git-ignored, optional) overrides `.env`, e.g. REDIS_PORT=6380.
$envFiles = @('--env-file', '.env')
if (Test-Path '.env.local') { $envFiles += @('--env-file', '.env.local') }

Step 'docker compose config'   { docker compose @envFiles config --quiet }
Step 'docker compose up'       { docker compose @envFiles up -d --wait }
Step 'uv sync'                 { uv sync --all-packages }
Step 'ruff format'             { uv run ruff format --check . }
Step 'ruff lint'               { uv run ruff check . }
Step 'mypy'                    { uv run mypy }
Step 'alembic upgrade'         { uv run alembic -c apps/api/alembic.ini upgrade head }
Step 'pytest'                  { uv run pytest }
Step 'pnpm install'            { pnpm install --frozen-lockfile }
Step 'typecheck'               { pnpm typecheck }
Step 'eslint'                  { pnpm lint }
Step 'vitest'                  { pnpm test }
Step 'next build'              { pnpm build }
if (-not $SkipE2E) { Step 'playwright' { pnpm e2e } }

Write-Host 'All gates passed.' -ForegroundColor Green
