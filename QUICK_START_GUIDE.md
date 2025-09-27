# QUICK START GUIDE - Repository Consolidation

## 🚀 IMMEDIATE DEPLOYMENT (5 Minutes)

### Step 1: Set GitHub Token (Required)
```cmd
set GITHUB_TOKEN=ghp_your_personal_access_token_here
```

### Step 2: Run Deployment (Choose One)

#### Option A: Simple Batch Script
```cmd
cd C:\AI_Orchestration
deploy_consolidation.bat
```

#### Option B: PowerShell Script  
```powershell
cd C:\AI_Orchestration
.\deploy_consolidation.ps1
```

#### Option C: Python Direct
```cmd
cd C:\AI_Orchestration
python deploy_repository_consolidation.py
```

### Step 3: Verify Success
- Check new repository at: `C:\AI_Orchestration_Consolidated`
- Verify GitHub repository created (if token provided)
- Review log file in: `C:\AI_Orchestration\logs\`

---

## 📋 PRE-DEPLOYMENT CHECKLIST

```
□ Python 3.9+ installed
□ Git installed  
□ 10 GB free disk space
□ GitHub account created
□ Personal Access Token generated
□ Current work backed up
```

---

## 🔧 COMMON COMMANDS

### Check Readiness
```python
python validate_deployment_readiness.py
```

### Manual GitHub Setup
```python
python github_synchronization_engine.py --setup
```

### Sync Repository
```python
python github_synchronization_engine.py --sync
```

### Check Status
```python
python system_status_check.py
```

---

## ⚡ TROUBLESHOOTING

| Problem | Solution |
|---------|----------|
| Python not found | Install from python.org or add to PATH |
| Git not found | Install from git-scm.com |
| GitHub token invalid | Create new token at github.com/settings/tokens |
| Permission denied | Run as Administrator |
| Target exists | Delete C:\AI_Orchestration_Consolidated or use --force |

---

## 📁 KEY FILES

- `deploy_consolidation.bat` - Windows batch deployment
- `deploy_consolidation.ps1` - PowerShell deployment  
- `deploy_repository_consolidation.py` - Python orchestrator
- `repository_consolidation_engine.py` - Migration engine
- `github_synchronization_engine.py` - GitHub sync
- `config/github_sync.yaml` - Configuration

---

## 🆘 NEED HELP?

1. Check deployment log: `C:\AI_Orchestration\logs\deployment_*.log`
2. Run validation: `python validate_deployment_readiness.py`
3. Review documentation: `docs/guides/implementation_guide.md`
4. Check system status: `python system_status_check.py`

---

## ✅ SUCCESS INDICATORS

- ✓ "DEPLOYMENT COMPLETE" message
- ✓ New repository at C:\AI_Orchestration_Consolidated
- ✓ Git repository initialized
- ✓ GitHub repository visible online (if configured)
- ✓ All tests passing

---

**Last Updated**: 2024-12-27
**Version**: 1.0.0
**Status**: READY FOR DEPLOYMENT
