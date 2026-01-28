@echo off
setlocal

cd /d "C:\Users\FernandoPetrovicsJun\Documents\Python\QR Code - Paradas"

REM abre o navegador
start "" "http://localhost:8501"

REM roda o app correto (linha_01)
"C:\Users\FernandoPetrovicsJun\anaconda3\python.exe" -m streamlit run "QR_Linha_01.py" --server.address 127.0.0.1 --server.port 8501

pause
endlocal