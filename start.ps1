Start-Process powershell.exe -ArgumentList '-NoExit','-Command','
    cd ruoyi-fastapi-backend
    python app.py --env=dev
'

Start-Sleep -Seconds 12

Start-Process powershell.exe -ArgumentList '-NoExit','-Command','
    cd ruoyi-fastapi-frontend
    npm run dev
'