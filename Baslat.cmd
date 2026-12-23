@echo off
setlocal
cd /d "%~dp0"
if not exist ".env" (
  echo .env eksik. README dosyasindaki yeni kurulum adimlarini izleyin.
  pause
  exit /b 1
)
if not exist tmp\results mkdir tmp\results
set "COMPOSE_PROGRESS=plain"
set "LOG=tmp\results\kurulum.log"
if exist tmp\results\coverage.json set "LOG=tmp\results\acilis.log"
echo [1/5] Docker Engine kontrol ediliyor...
docker version > "%LOG%" 2>&1 || goto failed
docker compose version >> "%LOG%" 2>&1 || goto failed
docker compose --profile pipeline config --quiet >> "%LOG%" 2>&1 || goto failed
if /i "%~1"=="--restart" (
  docker compose logs --no-color --tail 150 ui > tmp\results\onceki-ui.log 2>&1
  docker compose stop ui api db >> "%LOG%" 2>&1 || goto failed
)
echo [2/5] MySQL hazirlaniyor. Ilk indirme zaman alabilir.
docker compose up -d --wait db >> "%LOG%" 2>&1 || goto failed
echo [3/5] MySQL hazir. Uygulama imajlari olusturuluyor...
docker compose --profile pipeline build pipeline api ui >> "%LOG%" 2>&1 || goto failed
echo [4/5] API ve web paneli baslatiliyor...
docker compose up -d --wait db api ui >> "%LOG%" 2>&1 || goto failed
docker compose ps >> "%LOG%" 2>&1 || goto failed
if exist tmp\results\coverage.json if exist tmp\results\measurements.json (
  docker compose exec -T api python -c "import urllib.request,json; h=json.load(urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=90)); print(h); assert h['model_status']=='ready' and h['run_id']==h['loaded_run_id'] and h['table_counts']['benchmark_results']>=97 and h['table_counts']['forecasts']>=41088" >> "%LOG%" 2>&1
  if not errorlevel 1 goto ready
  echo Mevcut sonuclar dogrulanamadi. Gunlugu kontrol edin.
  goto failed
)
echo [5/5] Veri, egitim, tahmin, deneyler ve testler kontrol ediliyor.
echo Ilk calistirmada uzun surebilir. Bu pencereyi acik tutun.
echo Ilerleme dosyasi: %CD%\tmp\results\islem.log
docker compose --profile pipeline run --rm --no-deps -T pipeline python -m sales.workflow > tmp\results\islem.log 2>&1 || goto failed
goto done
:ready
echo [5/5] Mevcut model ve veriler hazir. Yeniden egitim yapilmiyor.
if /i "%~1"=="--restart" (
  docker compose --profile pipeline run --rm --no-deps -T pipeline ruff check src api ui tests >> "%LOG%" 2>&1 || goto failed
  docker compose --profile pipeline run --rm --no-deps -T pipeline pytest -q tests/unit/test_ui.py tests/integration/test_pipeline.py -k "test_arrow_table or test_empty_state or test_training or test_live" >> "%LOG%" 2>&1 || goto failed
  docker compose logs --no-color --tail 80 ui api >> "%LOG%" 2>&1
  if not exist tmp\results\swagger-ui.css curl.exe -fsS --max-time 20 "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css" -o tmp\results\swagger-ui.css
  if not exist tmp\results\swagger-ui-bundle.js curl.exe -fsS --max-time 20 "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js" -o tmp\results\swagger-ui-bundle.js
)
:done
echo Tamamlandi. Panel http://localhost:8501 -- API http://localhost:8000/docs
start "" "http://localhost:8501"
pause
exit /b 0
:failed
echo Bir asama tamamlanamadi. Ayrintilar tmp\results klasorunde.
echo Docker Desktop acik olmali. Veriler ve mevcut modeller korunur.
pause
exit /b 1
