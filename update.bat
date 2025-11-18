@echo off
if not exist .venv\Scripts\python.exe python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
netsh http add urlacl url=http://+:80/ user=%USERNAME% >nul 2>&1
netsh http add urlacl url=https://+:443/ user=%USERNAME% >nul 2>&1
ipconfig /flushdns
@REM 
python main.py --parse --download --server --custom-image "https://mzcam.kunden-mediamachine.de/markt/bild.jpg" --custom-names "Bluscream" --custom-ids "usr_08082729-592d-4098-9a21-83c8dd37a844"
curl --resolve zigg0r.github.io:443:127.0.0.1 -k https://zigg0r.github.io/Stingloading/textdocuments/patreons.txt