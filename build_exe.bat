@echo off
chcp 65001 >nul
echo ═══════════════════════════════════════
echo    אשף התביעות - בניית קובץ הפעלה
echo ═══════════════════════════════════════
echo.

:: Build frontend
cd /d %~dp0frontend
call npm install || goto :error
call npm run build || goto :error

:: Package backend + frontend into one EXE (saved cases are NOT bundled)
:: Keep these options in step with .github/workflows/release.yml (the published build)
cd /d %~dp0backend
call poetry install --no-root || goto :error
call poetry run python -m pip install pyinstaller || goto :error
:: Fingerprint of the calculation: saved results stay valid across updates that don't change it
call poetry run python scripts\write_calc_fingerprint.py || goto :error
call poetry run pyinstaller --noconfirm --clean --onefile --noconsole ^
  --name ClaimsWizard ^
  --icon "%~dp0icon.ico" ^
  --distpath "%~dp0release" ^
  --workpath "%~dp0build" ^
  --specpath "%~dp0build" ^
  --add-data "%~dp0frontend\dist;dist" ^
  --add-data "%~dp0backend\settings.json;." ^
  --add-data "%~dp0backend\data\*.csv;data" ^
  --add-data "%~dp0backend\data\shabbat_times;data\shabbat_times" ^
  --add-data "%~dp0backend\data\holiday_times;data\holiday_times" ^
  --add-data "%~dp0backend\data\travel_allowance;data\travel_allowance" ^
  --add-data "%~dp0backend\data\meal_allowance;data\meal_allowance" ^
  --add-data "%~dp0backend\data\official_sources;data\official_sources" ^
  --add-data "%~dp0backend\app\export\templates;app\export\templates" ^
  --add-data "%~dp0backend\data\questionnaire_format.json;data" ^
  --add-data "%~dp0docs\legal\LEGAL_TEXT.md;docs\legal" ^
  --hidden-import app._calc_fingerprint ^
  --hidden-import olefile ^
  --hidden-import pypdf ^
  --collect-submodules uvicorn ^
  --collect-data astral ^
  launcher.py || goto :error

move /y "%~dp0release\ClaimsWizard.exe" "%~dp0release\אשף התביעות.exe" >nul

echo.
echo נבנה בהצלחה: release\אשף התביעות.exe
pause
exit /b 0

:error
echo.
echo הבנייה נכשלה
pause
exit /b 1
