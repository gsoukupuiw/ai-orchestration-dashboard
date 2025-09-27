@echo off
REM ==============================================================================
REM AI Orchestration System - Repository Consolidation Deployment Script
REM ==============================================================================
REM Purpose: Execute repository consolidation and GitHub integration
REM Prerequisites: Python 3.9+, Git, GitHub token
REM ==============================================================================

echo ==============================================================================
echo AI ORCHESTRATION SYSTEM - REPOSITORY CONSOLIDATION
echo ==============================================================================
echo.

REM Set variables
set SOURCE_PATH=C:\AI_Orchestration
set TARGET_PATH=C:\AI_Orchestration_Consolidated
set BACKUP_PATH=C:\AI_Orchestration_Backups
set TIMESTAMP=%DATE:~-4%%DATE:~3,2%%DATE:~0,2%_%TIME:~0,2%%TIME:~3,2%%TIME:~6,2%
set TIMESTAMP=%TIMESTAMP: =0%
set LOG_FILE=%SOURCE_PATH%\logs\deployment_%TIMESTAMP%.log

REM Create log directory
if not exist "%SOURCE_PATH%\logs" mkdir "%SOURCE_PATH%\logs"

echo Starting deployment at %DATE% %TIME% >> "%LOG_FILE%" 2>&1
echo.

REM ==============================================================================
REM PHASE 1: Environment Check
REM ==============================================================================
echo [Phase 1] Checking environment...
echo ==============================

REM Check Python
echo Checking Python installation...
python --version >> "%LOG_FILE%" 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.9+ from https://www.python.org/
    pause
    exit /b 1
) else (
    echo [OK] Python is installed
    python --version
)

REM Check Git
echo Checking Git installation...
git --version >> "%LOG_FILE%" 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Git is not installed or not in PATH
    echo Please install Git from https://git-scm.com/
    pause
    exit /b 1
) else (
    echo [OK] Git is installed
    git --version
)

REM Check source directory
echo Checking source directory...
if exist "%SOURCE_PATH%" (
    echo [OK] Source directory exists: %SOURCE_PATH%
) else (
    echo ERROR: Source directory not found: %SOURCE_PATH%
    pause
    exit /b 1
)

echo.

REM ==============================================================================
REM PHASE 2: Create Backup
REM ==============================================================================
echo [Phase 2] Creating backup...
echo ==============================

set BACKUP_DIR=%BACKUP_PATH%\backup_%TIMESTAMP%
echo Creating backup at: %BACKUP_DIR%

if not exist "%BACKUP_PATH%" mkdir "%BACKUP_PATH%"

echo Copying files... This may take several minutes...
xcopy "%SOURCE_PATH%" "%BACKUP_DIR%" /E /I /H /Y /Q >> "%LOG_FILE%" 2>&1

if %ERRORLEVEL% NEQ 0 (
    echo WARNING: Backup may be incomplete. Check log for details.
) else (
    echo [OK] Backup created successfully
)

echo.

REM ==============================================================================
REM PHASE 3: Install Dependencies
REM ==============================================================================
echo [Phase 3] Installing Python dependencies...
echo ==============================

echo Installing required packages...
pip install gitpython pyyaml toml pydantic httpx docker psutil pygithub keyring cryptography >> "%LOG_FILE%" 2>&1

if %ERRORLEVEL% NEQ 0 (
    echo WARNING: Some packages may have failed to install. Check log for details.
) else (
    echo [OK] Dependencies installed
)

echo.

REM ==============================================================================
REM PHASE 4: Execute Consolidation
REM ==============================================================================
echo [Phase 4] Executing repository consolidation...
echo ==============================

REM Check if target exists
if exist "%TARGET_PATH%" (
    echo WARNING: Target directory already exists: %TARGET_PATH%
    echo.
    choice /C YN /M "Do you want to continue anyway"
    if errorlevel 2 (
        echo Deployment cancelled by user
        pause
        exit /b 0
    )
)

REM Check if main deployment script exists
if exist "%SOURCE_PATH%\deploy_repository_consolidation.py" (
    echo Running consolidation script...
    cd /d "%SOURCE_PATH%"
    python deploy_repository_consolidation.py --source "%SOURCE_PATH%" --target "%TARGET_PATH%" >> "%LOG_FILE%" 2>&1
    
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: Consolidation failed. Check log for details: %LOG_FILE%
        echo.
        echo Attempting rollback...
        if exist "%TARGET_PATH%" rmdir /S /Q "%TARGET_PATH%"
        pause
        exit /b 1
    ) else (
        echo [OK] Repository consolidated successfully
    )
) else (
    echo WARNING: Main deployment script not found
    echo Creating basic repository structure...
    
    REM Create basic structure manually
    mkdir "%TARGET_PATH%"
    mkdir "%TARGET_PATH%\src"
    mkdir "%TARGET_PATH%\tests"
    mkdir "%TARGET_PATH%\docs"
    mkdir "%TARGET_PATH%\config"
    mkdir "%TARGET_PATH%\scripts"
    
    REM Copy essential files
    if exist "%SOURCE_PATH%\*.py" xcopy "%SOURCE_PATH%\*.py" "%TARGET_PATH%\src\" /Y >> "%LOG_FILE%" 2>&1
    if exist "%SOURCE_PATH%\requirements.txt" copy "%SOURCE_PATH%\requirements.txt" "%TARGET_PATH%\" >> "%LOG_FILE%" 2>&1
    if exist "%SOURCE_PATH%\README.md" copy "%SOURCE_PATH%\README.md" "%TARGET_PATH%\" >> "%LOG_FILE%" 2>&1
    
    echo [OK] Basic structure created
)

echo.

REM ==============================================================================
REM PHASE 5: Initialize Git Repository
REM ==============================================================================
echo [Phase 5] Initializing Git repository...
echo ==============================

cd /d "%TARGET_PATH%"

REM Check if already a git repo
if exist ".git" (
    echo [OK] Git repository already initialized
) else (
    echo Initializing new Git repository...
    git init >> "%LOG_FILE%" 2>&1
    
    REM Create .gitignore if not exists
    if not exist ".gitignore" (
        echo Creating .gitignore...
        echo __pycache__/ > .gitignore
        echo *.pyc >> .gitignore
        echo .venv/ >> .gitignore
        echo venv/ >> .gitignore
        echo .env >> .gitignore
        echo *.log >> .gitignore
        echo .coverage >> .gitignore
        echo htmlcov/ >> .gitignore
        echo dist/ >> .gitignore
        echo build/ >> .gitignore
        echo *.egg-info/ >> .gitignore
    )
    
    git add . >> "%LOG_FILE%" 2>&1
    git commit -m "Initial repository consolidation" >> "%LOG_FILE%" 2>&1
    
    echo [OK] Git repository initialized
)

echo.

REM ==============================================================================
REM PHASE 6: GitHub Configuration (Optional)
REM ==============================================================================
echo [Phase 6] GitHub Configuration
echo ==============================

if "%GITHUB_TOKEN%"=="" (
    echo GitHub token not set in environment
    echo.
    echo To configure GitHub integration:
    echo   1. Create a Personal Access Token at: https://github.com/settings/tokens
    echo   2. Set environment variable: set GITHUB_TOKEN=your_token_here
    echo   3. Run: python github_synchronization_engine.py --setup
    echo.
) else (
    echo GitHub token detected
    echo.
    choice /C YN /M "Do you want to setup GitHub repository now"
    if errorlevel 2 (
        echo GitHub setup skipped. You can configure it later.
    ) else (
        if exist "%SOURCE_PATH%\github_synchronization_engine.py" (
            cd /d "%TARGET_PATH%"
            python "%SOURCE_PATH%\github_synchronization_engine.py" --local-repo "%TARGET_PATH%" --setup >> "%LOG_FILE%" 2>&1
            
            if %ERRORLEVEL% EQU 0 (
                echo [OK] GitHub repository configured
            ) else (
                echo WARNING: GitHub setup encountered issues. Check log for details.
            )
        ) else (
            echo WARNING: GitHub synchronization script not found
        )
    )
)

echo.

REM ==============================================================================
REM COMPLETION
REM ==============================================================================
echo ==============================================================================
echo DEPLOYMENT COMPLETE
echo ==============================================================================
echo.
echo Repository consolidated to: %TARGET_PATH%
echo Backup saved to: %BACKUP_DIR%
echo Log file: %LOG_FILE%
echo.
echo Next steps:
echo   1. Navigate to: %TARGET_PATH%
echo   2. Review the consolidated structure
echo   3. Configure GitHub integration if not done
echo   4. Run tests to verify functionality
echo.

REM Open target directory in Explorer
choice /C YN /M "Do you want to open the consolidated repository in Explorer"
if errorlevel 1 (
    start "" "%TARGET_PATH%"
)

echo.
pause
