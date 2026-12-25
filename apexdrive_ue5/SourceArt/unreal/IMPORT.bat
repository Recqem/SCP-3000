@echo off
setlocal EnableExtensions
rem Imports the cars into ApexDriveCars.uproject and opens it.
rem Usage: IMPORT.bat   or   IMPORT.bat "D:\Epic\UE_5.7"
cd /d "%~dp0"
set "UE=%~1"
if not defined UE for %%V in (5.7 5.6 5.5) do if not defined UE call :find %%V
if not defined UE (
  echo Unreal Engine 5.5 - 5.7 was not found.
  echo Run: IMPORT.bat "path to the engine", for example IMPORT.bat "D:\Epic\UE_5.7"
  pause
  exit /b 1
)
set "EDITOR=%UE%\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%EDITOR%" (
  echo Not found: %EDITOR%
  pause
  exit /b 1
)
if exist "Import_Report.txt" del "Import_Report.txt"
echo Engine: %UE%
echo Importing. The first run can take a long time. Do not close the editor window.
start "" /wait "%EDITOR%" "%~dp0ApexDriveCars.uproject" -ExecutePythonScript="%~dp0Content\Python\import_all.py"
if not exist "Import_Report.txt" (
  echo The import did not run. See Saved\Logs\ApexDriveCars.log
  pause
  exit /b 1
)
type "Import_Report.txt"
findstr /b /c:"RESULT: OK" "Import_Report.txt" >nul || (
  echo Import failed. Send Import_Report.txt and Saved\Logs\ApexDriveCars.log
  pause
  exit /b 1
)
start "" "%EDITOR%" "%~dp0ApexDriveCars.uproject"
exit /b 0

:find
for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\EpicGames\Unreal Engine\%1" /v InstalledDirectory 2^>nul ^| find "InstalledDirectory"') do if exist "%%B\Engine\Binaries\Win64\UnrealEditor.exe" set "UE=%%B"
exit /b 0
