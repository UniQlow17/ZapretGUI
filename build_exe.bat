@echo off
echo Building Zapret GUI with config support...
pyinstaller --noconfirm --onefile --noconsole --name "ZapretGUI" ^
    --add-data "zapret;zapret" ^
    --icon=NONE ^
    run.py
    
echo ✅ Complete! FILE: dist\ZapretGUI.exe
pause