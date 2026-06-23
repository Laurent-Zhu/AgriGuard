# T-WK-001-3 工人任务列表/详情 API 联调脚本
# 前置：backend migrate 已执行 + runserver 8000 已启动
# 用法：powershell -File scripts/test-worker-tasks-api.ps1

$BaseUrl = "http://127.0.0.1:8000/api/v1"

function Write-Section($title) {
    Write-Host "`n=== $title ===" -ForegroundColor Cyan
}

Write-Section "1. 登录 worker01"
$loginBody = @{ username = "worker01"; password = "123456" } | ConvertTo-Json
$login = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method POST -Body $loginBody -ContentType "application/json"
$token = $login.data.access_token
Write-Host "OK token obtained, role=$($login.data.user.role)"
$headers = @{ Authorization = "Bearer $token" }

Write-Section "2. 工人任务列表（全部 Tab，无 status）"
$list = Invoke-RestMethod -Uri "$BaseUrl/tasks" -Headers $headers
$list.data | ConvertTo-Json -Depth 6

Write-Section "3. 进行中 Tab（多状态筛选）"
$active = Invoke-RestMethod -Uri "$BaseUrl/tasks?status=assigned,confirmed,in_progress&page=1&page_size=5" -Headers $headers
$active.data | ConvertTo-Json -Depth 4

Write-Section "4. 分页 page_size=5"
$page = Invoke-RestMethod -Uri "$BaseUrl/tasks?page=1&page_size=5" -Headers $headers
Write-Host "total=$($page.data.total) page=$($page.data.page) page_size=$($page.data.page_size) items=$($page.data.items.Count)"

Write-Section "5. 任务详情（取列表首条）"
if ($list.data.items.Count -gt 0) {
    $tid = $list.data.items[0].task_id
    $detail = Invoke-RestMethod -Uri "$BaseUrl/tasks/$tid" -Headers $headers
    $detail.data | ConvertTo-Json -Depth 4
} else {
    Write-Host "列表为空，跳过详情"
}

Write-Section "6. 异常：未登录 401"
try {
    Invoke-RestMethod -Uri "$BaseUrl/tasks"
} catch {
    ($_.ErrorDetails.Message | ConvertFrom-Json) | ConvertTo-Json
}

Write-Section "7. 异常：不存在任务 404"
try {
    Invoke-RestMethod -Uri "$BaseUrl/tasks/99999" -Headers $headers
} catch {
    ($_.ErrorDetails.Message | ConvertFrom-Json) | ConvertTo-Json
}

Write-Section "8. 异常：farmer01 403"
$farmerLogin = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method POST -Body (@{ username = "farmer01"; password = "123456" } | ConvertTo-Json) -ContentType "application/json"
$farmerHeaders = @{ Authorization = "Bearer $($farmerLogin.data.access_token)" }
try {
    Invoke-RestMethod -Uri "$BaseUrl/tasks" -Headers $farmerHeaders
} catch {
    ($_.ErrorDetails.Message | ConvertFrom-Json) | ConvertTo-Json
}

Write-Section "9. 工人主链路候选任务（confirmed / in_progress）"
$workerFlowList = Invoke-RestMethod -Uri "$BaseUrl/tasks?status=confirmed,in_progress&page=1&page_size=20" -Headers $headers
$workerFlowList.data | ConvertTo-Json -Depth 4

Write-Section "10. confirmed -> start（若存在 confirmed 任务）"
$confirmedTask = $workerFlowList.data.items | Where-Object { $_.status -eq "confirmed" } | Select-Object -First 1
if ($confirmedTask) {
    $confirmedDetail = Invoke-RestMethod -Uri "$BaseUrl/tasks/$($confirmedTask.task_id)" -Headers $headers
    $startBody = @{
        action  = "start"
        note    = ""
        version = $confirmedDetail.data.version
    } | ConvertTo-Json
    $startResp = Invoke-RestMethod -Uri "$BaseUrl/tasks/$($confirmedTask.task_id)/status" -Method PUT -Body $startBody -ContentType "application/json" -Headers $headers
    $startResp | ConvertTo-Json -Depth 4
} else {
    Write-Host "无 confirmed 任务，跳过 start 联调"
}

Write-Section "11. complete 缺图异常（若存在 in_progress 任务）"
$inProgressTask = $workerFlowList.data.items | Where-Object { $_.status -eq "in_progress" } | Select-Object -First 1
if ($inProgressTask) {
    $progressDetail = Invoke-RestMethod -Uri "$BaseUrl/tasks/$($inProgressTask.task_id)" -Headers $headers
    $missingPhotoBody = @{
        action        = "complete"
        drug_used     = "chlorantraniliprole"
        dosage_actual = "10ml/mu"
        note          = "missing photo test"
        version       = $progressDetail.data.version
    }
    try {
        Invoke-RestMethod -Uri "$BaseUrl/tasks/$($inProgressTask.task_id)/status" -Method PUT -Form $missingPhotoBody -Headers $headers
    } catch {
        ($_.ErrorDetails.Message | ConvertFrom-Json) | ConvertTo-Json -Depth 4
    }
} else {
    Write-Host "无 in_progress 任务，跳过 complete 缺图联调"
}
