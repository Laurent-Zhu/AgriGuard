# Scripts

PowerShell helper scripts for local development.

## Setup

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\setup-dev.ps1
```

## Common commands

Start backend:

```powershell
.\scripts\start-backend.ps1
```

Start frontend:

```powershell
.\scripts\start-frontend.ps1
```

Initialize local database and demo accounts:

```powershell
.\scripts\sync-db.ps1
```

Switch recognition mode:

```powershell
.\scripts\toggle-recognition-mode.ps1 -Mode status
.\scripts\toggle-recognition-mode.ps1 -Mode mock
.\scripts\toggle-recognition-mode.ps1 -Mode real
```
