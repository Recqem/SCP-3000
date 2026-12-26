@echo off
setlocal EnableExtensions
rem Builds Apex Drive on the first run, prepares materials and models, then starts the game.
rem Usage: START_GAME.bat   or   START_GAME.bat "D:\Epic\UE_5.7"
cd /d "%~dp0"
set "ROOT=%~dp0"
set "PROJECT=%~dp0ApexDrive.uproject"
set "UE=%~1"
if not defined UE for %%V in (5.7 5.6 5.5) do if not defined UE call :find %%V
if not defined UE (
  echo Unreal Engine 5.5 - 5.7 was not found.
  echo Run: START_GAME.bat "path to the engine", for example START_GAME.bat "D:\Epic\UE_5.7"
  goto :fail
)
set "EDITOR=%UE%\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%EDITOR%" (
  echo Not found: "%EDITOR%"
  goto :fail
)
echo Engine: "%UE%"

rem --- 1. C++ compiler
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="
if exist "%VSWHERE%" for /f "usebackq delims=" %%I in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%I"
if not defined VS (
  echo.
  echo The game is written in C++, so Windows needs a compiler once. It was not found.
  echo Install Visual Studio 2022 Community, it is free. Tick "Game development with C++".
  echo Or run this command and then start this file again:
  echo.
  echo winget install --id Microsoft.VisualStudio.2022.Community --override "--passive --wait --add Microsoft.VisualStudio.Workload.NativeGame --add Microsoft.VisualStudio.Workload.NativeDesktop --includeRecommended"
  goto :fail
)
echo Compiler: "%VS%"

rem --- 2. Build
echo.
echo Step 1 of 3. Building the game. The first time takes several minutes.
call "%UE%\Engine\Build\BatchFiles\Build.bat" ApexDriveEditor Win64 Development -Project="%PROJECT%" -WaitMutex -NoHotReloadFromIDE -Log="%ROOT%Build_Log.txt"
if errorlevel 1 (
  echo.
  echo The build failed. Send the file Build_Log.txt from this folder.
  goto :fail
)

rem --- 3. Content
echo.
echo Step 2 of 3. Models and materials.
set "CARS=%ROOT%..\ApexDriveCars"
if not exist "%ROOT%Content\Cars" if exist "%CARS%\Content\Cars" (
  echo Copying imported cars from ApexDriveCars...
  for %%D in (Cars Env Materials) do if exist "%CARS%\Content\%%D" robocopy "%CARS%\Content\%%D" "%ROOT%Content\%%D" /E /NFL /NDL /NJH /NJS /NP >nul
)
if not exist "%ROOT%SourceArt\cars" if exist "%CARS%\SourceArt\cars" set "APEX_ROOT=%CARS%"
if not defined APEX_ROOT set "APEX_ROOT=%ROOT%."
if exist "%ROOT%Setup_Done.txt" if exist "%ROOT%Content\Materials\M_ApexWater.uasset" goto :play
if exist "%ROOT%Setup_Report.txt" del "%ROOT%Setup_Report.txt"
echo The editor will open and close by itself. With car models this can take a long time.
start "" /wait "%EDITOR%" "%PROJECT%" -ExecutePythonScript="%ROOT%Content\Python\setup_game.py"
if not exist "%ROOT%Setup_Report.txt" (
  echo Content setup did not run. Send Saved\Logs\ApexDrive.log
  goto :ask
)
type "%ROOT%Setup_Report.txt"
findstr /b /c:"RESULT: OK" "%ROOT%Setup_Report.txt" >nul
if errorlevel 1 (
  echo Content setup failed. Send Setup_Report.txt and Saved\Logs\ApexDrive.log
  goto :ask
)
echo done> "%ROOT%Setup_Done.txt"
goto :play

:ask
echo The game can still start with simple cars and grey materials.
pause

:play
echo.
echo Step 3 of 3. Starting the game. The first start compiles shaders and can be slow.
start "" "%EDITOR%" "%PROJECT%" -game -windowed -ResX=1600 -ResY=900 -log
exit /b 0

:fail
echo.
pause
exit /b 1

:find
for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\EpicGames\Unreal Engine\%1" /v InstalledDirectory 2^>nul ^| find "InstalledDirectory"') do if exist "%%B\Engine\Binaries\Win64\UnrealEditor.exe" set "UE=%%B"
exit /b 0
