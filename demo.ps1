$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:18000'
1..12 | ForEach-Object {
    Invoke-RestMethod "$base/session" -Method Post
    Invoke-RestMethod "$base/"
    if ($_ % 3 -eq 0) { curl.exe -s "$base/missing" }
    Start-Sleep 1
}
Start-Sleep 8
(Invoke-RestMethod 'http://127.0.0.1:19090/api/v1/query?query=study_requests_total').data.result.value
(Invoke-RestMethod 'http://127.0.0.1:16686/api/services').data
(Invoke-RestMethod 'http://127.0.0.1:13000/api/datasources/proxy/uid/loki/loki/api/v1/label/service_name/values').data
