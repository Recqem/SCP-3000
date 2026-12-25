<#
  Сборка Apex Drive на Windows.
  .\Scripts\Build.ps1 -Engine "C:\Program Files\Epic Games\UE_5.7" -Target All
  -Benchmark запускает готовую ПК-сборку, проезжает круг и печатает отчёт.
#>
param(
	[Parameter(Mandatory = $true)][string]$Engine,
	[ValidateSet('Win64', 'Android', 'All')][string]$Target = 'Win64',
	[ValidateSet('Development', 'Shipping')][string]$Config = 'Shipping',
	[switch]$Benchmark
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Project = Join-Path $Root 'ApexDrive.uproject'
$Out = Join-Path $Root 'Build\Out'
$Uat = Join-Path $Engine 'Engine\Build\BatchFiles\RunUAT.bat'
$Ubt = Join-Path $Engine 'Engine\Build\BatchFiles\Build.bat'
$Editor = Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
foreach ($Path in $Uat, $Ubt, $Editor) { if (-not (Test-Path $Path)) { throw "Не найдено: $Path. Проверьте -Engine." } }
function Invoke-Step([string]$Name, [scriptblock]$Body) {
	Write-Host "=== $Name" -ForegroundColor Cyan
	& $Body
	if ($LASTEXITCODE -ne 0) { throw "${Name}: код $LASTEXITCODE" }
}
New-Item -ItemType Directory -Force $Out | Out-Null

if (Get-Command cmake -ErrorAction SilentlyContinue) {
	Invoke-Step 'Тесты ядра: конфигурация' { cmake -S "$Root\Tests" -B "$Root\Intermediate\Tests" }
	Invoke-Step 'Тесты ядра: сборка' { cmake --build "$Root\Intermediate\Tests" --config RelWithDebInfo }
	Invoke-Step 'Тесты ядра: запуск' { ctest --test-dir "$Root\Intermediate\Tests" -C RelWithDebInfo -j 4 --output-on-failure }
} else { Write-Warning 'CMake не найден, тесты ядра пропущены' }

Invoke-Step 'Сборка редактора' { & $Ubt ApexDriveEditor Win64 Development "-Project=$Project" -WaitMutex }
function Invoke-Python([string]$Name, [string]$Script) {
	Invoke-Step $Name { & $Editor $Project -run=pythonscript "-script=$Root\Content\Python\$Script" -unattended -nosplash }
}
$Models = @(Get-ChildItem "$Root\SourceArt\cars" -Recurse -Filter *.fbx -ErrorAction SilentlyContinue)
$NeedCars = @($Models | ForEach-Object { $_.Directory.Name } | Sort-Object -Unique | Where-Object { -not (Test-Path "$Root\Content\Cars\$_\SM_${_}_Body.uasset") }).Count -gt 0
if (-not $Models.Count) { Write-Warning 'Моделей в SourceArt\cars нет: новые машины будут процедурными. Распакуйте архив моделей или запустите SourceArt\blender\build.py' }
$NeedEnv = (Test-Path "$Root\SourceArt\env\SM_Tree_0.fbx") -and -not (Test-Path "$Root\Content\Env\SM_Tree_0.uasset")
if (-not (Test-Path "$Root\SourceArt\env\SM_Tree_0.fbx") -and -not (Test-Path "$Root\Content\Env\SM_Tree_0.uasset")) { Write-Warning 'Моделей окружения в SourceArt\env нет: деревья и дома будут простыми фигурами' }
if ($NeedCars) { Invoke-Python 'Модели и текстуры машин' 'import_cars.py' }
if ($NeedEnv) { Invoke-Python 'Модели и текстуры окружения' 'import_env.py' }
if ($NeedCars -or $NeedEnv -or -not (Test-Path "$Root\Content\Materials\M_ApexGround.uasset")) { Invoke-Python 'Материалы' 'create_materials.py' }
if ($NeedCars) { Invoke-Python 'Материалы на машинах' 'import_cars.py -slots' }
if ($NeedEnv) { Invoke-Python 'Материалы на окружении' 'import_env.py -slots' }
$Common = @('BuildCookRun', "-project=$Project", '-noP4', '-utf8output', "-clientconfig=$Config", '-build', '-cook', '-stage', '-pak', '-archive', "-archivedirectory=$Out")

if ($Target -in 'Win64', 'All') {
	Invoke-Step 'ПК-сборка' { & $Uat @Common -platform=Win64 -iostore -prereqs }
	Compress-Archive -Path "$Out\Windows\*" -DestinationPath "$Out\ApexDrive_PC_Win64.zip" -Force
}
if ($Target -in 'Android', 'All') {
	Invoke-Step 'Android-сборка' { & $Uat @Common -platform=Android -cookflavor=ASTC }
	$Apk = Get-ChildItem $Out -Recurse -Filter *.apk | Where-Object Name -ne 'ApexDrive_Android.apk' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
	if (-not $Apk) { throw 'APK не создан' }
	Copy-Item $Apk.FullName "$Out\ApexDrive_Android.apk" -Force
}
if ($Benchmark) {
	$Exe = "$Out\Windows\ApexDrive.exe"
	if (-not (Test-Path $Exe)) { throw 'Нет ПК-сборки для бенчмарка' }
	$Started = Get-Date
	Start-Process $Exe -ArgumentList '-ApexBench', '-ApexQuality=ExtremeRTX' -Wait
	$Report = Get-ChildItem "$env:LOCALAPPDATA\ApexDrive\Saved\Benchmarks", "$Out\Windows\ApexDrive\Saved\Benchmarks" -Filter *_summary.json -ErrorAction SilentlyContinue |
		Where-Object LastWriteTime -gt $Started | Sort-Object LastWriteTime -Descending | Select-Object -First 1
	if (-not $Report) { throw 'Бенчмарк не оставил отчёта' }
	Get-Content $Report.FullName
}
Write-Host "Готово: $Out" -ForegroundColor Green
