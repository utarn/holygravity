#Requires -Version 5.1
# ==============================================================================
# HolyGravity — automatic setup (PowerShell)
#
# Locates (or shallow-clones) the repository, writes a .env with the default
# terminal password and a generated Postgres password, creates the bind-mount
# roots, pulls the published image (falling back to a local build), and starts
# the Compose stack.
#
# Usage:
#   setup.ps1 [-Dir DIR] [-Ref REF] [-NoStart] [-Build] [-Full] [-Help]
#
# The same settings can be given as environment variables:
#   HOLYGRAVITY_SETUP_DIR, HOLYGRAVITY_SETUP_REF, HOLYGRAVITY_SETUP_START,
#   HOLYGRAVITY_SETUP_BUILD, HOLYGRAVITY_SETUP_COMPOSE
#
# Typical one-liner:
#   irm https://raw.githubusercontent.com/utarn/holygravity/main/scripts/setup.ps1 | iex
# ==============================================================================

& {
    param(
        [object[]]$ScriptArgs,
        [bool]$IsFile,
        [string]$ScriptRoot
    )

    $ErrorActionPreference = 'Stop'

    $RepoUrl = 'https://github.com/utarn/holygravity.git'
    $ImageRepo = 'registry2.zarimpun.com/ddmt/holygravity'

    function Get-SetupEnvValue {
        param([string]$Name, [string]$Default)
        $value = [Environment]::GetEnvironmentVariable($Name)
        if ([string]::IsNullOrWhiteSpace($value)) {
            return $Default
        }
        return $value
    }

    $SetupDir = Get-SetupEnvValue 'HOLYGRAVITY_SETUP_DIR' './holygravity'
    $SetupRef = Get-SetupEnvValue 'HOLYGRAVITY_SETUP_REF' 'main'
    $SetupStart = Get-SetupEnvValue 'HOLYGRAVITY_SETUP_START' '1'
    $SetupBuild = Get-SetupEnvValue 'HOLYGRAVITY_SETUP_BUILD' '0'
    $SetupCompose = Get-SetupEnvValue 'HOLYGRAVITY_SETUP_COMPOSE' 'quick'

    function Write-Info {
        param([string]$Message)
        Write-Host "[holygravity-setup] $Message"
    }

    function Write-Warn {
        param([string]$Message)
        Write-Warning "[holygravity-setup] $Message"
    }

    function Show-Usage {
        Write-Host @'
usage: setup.ps1 [options]

  -Dir DIR    Clone destination when not already in a checkout
               (default: ./holygravity, env HOLYGRAVITY_SETUP_DIR)
  -Ref REF    Branch or tag to clone (default: main,
               env HOLYGRAVITY_SETUP_REF)
  -NoStart    Configure only; do not pull/build/start
               (env HOLYGRAVITY_SETUP_START=0)
  -Build      Build locally instead of pulling the published image
               (env HOLYGRAVITY_SETUP_BUILD=1)
  -Full       Use docker-compose.full.yaml
               (env HOLYGRAVITY_SETUP_COMPOSE=full)
  -Help       Show this help
'@
    }

    function New-HexSecret {
        $bytes = New-Object byte[] 24
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $rng.GetBytes($bytes)
        } finally {
            $rng.Dispose()
        }
        return (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
    }

    # Read KEY from an env file without executing it. Mirrors Compose's dotenv
    # rules: trim unquoted whitespace, strip whitespace-preceded `#` comments,
    # accept quoted values, and treat an empty value as unset (the default).
    function Get-EnvValue {
        param([string]$Path, [string]$Key, [string]$Default)
        $pattern = '^\s*' + [regex]::Escape($Key) + '=(.*)$'
        $line = Get-Content -LiteralPath $Path | Where-Object { $_ -match $pattern } | Select-Object -Last 1
        if (-not $line) {
            return $Default
        }
        $value = ([regex]::Match($line, $pattern)).Groups[1].Value.Trim()
        if ($value.StartsWith('"')) {
            $end = $value.IndexOf('"', 1)
            if ($end -ge 0) {
                $value = $value.Substring(1, $end - 1)
            } else {
                $value = $value.Substring(1)
            }
        } elseif ($value.StartsWith("'")) {
            $end = $value.IndexOf("'", 1)
            if ($end -ge 0) {
                $value = $value.Substring(1, $end - 1)
            } else {
                $value = $value.Substring(1)
            }
        } else {
            if ($value.StartsWith('#')) {
                $value = ''
            } else {
                $comment = [regex]::Match($value, '\s+#')
                if ($comment.Success) {
                    $value = $value.Substring(0, $comment.Index)
                }
                $value = $value.Trim()
            }
        }
        if ([string]::IsNullOrEmpty($value)) {
            return $Default
        }
        return $value
    }

    function Set-EnvValue {
        param([string]$Path, [string]$Key, [string]$Value)
        $lines = @(Get-Content -LiteralPath $Path)
        $pattern = '^\s*' + [regex]::Escape($Key) + '='
        $found = $false
        for ($i = 0; $i -lt $lines.Count; $i++) {
            if ($lines[$i] -match $pattern) {
                $lines[$i] = "$Key=$Value"
                $found = $true
                break
            }
        }
        $text = ($lines -join "`n")
        if ($found) {
            $text += "`n"
        } else {
            if ($text.Length -gt 0 -and -not $text.EndsWith("`n")) {
                $text += "`n"
            }
            $text += "$Key=$Value`n"
        }
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        # [System.IO.File] resolves a relative path against the *process* working
        # directory, which PowerShell's Push-Location does not update. The
        # one-liner starts in the caller's directory (not the clone), so resolve
        # through the PowerShell provider first; otherwise .env is written
        # outside the checkout and Compose keeps .env.example's local image tag.
        $resolved = (Resolve-Path -LiteralPath $Path).Path
        [System.IO.File]::WriteAllText($resolved, $text, $utf8)
    }

    function Get-RepoRoot {
        $here = (Get-Location).Path
        if ((Test-Path -LiteralPath (Join-Path $here 'docker-compose.yaml')) -and
            (Test-Path -LiteralPath (Join-Path $here '.env.example'))) {
            return $here
        }
        if ($ScriptRoot) {
            $candidate = Split-Path -Parent $ScriptRoot
            if ((Test-Path -LiteralPath (Join-Path $candidate 'docker-compose.yaml')) -and
                (Test-Path -LiteralPath (Join-Path $candidate '.env.example'))) {
                return $candidate
            }
        }
        return $null
    }

    function New-MountRoot {
        param([string]$RepoRoot, [string]$Relative, [bool]$Credential)
        if ([System.IO.Path]::IsPathRooted($Relative)) {
            $path = $Relative
        } else {
            $cleaned = $Relative -replace '^\./', ''
            $path = Join-Path $RepoRoot $cleaned
        }
        New-Item -ItemType Directory -Force -Path $path | Out-Null
        if ($Credential) {
            $resolvedRoot = (Resolve-Path -LiteralPath $RepoRoot).Path
            $resolvedTarget = (Resolve-Path -LiteralPath $path).Path
            if ($resolvedTarget -eq $resolvedRoot) {
                throw "refusing to use the repository root as a credential mount ($Relative)"
            }
        }
        if ($env:OS -eq 'Windows_NT') {
            try {
                # Docker Desktop's bind-mount backend opens the source in a
                # context that the profile's user/SYSTEM/Administrators ACEs do
                # not cover, so CreateFile fails with "Access is denied" unless
                # Everyone can open it. Grant Everyone full control with
                # inheritance on every mount root; this also repairs roots an
                # older setup run created. The grant uses the well-known
                # Everyone SID so it works on localized Windows installs.
                & icacls $path /inheritance:e *> $null
                & icacls $path /grant "*S-1-1-0:(OI)(CI)F" *> $null
                if ($LASTEXITCODE -ne 0) {
                    & icacls $path /grant "Everyone:(OI)(CI)F" *> $null
                    if ($LASTEXITCODE -ne 0) {
                        Write-Warn "could not grant Everyone access on $path; Docker Desktop may report Access is denied"
                    }
                }
                & icacls $path /grant:r "$($env:USERNAME):(OI)(CI)F" *> $null
            } catch {
                # Best effort: Docker Desktop maps permissions through its VM.
            }
        } elseif ($Credential) {
            $chmod = Get-Command chmod -ErrorAction SilentlyContinue
            if ($chmod) {
                try {
                    & chmod 700 $path
                } catch {
                    # Best effort.
                }
            }
        }
        Write-Info "  $path"
    }

    $exitCode = 0
    $pushed = $false

    try {
        $argList = @($ScriptArgs)
        for ($i = 0; $i -lt $argList.Count; $i++) {
            $argument = [string]$argList[$i]
            if ($argument -eq '-Dir') {
                if ($i + 1 -ge $argList.Count) {
                    throw '-Dir needs a value'
                }
                $i++
                $SetupDir = [string]$argList[$i]
            } elseif ($argument -eq '-Ref') {
                if ($i + 1 -ge $argList.Count) {
                    throw '-Ref needs a value'
                }
                $i++
                $SetupRef = [string]$argList[$i]
            } elseif ($argument -eq '-NoStart') {
                $SetupStart = '0'
            } elseif ($argument -eq '-Build') {
                $SetupBuild = '1'
            } elseif ($argument -eq '-Full') {
                $SetupCompose = 'full'
            } elseif ($argument -eq '-Help' -or $argument -eq '--help') {
                Show-Usage
                return
            } else {
                throw "unknown argument: $argument (try -Help)"
            }
        }

        if ($env:OS -ne 'Windows_NT') {
            $idCommand = Get-Command id -ErrorAction SilentlyContinue
            if ($idCommand) {
                $rootUid = (& id -u 2>$null | Out-String).Trim()
                if ($rootUid -eq '0') {
                    if ($env:HOLYGRAVITY_SETUP_ALLOW_ROOT -ne '1') {
                        throw 'Refusing to run as root. Run setup.ps1 as the user who will own the workspace, or set HOLYGRAVITY_SETUP_ALLOW_ROOT=1 if you accept root-owned files.'
                    }
                    Write-Warn 'Running as root; bind-mount roots and .env may be root-owned.'
                }
            }
        }

        $repoRoot = Get-RepoRoot

        if (-not $repoRoot) {
            if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
                throw 'git is required to clone the repository. Install it, or run setup.ps1 from a checkout.'
            }

            $target = $SetupDir
            if (Test-Path -LiteralPath (Join-Path $target '.git')) {
                $origin = (& git -C $target remote get-url origin 2>$null | Out-String).Trim()
                if ($origin -notlike '*holygravity*') {
                    throw "$target is a git checkout but not HolyGravity (origin: $origin). Set HOLYGRAVITY_SETUP_DIR."
                }
                Write-Info "Using existing checkout: $target"
            } elseif ((Test-Path -LiteralPath $target) -and
                (Get-ChildItem -LiteralPath $target -Force | Select-Object -First 1)) {
                throw "$target exists and is not a HolyGravity checkout. Set HOLYGRAVITY_SETUP_DIR to an empty or new directory."
            } else {
                Write-Info "Cloning $RepoUrl ($SetupRef) into $target"
                & git clone --depth 1 --branch $SetupRef $RepoUrl $target
                if ($LASTEXITCODE -ne 0) {
                    throw 'git clone failed'
                }
            }
            $repoRoot = (Resolve-Path -LiteralPath $target).Path
        }

        Push-Location $repoRoot
        $pushed = $true
        Write-Info "Repository root: $repoRoot"

        if ($SetupStart -eq '1') {
            if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
                throw 'Docker is not installed. Install Docker Engine or Docker Desktop: https://docs.docker.com/engine/install/'
            }
            & docker compose version *> $null
            if ($LASTEXITCODE -ne 0) {
                throw 'Docker Compose v2 is required. Install it: https://docs.docker.com/compose/install/'
            }
            & docker info *> $null
            if ($LASTEXITCODE -ne 0) {
                throw 'The Docker daemon is not reachable. Start Docker Desktop or the docker service.'
            }
        }

        $version = (Get-Content -LiteralPath 'VERSION' -Raw).Trim()
        if ([string]::IsNullOrWhiteSpace($version)) {
            throw 'VERSION is empty'
        }
        $image = "${ImageRepo}:$version"

        $createdEnv = $false
        if (-not (Test-Path -LiteralPath '.env')) {
            Copy-Item -LiteralPath '.env.example' -Destination '.env'
            $createdEnv = $true
        }

        if ($createdEnv) {
            # Keep the documented default terminal password instead of
            # generating one. Users who expose the terminal should replace it.
            Set-EnvValue -Path '.env' -Key 'TTYD_PASSWORD' -Value 'mdmt'
            Set-EnvValue -Path '.env' -Key 'POSTGRES_PASSWORD' -Value (New-HexSecret)
            Set-EnvValue -Path '.env' -Key 'PUID' -Value '1000'
            Set-EnvValue -Path '.env' -Key 'PGID' -Value '1000'
            Set-EnvValue -Path '.env' -Key 'HOLYGRAVITY_IMAGE' -Value $image
            Write-Info 'Wrote .env with the default TTYD_PASSWORD=mdmt and a generated POSTGRES_PASSWORD'
        } else {
            $existingPassword = Get-EnvValue -Path '.env' -Key 'TTYD_PASSWORD' -Default 'mdmt'
            if ([string]::IsNullOrEmpty($existingPassword) -or $existingPassword -eq 'mdmt') {
                Write-Warn 'Existing .env uses the public default TTYD_PASSWORD. Change it before exposing the terminal.'
            }
            $existingImage = Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_IMAGE' -Default 'holygravity:local'
            if ($SetupBuild -ne '1' -and ($existingImage -eq 'holygravity:local' -or $existingImage -eq '')) {
                Write-Warn "Existing .env pins HOLYGRAVITY_IMAGE=$existingImage, so the pull uses the local tag. Delete .env or set HOLYGRAVITY_IMAGE=$image to pull the published image."
            }
            Write-Info 'Using existing .env (left unchanged)'
        }

        Write-Info 'Creating bind-mount roots:'
        New-MountRoot -RepoRoot $repoRoot -Relative (Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_WORKSPACE' -Default './workspace') -Credential $false
        $agentDir = Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_AGENT_DIR' -Default 'gemini'
        if ($agentDir -match '[\\/]' -or $agentDir -eq '.' -or $agentDir -eq '..') {
            New-MountRoot -RepoRoot $repoRoot -Relative $agentDir -Credential $true
        } else {
            Write-Info "  Docker named volume: $agentDir"
        }
        New-MountRoot -RepoRoot $repoRoot -Relative (Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_TERMINAL_STATE' -Default './data/terminal') -Credential $false
        New-MountRoot -RepoRoot $repoRoot -Relative (Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_GH_CONFIG_DIR' -Default './data/gh') -Credential $true
        New-MountRoot -RepoRoot $repoRoot -Relative (Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_GLAB_CONFIG_DIR' -Default './data/glab') -Credential $true
        New-MountRoot -RepoRoot $repoRoot -Relative (Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_BDATA_CONFIG_DIR' -Default './data/bdata') -Credential $true

        $composeFile = 'docker-compose.yaml'
        if ($SetupCompose -eq 'full') {
            $composeFile = 'docker-compose.full.yaml'
        }

        if ($SetupStart -eq '1') {
            if ($SetupBuild -eq '1') {
                Write-Info 'Building the image locally'
                & docker compose -f $composeFile up -d --build
                if ($LASTEXITCODE -ne 0) {
                    throw "docker compose up failed (exit $LASTEXITCODE)"
                }
            } else {
                Write-Info "Pulling $image"
                & docker compose -f $composeFile pull holygravity
                if ($LASTEXITCODE -eq 0) {
                    & docker compose -f $composeFile up -d
                    if ($LASTEXITCODE -ne 0) {
                        throw "docker compose up failed (exit $LASTEXITCODE)"
                    }
                } else {
                    Write-Warn 'Pull failed; building the image locally instead.'
                    & docker compose -f $composeFile up -d --build
                    if ($LASTEXITCODE -ne 0) {
                        throw "docker compose build failed (exit $LASTEXITCODE)"
                    }
                }
            }
            & docker compose -f $composeFile ps
        }

        $port = Get-EnvValue -Path '.env' -Key 'HOLYGRAVITY_TERMINAL_PORT' -Default '7681'
        $password = Get-EnvValue -Path '.env' -Key 'TTYD_PASSWORD' -Default 'mdmt'

        Write-Host ''
        Write-Info 'HolyGravity is ready.'
        Write-Host "  URL:      http://127.0.0.1:${port}"
        Write-Host "  Password: $password"
        Write-Host ''
        Write-Host "Next: open http://127.0.0.1:${port}/agy and choose '1. Google OAuth'."
    } catch {
        Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
        $exitCode = 1
    } finally {
        if ($pushed) {
            Pop-Location
        }
    }

    if ($IsFile -and $exitCode -ne 0) {
        exit $exitCode
    }
} -ScriptArgs $args -IsFile ([bool]$PSCommandPath) -ScriptRoot $PSScriptRoot
