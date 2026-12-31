@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || goto failed
if not exist "Dockerfile" goto incomplete
if not exist "compose.yaml" goto incomplete
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\RefLint editor.cmd" goto legacy
docker compose version || goto docker
docker info --format "{{.OSType}}" | findstr /x "linux" >nul || goto docker
echo Preparing RefLint and both GROBID models. First setup may take several minutes.
docker compose -p reflint up -d --build --wait --wait-timeout 600 editor || goto failed
echo RefLint, CRF and deep learning are ready.
echo Open https://carbonmagics.com/reflint/ and choose Get one-time code.
echo Docker Desktop will restart the containers when its engine starts.
pause
exit /b 0

:legacy
echo An older RefLint startup entry exists. Close the old RefLint window.
echo Ask IT to disable the old RefLint editor.cmd entry in shell:startup before retrying.
goto failed

:incomplete
echo Extract the entire RefLint ZIP before running this installer.
goto failed

:docker
echo Install and open Docker Desktop, select Linux containers and wait for the engine.

:failed
echo Setup did not finish. Check the messages above and retry.
pause
exit /b 1
