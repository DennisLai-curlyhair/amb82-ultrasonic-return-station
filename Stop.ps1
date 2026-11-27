param([int]$WebPort=8090)
$ErrorActionPreference='Stop'
Invoke-RestMethod "http://127.0.0.1:$WebPort/api/stop" -Method Post -ContentType 'application/json' -Body '{}' -TimeoutSec 3
