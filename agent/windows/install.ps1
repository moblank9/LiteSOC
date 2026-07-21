#Requires -RunAsAdministrator
<#
.SYNOPSIS
    LiteSOC Windows Agent Installer

.DESCRIPTION
    Installs the LiteSOC security agent as a Windows Service.
    Checks admin privileges, installs dependencies, registers the service,
    configures firewall rules, and starts the service.

.PARAMETER AgentDir
    Path where agent files are located. Defaults to script directory.

.PARAMETER ServerUrl
    URL of the LiteSOC backend server.

.PARAMETER ApiKey
    API key for authentication with the backend server.

.PARAMETER PythonPath
    Path to Python executable. Auto-detected if not specified.

.EXAMPLE
    .\install.ps1 -ServerUrl "http://litesoc-server:8000" -ApiKey "your-api-key"

.EXAMPLE
    .\install.ps1 -AgentDir "C:\agents\litesoc" -ServerUrl "http://10.0.0.1:8000"
#>

param(
    [string]$AgentDir = $PSScriptRoot,
    [string]$ServerUrl = "http://localhost:8000",
    [string]$ApiKey = "",
    [string]$PythonPath = "",
    [switch]$Uninstall,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$ServiceName = "LiteSOCAgent"
$ServiceDisplayName = "LiteSOC Security Agent"
$ServiceDescription = "LiteSOC endpoint detection and response agent for Windows."
$FirewallRuleIn = "LiteSOC Agent - Inbound"
$FirewallRuleOut = "LiteSOC Agent - Outbound"

function Write-Header {
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host "    LiteSOC Windows Agent Installer" -ForegroundColor Cyan
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host ""
}

function Test-AdminPrivileges {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Find-Python {
    $pythonCommands = @("python", "python3", "py")

    foreach ($cmd in $pythonCommands) {
        try {
            $result = & $cmd --version 2>&1
            if ($result -match "Python 3\.") {
                $fullPath = (Get-Command $cmd -ErrorAction SilentlyContinue).Source
                if ($fullPath) {
                    return $fullPath
                }
            }
        } catch {
            continue
        }
    }

    $commonPaths = @(
        "C:\Python3*\python.exe",
        "C:\Program Files\Python3*\python.exe",
        "C:\Program Files (x86)\Python3*\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe",
        "$env:APPDATA\Local\Programs\Python\Python3*\python.exe"
    )

    foreach ($pattern in $commonPaths) {
        $matches = Get-Item $pattern -ErrorAction SilentlyContinue | Sort-Object Name -Descending
        if ($matches) {
            return $matches[0].FullName
        }
    }

    return $null
}

function Install-PythonDependencies {
    param([string]$PythonExe)

    Write-Host "[*] Installing Python dependencies..." -ForegroundColor Yellow

    $requirementsPath = Join-Path $AgentDir "requirements.txt"
    if (-not (Test-Path $requirementsPath)) {
        Write-Host "[!] requirements.txt not found at: $requirementsPath" -ForegroundColor Red
        throw "requirements.txt not found"
    }

    $pipArgs = @("-m", "pip", "install", "--upgrade", "pip")
    & $PythonExe @pipArgs 2>&1 | Out-Null

    $installArgs = @("-m", "pip", "install", "-r", $requirementsPath)
    $output = & $PythonExe @installArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[!] Failed to install Python dependencies" -ForegroundColor Red
        Write-Host $output -ForegroundColor Red
        throw "pip install failed"
    }

    Write-Host "[+] Python dependencies installed successfully" -ForegroundColor Green
}

function Update-AgentConfig {
    param(
        [string]$ServerUrl,
        [string]$ApiKey
    )

    $configPath = Join-Path $AgentDir "config.yaml"
    if (-not (Test-Path $configPath)) {
        Write-Host "[!] config.yaml not found at: $configPath" -ForegroundColor Red
        return
    }

    Write-Host "[*] Updating agent configuration..." -ForegroundColor Yellow

    $content = Get-Content $configPath -Raw

    if ($ServerUrl) {
        $content = $content -replace 'url:\s*"[^"]*"', "url: `"$ServerUrl`""
    }

    if ($ApiKey) {
        $content = $content -replace 'api_key:\s*"[^"]*"', "api_key: `"$ApiKey`""
    }

    Set-Content -Path $configPath -Value $content -Encoding UTF8
    Write-Host "[+] Agent configuration updated" -ForegroundColor Green
}

function Register-WindowsService {
    param([string]$PythonExe)

    Write-Host "[*] Registering Windows service..." -ForegroundColor Yellow

    $existingService = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($existingService) {
        if ($Force) {
            Write-Host "[*] Stopping existing service..." -ForegroundColor Yellow
            Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
            sc.exe delete $ServiceName | Out-Null
            Start-Sleep -Seconds 2
        } else {
            Write-Host "[!] Service '$ServiceName' already exists. Use -Force to overwrite." -ForegroundColor Red
            return
        }
    }

    $agentScript = Join-Path $AgentDir "agent.py"
    if (-not (Test-Path $agentScript)) {
        Write-Host "[!] agent.py not found at: $agentScript" -ForegroundColor Red
        throw "agent.py not found"
    }

    $serviceArgs = @(
        $agentScript,
        "install"
    )

    $env:PYTHONPATH = $AgentDir
    & $PythonExe @serviceArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[!] Failed to register Windows service" -ForegroundColor Red
        throw "Service registration failed"
    }

    Write-Host "[+] Windows service registered successfully" -ForegroundColor Green
}

function New-FirewallRules {
    Write-Host "[*] Configuring firewall rules..." -ForegroundColor Yellow

    $existingIn = Get-NetFirewallRule -DisplayName $FirewallRuleIn -ErrorAction SilentlyContinue
    if ($existingIn) {
        Remove-NetFirewallRule -DisplayName $FirewallRuleIn -ErrorAction SilentlyContinue
    }

    $existingOut = Get-NetFirewallRule -DisplayName $FirewallRuleOut -ErrorAction SilentlyContinue
    if ($existingOut) {
        Remove-NetFirewallRule -DisplayName $FirewallRuleOut -ErrorAction SilentlyContinue
    }

    try {
        New-NetFirewallRule `
            -DisplayName $FirewallRuleIn `
            -Direction Inbound `
            -Action Allow `
            -Protocol TCP `
            -LocalPort 8000 `
            -Description "Allow inbound connections for LiteSOC agent" `
            -ErrorAction Stop | Out-Null

        New-NetFirewallRule `
            -DisplayName $FirewallRuleOut `
            -Direction Outbound `
            -Action Allow `
            -Protocol TCP `
            -RemotePort 8000 `
            -Description "Allow outbound connections for LiteSOC agent" `
            -ErrorAction Stop | Out-Null

        Write-Host "[+] Firewall rules configured" -ForegroundColor Green
    } catch {
        Write-Host "[!] Failed to create firewall rules: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "[*] Attempting with netsh..." -ForegroundColor Yellow

        try {
            netsh advfirewall firewall add rule name="$FirewallRuleIn" dir=in action=allow protocol=TCP localport=8000 2>&1 | Out-Null
            netsh advfirewall firewall add rule name="$FirewallRuleOut" dir=out action=allow protocol=TCP remoteport=8000 2>&1 | Out-Null
            Write-Host "[+] Firewall rules configured via netsh" -ForegroundColor Green
        } catch {
            Write-Host "[!] Could not configure firewall rules. Manual configuration may be needed." -ForegroundColor Yellow
        }
    }
}

function Start-LiteSOCAgent {
    Write-Host "[*] Starting LiteSOC Agent service..." -ForegroundColor Yellow

    try {
        Start-Service -Name $ServiceName -ErrorAction Stop
        Start-Sleep -Seconds 3
        $service = Get-Service -Name $ServiceName

        if ($service.Status -eq "Running") {
            Write-Host "[+] LiteSOC Agent service is running" -ForegroundColor Green
        } else {
            Write-Host "[!] Service started but status is: $($service.Status)" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "[!] Failed to start service: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "[*] You can start it manually with: Start-Service -Name '$ServiceName'" -ForegroundColor Yellow
    }
}

function Get-ServiceStatus {
    Write-Host ""
    Write-Host "[*] Service Status:" -ForegroundColor Yellow
    $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($service) {
        Write-Host "    Name:        $($service.Name)" -ForegroundColor White
        Write-Host "    Display:     $($service.DisplayName)" -ForegroundColor White
        Write-Host "    Status:      $($service.Status)" -ForegroundColor $(if ($service.Status -eq "Running") { "Green" } else { "Red" })
        Write-Host "    Start Type:  $($service.StartType)" -ForegroundColor White
    } else {
        Write-Host "    Service not found" -ForegroundColor Red
    }

    $eventLog = Get-EventLog -LogName Application -Source $ServiceName -Newest 3 -ErrorAction SilentlyContinue
    if ($eventLog) {
        Write-Host ""
        Write-Host "[*] Recent Event Log Entries:" -ForegroundColor Yellow
        foreach ($entry in $eventLog) {
            Write-Host "    [$($entry.EntryType)] $($entry.TimeGenerated): $($entry.Message.Substring(0, [Math]::Min(100, $entry.Message.Length)))" -ForegroundColor White
        }
    }
    Write-Host ""
}

function Uninstall-Agent {
    Write-Host "[*] Uninstalling LiteSOC Agent..." -ForegroundColor Yellow

    $existingService = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($existingService) {
        Write-Host "[*] Stopping service..." -ForegroundColor Yellow
        Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2

        Write-Host "[*] Removing service..." -ForegroundColor Yellow
        sc.exe delete $ServiceName | Out-Null
        Write-Host "[+] Service removed" -ForegroundColor Green
    }

    try {
        Remove-NetFirewallRule -DisplayName $FirewallRuleIn -ErrorAction SilentlyContinue
        Remove-NetFirewallRule -DisplayName $FirewallRuleOut -ErrorAction SilentlyContinue
        netsh advfirewall firewall delete rule name="$FirewallRuleIn" 2>&1 | Out-Null
        netsh advfirewall firewall delete rule name="$FirewallRuleOut" 2>&1 | Out-Null
        Write-Host "[+] Firewall rules removed" -ForegroundColor Green
    } catch {
        Write-Host "[!] Could not remove firewall rules" -ForegroundColor Yellow
    }

    Write-Host "[+] LiteSOC Agent uninstalled" -ForegroundColor Green
}

function Show-PostInstallInfo {
    param([string]$ServerUrl)

    Write-Host ""
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host "    Installation Complete" -ForegroundColor Green
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Service Name:  $ServiceName" -ForegroundColor White
    Write-Host "  Agent Dir:     $AgentDir" -ForegroundColor White
    Write-Host "  Server URL:    $ServerUrl" -ForegroundColor White
    Write-Host ""
    Write-Host "  Useful Commands:" -ForegroundColor Yellow
    Write-Host "    Start:   Start-Service -Name '$ServiceName'" -ForegroundColor White
    Write-Host "    Stop:    Stop-Service -Name '$ServiceName'" -ForegroundColor White
    Write-Host "    Status:  Get-Service -Name '$ServiceName'" -ForegroundColor White
    Write-Host "    Logs:    Get-EventLog -LogName Application -Source '$ServiceName'" -ForegroundColor White
    Write-Host "    Console: python agent.py console" -ForegroundColor White
    Write-Host "    Uninstall: .\install.ps1 -Uninstall" -ForegroundColor White
    Write-Host ""
}

try {
    Write-Header

    if ($Uninstall) {
        Uninstall-Agent
        exit 0
    }

    Write-Host "[*] Checking administrator privileges..." -ForegroundColor Yellow
    if (-not (Test-AdminPrivileges)) {
        Write-Host "[!] This script must be run as Administrator" -ForegroundColor Red
        Write-Host "    Right-click PowerShell and select 'Run as administrator'" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "[+] Running with administrator privileges" -ForegroundColor Green

    Write-Host "[*] Verifying agent directory: $AgentDir" -ForegroundColor Yellow
    if (-not (Test-Path $AgentDir)) {
        Write-Host "[!] Agent directory not found: $AgentDir" -ForegroundColor Red
        exit 1
    }

    $requiredFiles = @("agent.py", "collector.py", "log_monitor.py", "registry_monitor.py", "config.yaml", "requirements.txt")
    foreach ($file in $requiredFiles) {
        $filePath = Join-Path $AgentDir $file
        if (-not (Test-Path $filePath)) {
            Write-Host "[!] Required file not found: $file" -ForegroundColor Red
            exit 1
        }
    }
    Write-Host "[+] All required files found" -ForegroundColor Green

    Write-Host "[*] Detecting Python installation..." -ForegroundColor Yellow
    $pythonExe = $PythonPath
    if (-not $pythonExe) {
        $pythonExe = Find-Python
    }

    if (-not $pythonExe) {
        Write-Host "[!] Python 3 not found. Please install Python 3.8+ and add it to PATH" -ForegroundColor Red
        Write-Host "    Download: https://www.python.org/downloads/" -ForegroundColor Yellow
        exit 1
    }

    if (-not (Test-Path $pythonExe)) {
        Write-Host "[!] Python executable not found at: $pythonExe" -ForegroundColor Red
        exit 1
    }

    $pythonVersion = & $pythonExe --version 2>&1
    Write-Host "[+] Found Python: $pythonExe ($pythonVersion)" -ForegroundColor Green

    Install-PythonDependencies -PythonExe $pythonExe

    Update-AgentConfig -ServerUrl $ServerUrl -ApiKey $ApiKey

    New-FirewallRules

    Register-WindowsService -PythonExe $pythonExe

    Start-LiteSOCAgent

    Get-ServiceStatus

    Show-PostInstallInfo -ServerUrl $ServerUrl

} catch {
    Write-Host ""
    Write-Host "[!] Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "    Stack trace: $($_.ScriptStackTrace)" -ForegroundColor DarkRed
    exit 1
}
