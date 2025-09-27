<#
Purpose: Launch the real-time monitoring dashboard implemented in monitoring\dashboard.py.
Responsibilities: Ensure the project virtual environment is present, verify that required packages are installed, and invoke the Streamlit entrypoint with a fully-qualified path so the app works regardless of current directory.
Key Dependencies: Python virtual environment located at .venv, pip package manager, Streamlit 1.38.0, Plotly 5.22.0, pandas, psutil, and the project requirements manifest.
Interfaces: Provides a PowerShell command-line interface with parameters for dependency installation and port selection. Invokes Python module execution using the virtual environment interpreter.
Invariants: Does not modify project source files; assumes requirements.txt accurately reflects runtime dependencies. Must only execute within a Windows host with PowerShell 5+.
Assumptions: Caller has already created the virtual environment via python -m venv .venv. Network connectivity is available when installing packages. Monitoring/dashboard.py exists.
Known Limitations: Does not manage Prometheus or backend services; handles only local dashboard execution. Does not pin pip cache location. If run without the virtual environment present, the script exits with an error.
#>

[CmdletBinding()]
param(
    [string]$Port = '8501',
    [switch]$InstallAllRequirements,
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'

function Write-Status {
    param([string]$Message)
    if (-not $Quiet) {
        Write-Host "[dashboard] $Message"
    }
}

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    throw "Virtual environment not found at $venvPython. Run 'python -m venv .venv' from $projectRoot."
}

$requirementsPath = Join-Path $projectRoot 'requirements.txt'
if ($InstallAllRequirements) {
    if (-not (Test-Path $requirementsPath)) {
        throw "Cannot install requirements because $requirementsPath was not found."
    }
    Write-Status "Installing project requirements from requirements.txt"
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r $requirementsPath
} else {
    $packages = @('streamlit==1.38.0','plotly==5.22.0','pandas>=2.2.0','psutil>=6.0.0')
    foreach ($package in $packages) {
        $name = $package.Split('=')[0]
        & $venvPython -m pip show $name 2>$null
        if ($LASTEXITCODE -ne 0) {
            Write-Status "Installing prerequisite package $package"
            & $venvPython -m pip install $package
        }
    }
}

$dashboardPath = Join-Path $projectRoot 'monitoring\dashboard.py'
if (-not (Test-Path $dashboardPath)) {
    throw "Dashboard module missing at $dashboardPath."
}

Write-Status "Launching dashboard on port $Port"
$arguments = @('-m', 'streamlit', 'run', $dashboardPath, '--server.port', $Port)
Set-Location $projectRoot
& $venvPython $arguments
*** End Patch