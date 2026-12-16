param([switch]$SkipMicroblog)
$ErrorActionPreference = "Stop"
foreach ($folder in Get-ChildItem "$PSScriptRoot/tasks" -Directory -Filter "cf-*") {
    $task = $folder.FullName
    $image = "codeforge-$($folder.Name)"
    Write-Host $image
    if ($folder.Name -eq "cf-002") {
        if (-not $SkipMicroblog) {
            $python = Join-Path $PSScriptRoot ".venv/Scripts/python.exe"
            if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
            & $python "$PSScriptRoot/codeforge.py" validate cf-002
            if ($LASTEXITCODE) { throw "Microblog verification failed" }
        }
        continue
    }
    docker build -t $image "$task/environment"
    if ($LASTEXITCODE) { throw "Build failed" }
    foreach ($expected in 0,1) {
        docker run --rm --network none -e "EXPECTED=$expected" -v "${task}/tests:/tests:ro" -v "${task}/solution:/solution:ro" $image sh -ec 'if [ $EXPECTED = 1 ]; then sh /solution/solve.sh; fi; sh /tests/test.sh; test $(cat /logs/verifier/reward.txt) = $EXPECTED'
        if ($LASTEXITCODE) { throw "Unexpected result for reward $expected" }
    }
}
