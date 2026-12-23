@echo off
setlocal
cd /d "%~dp0"
if not exist tmp\results\measurements.json (
  echo Once Baslat.cmd ile uygulamayi ve testleri tamamlayin.
  pause
  exit /b 1
)
echo Tarayici kontrolleri, ekran goruntuleri ve PDF hazirlaniyor.
echo Ilerleme: tmp\results\teslim.log
set "COMPOSE_PROGRESS=plain"
docker compose --profile delivery run --no-deps --build --rm -T delivery > tmp\results\teslim.log 2>&1
if errorlevel 1 (
  echo Teslim uretilemedi. tmp\results\teslim.log dosyasini kontrol edin.
  pause
  exit /b 1
)
echo Rapor ve diyagram arsivi docs\report klasorunde.
pause
