<#
.SYNOPSIS
  One-command GitHub publishing helper for starneko-live2d-skills.
.EXAMPLE
  .\scripts\publish_to_github.ps1 -RepoUrl "https://github.com/<USERNAME>/starneko-live2d-skills.git" -GitName "YourName" -GitEmail "you@example.com"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoUrl,
    [string]$GitName = "",
    [string]$GitEmail = "",
    [string]$ReleaseTag = "v1.0.0"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

if ($GitName)  { git config user.name  $GitName }
if ($GitEmail) { git config user.email $GitEmail }

# Replace placeholder username in README.md if RepoUrl is github.com
if ($RepoUrl -match "github\.com[:/]([^/]+)/([^/.]+)") {
    $owner = $Matches[1]
    $repoName = $Matches[2]
    $readme = Join-Path $RepoRoot "README.md"
    $txt = Get-Content $readme -Raw -Encoding UTF8
    if ($txt -match "<YOUR_GITHUB_USERNAME>") {
        $txt = $txt -replace "<YOUR_GITHUB_USERNAME>/starneko-live2d-skills", "$owner/$repoName"
        [System.IO.File]::WriteAllText($readme, $txt, [System.Text.UTF8Encoding]::new($false))
        git add README.md
        git commit -m "docs: set repository slug to $owner/$repoName" | Out-Null
        Write-Host "[OK] Updated README.md links to $owner/$repoName"
    }
}

$existing = git remote
if ($existing -contains "origin") {
    git remote set-url origin $RepoUrl
} else {
    git remote add origin $RepoUrl
}

Write-Host "[PUSH] Pushing branch main -> $RepoUrl ..."
git push -u origin main

$relDir = Resolve-Path (Join-Path $RepoRoot "..\release_assets")
Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Code & Skills pushed to GitHub!" -ForegroundColor Green
Write-Host " Next: Upload the 4 Release assets on GitHub Web UI:" -ForegroundColor Cyan
Write-Host "   Releases -> Draft a new release -> Tag: $ReleaseTag"
Write-Host "   Drag & drop all files from: $relDir"
Write-Host "============================================================" -ForegroundColor Green
