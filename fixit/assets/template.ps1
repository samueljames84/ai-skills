# fixit: <purpose>
$name = [IO.Path]::GetFileNameWithoutExtension($PSCommandPath)
$log  = Join-Path $PSScriptRoot "$($name)_$(Get-Date -Format yyyyMMdd_HHmm).log"
$script:failed = $false

function Say([string]$text) {
    $text = $text -replace '(?i)((password|passwd|token|secret|api[_-]?key)["'']?\s*[=:]\s*)\S+', '$1****'
    Write-Host $text
    Add-Content -Path $log -Value $text -Encoding UTF8
}
function Check([string]$label, [scriptblock]$block) {
    try {
        $global:LASTEXITCODE = 0
        $ErrorActionPreference = 'Stop'
        $out = (& $block | Out-String).Trim()
        if ($LASTEXITCODE -ne 0) { throw "exit code $LASTEXITCODE. $out" }
        Say "[OK]   $label"
        if ($out) { Say $out }
    } catch {
        $script:failed = $true
        Say "[FAIL] $label - $($_.Exception.Message)"
    }
}

Say "===== $name $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $env:COMPUTERNAME ====="
Check "OS" { (Get-CimInstance Win32_OperatingSystem).Caption }
# add checks or actions here
if ($script:failed) { Say "RESULT: FAILURES FOUND" } else { Say "RESULT: ALL OK" }
Write-Host "Log: $log"
