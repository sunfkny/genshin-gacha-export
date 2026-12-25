param([string]$GameVersion, [switch]$PrepareOnly)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

if (-not $GameVersion) {
    $response = Invoke-RestMethod -Uri 'https://bbs-api.miyoushe.com/reception/wapi/gameDetail?id=3' -TimeoutSec 20
    $game = $response.data.item.config
    if ($response.retcode -ne 0 -or $game.id -ne '3' -or $game.game_id -ne 2) {
        throw 'Unexpected Miyoushe game response'
    }
    $GameVersion = $game.pkg.pkg_version_name
}
if ($GameVersion -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') {
    throw 'Invalid game version'
}
$stamp = Get-Date -Format MMddHHmm
$version = "v$GameVersion.$stamp"
if (-not $PrepareOnly -and (Read-Host -Prompt "Release $version ? (y/n)") -ne 'y') {
    return
}
uv version "$GameVersion.$stamp"
if ($LASTEXITCODE) { throw 'Version update failed' }
$resolved = uv run --locked -m genshin_gacha_export.version
if ($LASTEXITCODE -or $resolved -ne $version) { throw 'Version mismatch' }
if ($PrepareOnly) {
    Write-Output $version
    return
}
git add pyproject.toml uv.lock CHANGELOG.md
if ($LASTEXITCODE) { throw 'Staging failed' }
git diff --cached --quiet -- pyproject.toml uv.lock CHANGELOG.md
if ($LASTEXITCODE -eq 1) {
    git commit -m "update version to $version" -- pyproject.toml uv.lock CHANGELOG.md
    if ($LASTEXITCODE) { throw 'Commit failed' }
} elseif ($LASTEXITCODE) {
    throw 'Checking staged changes failed'
}
git tag -a $version -m update
if ($LASTEXITCODE) { throw 'Tag failed' }
git push
if ($LASTEXITCODE) { throw 'Push failed' }
git push origin $version
if ($LASTEXITCODE) { throw 'Tag push failed' }
