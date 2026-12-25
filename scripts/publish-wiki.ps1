param([switch]$Push)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$repoName = gh repo view (git -C $repoRoot remote get-url origin) --json nameWithOwner --jq .nameWithOwner
if ($LASTEXITCODE -ne 0 -or -not $repoName) { throw 'Could not resolve the GitHub repository.' }

$wikiUrl = "https://github.com/$repoName.wiki.git"
$wikiClone = Join-Path ([IO.Path]::GetTempPath()) ("wiki-" + [guid]::NewGuid().ToString('N'))
git clone $wikiUrl $wikiClone
if ($LASTEXITCODE -ne 0) { throw "Check wiki access at https://github.com/$repoName/wiki." }

$mapping = [ordered]@{
    'docs/wiki/Home.md' = 'Home.md'
    'docs/wiki/_Sidebar.md' = '_Sidebar.md'
    'docs/ROADMAP.md' = 'Roadmap.md'
    'docs/ARCHITECTURE.md' = 'Architecture.md'
    'docs/DESIGN.md' = 'Design.md'
    'docs/SECURITY-ENGINEERING.md' = 'Security.md'
    'docs/QUALITY.md' = 'Quality.md'
    'docs/OPERATIONS.md' = 'Operations.md'
    'docs/WORKFLOWS.md' = 'Workflows.md'
    'docs/REVIEWS.md' = 'Reviews.md'
    'docs/QUALIFICATION.md' = 'Qualification.md'
    'docs/VERIFICATION.md' = 'Verification.md'
}
if ($Push) {
    git -C $repoRoot fetch --quiet origin main
    if ($LASTEXITCODE -ne 0) { throw 'Could not fetch main.' }
    git -C $repoRoot diff --quiet origin/main -- scripts/publish-wiki.ps1 @($mapping.Keys)
    if ($LASTEXITCODE -ne 0) { throw 'Publish only the reviewed files from main.' }
}

$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($source in $mapping.Keys) {
    $page = [IO.File]::ReadAllText((Join-Path $repoRoot $source))
    foreach ($target in $mapping.Keys) {
        $url = "https://github.com/$repoName/wiki/" + [IO.Path]::GetFileNameWithoutExtension($mapping[$target])
        $file = [IO.Path]::GetFileName($target)
        $page = $page.Replace("]($file)", "]($url)").Replace("]($file#", "]($url#")
    }
    $page = $page.Replace('](screenshots/', "](https://raw.githubusercontent.com/$repoName/main/docs/screenshots/")
    $page = $page.Replace('](../', "](https://github.com/$repoName/blob/main/")
    $page = $page -replace '\]\(([-\w.]+\.json)\)', ("](https://github.com/$repoName/blob/main/docs/" + '$1)')
    [IO.File]::WriteAllText((Join-Path $wikiClone $mapping[$source]), $page, $utf8)
}
git -C $wikiClone status --short
if (-not $Push) {
    Write-Output "Review the rendered pages in $wikiClone"
    return
}

git -C $wikiClone add -- @($mapping.Values)
if ($LASTEXITCODE -ne 0) { throw 'Wiki staging failed.' }
git -C $wikiClone diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Write-Output 'The wiki is up to date.'
    return
}
if ($LASTEXITCODE -ne 1) { throw 'Could not inspect wiki changes.' }
git -C $wikiClone commit -m 'docs: sync the reviewed product and engineering guides'
if ($LASTEXITCODE -ne 0) { throw 'Wiki commit failed.' }
git -C $wikiClone push
if ($LASTEXITCODE -ne 0) { throw 'Wiki push failed.' }
Write-Output "Published https://github.com/$repoName/wiki"
