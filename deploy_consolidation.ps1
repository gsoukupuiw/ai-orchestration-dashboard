# ==============================================================================
# AI Orchestration System - Repository Consolidation PowerShell Script
# ==============================================================================
# Purpose: Execute repository consolidation and GitHub integration
# Prerequisites: Python 3.9+, Git, GitHub token
# Usage: .\deploy_consolidation.ps1
# ==============================================================================

param(
    [string]$SourcePath = "C:\AI_Orchestration",
    [string]$TargetPath = "C:\AI_Orchestration_Consolidated",
    [string]$BackupPath = "C:\AI_Orchestration_Backups",
    [switch]$SkipBackup,
    [switch]$SkipGitHub,
    [switch]$Force
)

# Set error action preference
$ErrorActionPreference = "Stop"

# Color functions for output
function Write-Success { Write-Host $args -ForegroundColor Green }
function Write-Error { Write-Host $args -ForegroundColor Red }
function Write-Warning { Write-Host $args -ForegroundColor Yellow }
function Write-Info { Write-Host $args -ForegroundColor Cyan }

# Banner
Write-Host "=============================================================================" -ForegroundColor Blue
Write-Host "AI ORCHESTRATION SYSTEM - REPOSITORY CONSOLIDATION" -ForegroundColor Blue
Write-Host "=============================================================================" -ForegroundColor Blue
Write-Host ""

# Create timestamp
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogDir = Join-Path $SourcePath "logs"
$LogFile = Join-Path $LogDir "deployment_$Timestamp.log"

# Create log directory
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# Logging function
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $LogMessage = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$Level] $Message"
    Add-Content -Path $LogFile -Value $LogMessage
    
    switch ($Level) {
        "SUCCESS" { Write-Success $Message }
        "ERROR" { Write-Error $Message }
        "WARNING" { Write-Warning $Message }
        default { Write-Info $Message }
    }
}

# ==============================================================================
# PHASE 1: Environment Validation
# ==============================================================================
Write-Host "`n[Phase 1] Environment Validation" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

$ValidationPassed = $true

# Check Python
Write-Host "Checking Python installation... " -NoNewline
try {
    $pythonVersion = python --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Success "OK"
        Write-Log "Python installed: $pythonVersion" "SUCCESS"
        Write-Host "  Version: $pythonVersion"
    } else {
        throw "Python not found"
    }
} catch {
    Write-Error "FAILED"
    Write-Log "Python not installed or not in PATH" "ERROR"
    Write-Error "Please install Python 3.9+ from https://www.python.org/"
    $ValidationPassed = $false
}

# Check Git
Write-Host "Checking Git installation... " -NoNewline
try {
    $gitVersion = git --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Success "OK"
        Write-Log "Git installed: $gitVersion" "SUCCESS"
        Write-Host "  Version: $gitVersion"
    } else {
        throw "Git not found"
    }
} catch {
    Write-Error "FAILED"
    Write-Log "Git not installed or not in PATH" "ERROR"
    Write-Error "Please install Git from https://git-scm.com/"
    $ValidationPassed = $false
}

# Check source directory
Write-Host "Checking source directory... " -NoNewline
if (Test-Path $SourcePath) {
    $fileCount = (Get-ChildItem -Path $SourcePath -Recurse -File).Count
    Write-Success "OK"
    Write-Log "Source directory exists: $SourcePath ($fileCount files)" "SUCCESS"
    Write-Host "  Path: $SourcePath ($fileCount files)"
} else {
    Write-Error "FAILED"
    Write-Log "Source directory not found: $SourcePath" "ERROR"
    $ValidationPassed = $false
}

# Check disk space
Write-Host "Checking available disk space... " -NoNewline
$drive = Get-PSDrive -Name "C"
$freeSpaceGB = [math]::Round($drive.Free / 1GB, 2)
if ($freeSpaceGB -ge 10) {
    Write-Success "OK"
    Write-Log "Sufficient disk space: $freeSpaceGB GB" "SUCCESS"
    Write-Host "  Available: $freeSpaceGB GB"
} else {
    Write-Warning "LOW"
    Write-Log "Low disk space: $freeSpaceGB GB" "WARNING"
    Write-Warning "  Warning: Only $freeSpaceGB GB available (10 GB recommended)"
}

if (-not $ValidationPassed) {
    Write-Error "`nValidation failed. Please address the issues above."
    exit 1
}

# ==============================================================================
# PHASE 2: Backup Creation
# ==============================================================================
if (-not $SkipBackup) {
    Write-Host "`n[Phase 2] Creating Backup" -ForegroundColor Cyan
    Write-Host "=========================" -ForegroundColor Cyan
    
    $BackupDir = Join-Path $BackupPath "backup_$Timestamp"
    Write-Host "Creating backup at: $BackupDir"
    
    try {
        if (-not (Test-Path $BackupPath)) {
            New-Item -ItemType Directory -Path $BackupPath -Force | Out-Null
        }
        
        Write-Host "Copying files... This may take several minutes..."
        $copyParams = @{
            Path = $SourcePath
            Destination = $BackupDir
            Recurse = $true
            Force = $true
            ErrorAction = 'Stop'
        }
        Copy-Item @copyParams
        
        Write-Success "[OK] Backup created successfully"
        Write-Log "Backup created at $BackupDir" "SUCCESS"
    } catch {
        Write-Warning "Backup failed: $_"
        Write-Log "Backup failed: $_" "WARNING"
        
        if (-not $Force) {
            $continue = Read-Host "Continue without backup? (y/n)"
            if ($continue -ne 'y') {
                Write-Host "Deployment cancelled."
                exit 0
            }
        }
    }
} else {
    Write-Warning "Skipping backup as requested"
}

# ==============================================================================
# PHASE 3: Install Dependencies
# ==============================================================================
Write-Host "`n[Phase 3] Installing Dependencies" -ForegroundColor Cyan
Write-Host "=================================" -ForegroundColor Cyan

$requiredPackages = @(
    'gitpython',
    'pyyaml',
    'toml',
    'pydantic',
    'httpx',
    'docker',
    'psutil',
    'pygithub',
    'keyring',
    'cryptography'
)

Write-Host "Installing required Python packages..."
try {
    $pipCommand = "pip install " + ($requiredPackages -join ' ')
    Invoke-Expression $pipCommand 2>&1 | Out-File -Append $LogFile
    Write-Success "[OK] Dependencies installed"
    Write-Log "Python packages installed successfully" "SUCCESS"
} catch {
    Write-Warning "Some packages may have failed to install"
    Write-Log "Package installation issues: $_" "WARNING"
}

# ==============================================================================
# PHASE 4: Execute Repository Consolidation
# ==============================================================================
Write-Host "`n[Phase 4] Repository Consolidation" -ForegroundColor Cyan
Write-Host "===================================" -ForegroundColor Cyan

# Check if target exists
if (Test-Path $TargetPath) {
    Write-Warning "Target directory already exists: $TargetPath"
    
    if (-not $Force) {
        $overwrite = Read-Host "Do you want to overwrite? (y/n)"
        if ($overwrite -ne 'y') {
            Write-Host "Deployment cancelled."
            exit 0
        }
    }
    
    Write-Host "Removing existing target directory..."
    Remove-Item -Path $TargetPath -Recurse -Force
}

# Execute consolidation
$consolidationScript = Join-Path $SourcePath "deploy_repository_consolidation.py"

if (Test-Path $consolidationScript) {
    Write-Host "Running consolidation script..."
    try {
        Set-Location $SourcePath
        $result = python $consolidationScript --source $SourcePath --target $TargetPath 2>&1
        $result | Out-File -Append $LogFile
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "[OK] Repository consolidated successfully"
            Write-Log "Repository consolidation completed" "SUCCESS"
        } else {
            throw "Consolidation script failed"
        }
    } catch {
        Write-Error "Consolidation failed: $_"
        Write-Log "Consolidation failed: $_" "ERROR"
        
        # Attempt cleanup
        if (Test-Path $TargetPath) {
            Remove-Item -Path $TargetPath -Recurse -Force -ErrorAction SilentlyContinue
        }
        
        exit 1
    }
} else {
    Write-Warning "Consolidation script not found. Creating basic structure..."
    
    # Create basic structure manually
    $directories = @(
        "$TargetPath\src",
        "$TargetPath\tests",
        "$TargetPath\docs",
        "$TargetPath\config",
        "$TargetPath\scripts",
        "$TargetPath\monitoring"
    )
    
    foreach ($dir in $directories) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    
    # Copy essential files
    $filesToCopy = @(
        @{Source = "$SourcePath\*.py"; Destination = "$TargetPath\src\"},
        @{Source = "$SourcePath\requirements*.txt"; Destination = "$TargetPath\"},
        @{Source = "$SourcePath\README.md"; Destination = "$TargetPath\"},
        @{Source = "$SourcePath\*.toml"; Destination = "$TargetPath\"},
        @{Source = "$SourcePath\*.yaml"; Destination = "$TargetPath\config\"}
    )
    
    foreach ($file in $filesToCopy) {
        if (Test-Path $file.Source) {
            Copy-Item -Path $file.Source -Destination $file.Destination -Force
        }
    }
    
    Write-Success "[OK] Basic structure created"
}

# ==============================================================================
# PHASE 5: Initialize Git Repository
# ==============================================================================
Write-Host "`n[Phase 5] Git Repository Initialization" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Set-Location $TargetPath

if (Test-Path ".git") {
    Write-Success "[OK] Git repository already initialized"
} else {
    Write-Host "Initializing Git repository..."
    
    git init 2>&1 | Out-File -Append $LogFile
    
    # Create .gitignore if not exists
    if (-not (Test-Path ".gitignore")) {
        $gitignoreContent = @"
# Python
__pycache__/
*.py[cod]
*`$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environments
venv/
ENV/
.venv

# IDE
.vscode/
.idea/
*.swp
*.swo

# Testing
.tox/
.coverage
.coverage.*
.cache
.pytest_cache/
htmlcov/

# Logs
*.log
logs/

# Environment
.env
*.key
*.pem

# Large files
*.bin
*.gguf
*.pt
*.pth
"@
        $gitignoreContent | Out-File -FilePath ".gitignore" -Encoding UTF8
    }
    
    git add . 2>&1 | Out-File -Append $LogFile
    git config user.name "AI Orchestration System"
    git config user.email "ai-orchestration@localhost"
    git commit -m "Initial repository consolidation" 2>&1 | Out-File -Append $LogFile
    
    Write-Success "[OK] Git repository initialized"
    Write-Log "Git repository initialized" "SUCCESS"
}

# ==============================================================================
# PHASE 6: GitHub Integration
# ==============================================================================
if (-not $SkipGitHub) {
    Write-Host "`n[Phase 6] GitHub Integration" -ForegroundColor Cyan
    Write-Host "=============================" -ForegroundColor Cyan
    
    $githubToken = $env:GITHUB_TOKEN
    
    if ([string]::IsNullOrEmpty($githubToken)) {
        Write-Warning "GitHub token not found in environment"
        Write-Host "`nTo configure GitHub integration:"
        Write-Host "  1. Create a Personal Access Token at: https://github.com/settings/tokens"
        Write-Host "  2. Set environment variable: `$env:GITHUB_TOKEN = 'your_token_here'"
        Write-Host "  3. Run: python github_synchronization_engine.py --setup"
    } else {
        Write-Success "GitHub token detected"
        
        $setupGitHub = Read-Host "Do you want to setup GitHub repository now? (y/n)"
        
        if ($setupGitHub -eq 'y') {
            $githubScript = Join-Path $SourcePath "github_synchronization_engine.py"
            
            if (Test-Path $githubScript) {
                try {
                    python $githubScript --local-repo $TargetPath --setup 2>&1 | Out-File -Append $LogFile
                    
                    if ($LASTEXITCODE -eq 0) {
                        Write-Success "[OK] GitHub repository configured"
                        Write-Log "GitHub integration configured" "SUCCESS"
                    } else {
                        throw "GitHub setup failed"
                    }
                } catch {
                    Write-Warning "GitHub setup encountered issues: $_"
                    Write-Log "GitHub setup issues: $_" "WARNING"
                }
            } else {
                Write-Warning "GitHub synchronization script not found"
            }
        }
    }
} else {
    Write-Warning "Skipping GitHub integration as requested"
}

# ==============================================================================
# COMPLETION
# ==============================================================================
Write-Host "`n=============================================================================" -ForegroundColor Green
Write-Host "DEPLOYMENT COMPLETE" -ForegroundColor Green
Write-Host "=============================================================================" -ForegroundColor Green
Write-Host ""
Write-Success "Repository consolidated to: $TargetPath"
if (-not $SkipBackup) {
    Write-Success "Backup saved to: $BackupDir"
}
Write-Success "Log file: $LogFile"
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Navigate to: $TargetPath"
Write-Host "  2. Review the consolidated structure"
Write-Host "  3. Configure GitHub integration if not done"
Write-Host "  4. Run tests to verify functionality"
Write-Host "  5. Set up continuous synchronization"
Write-Host ""

# Offer to open in Explorer
$openExplorer = Read-Host "Do you want to open the consolidated repository in Explorer? (y/n)"
if ($openExplorer -eq 'y') {
    Start-Process explorer.exe $TargetPath
}

Write-Host ""
Write-Success "Deployment completed successfully!"
