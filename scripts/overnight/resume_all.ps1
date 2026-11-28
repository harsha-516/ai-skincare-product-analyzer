# Opens one Windows Terminal window with a tab per worker and starts each Claude Code session
# with its resume prompt. Run by the scheduled task "SkinAnalyzer overnight resume", or by hand:
#   powershell -ExecutionPolicy Bypass -File scripts\overnight\resume_all.ps1
$repo = "D:\Friends\HArsha\PRJ1\ai-skincare-product-analyzer"
$ml   = "D:\Friends\HArsha\PRJ1\ai-skincare-ai-photo"
$rules = "Then read scripts/overnight/worker_rules.md and follow it exactly."

$workers = @(
  @{ title = "W1 mCaffeine";        slugs = @("mcaffeine");               brands = "mCaffeine (slug: mcaffeine)" },
  @{ title = "W2 Deconstruct+Plum"; slugs = @("deconstruct", "plum");     brands = "Deconstruct (slug: deconstruct), Plum (slug: plum)" },
  @{ title = "W3 DotKey+DrSheths";  slugs = @("dotandkey", "drsheths");   brands = "Dot & Key (slug: dotandkey), Dr. Sheth's (slug: drsheths)" },
  @{ title = "W4 BareAnat+Reequil"; slugs = @("bareanatomy", "reequil");  brands = "Bare Anatomy (slug: bareanatomy), Re'equil (slug: reequil)" }
)

# A session that wrote a file in the last 10 minutes is still running: do not start a second one.
$cutoff = (Get-Date).AddMinutes(-10)
function Test-Active($files) {
  foreach ($f in $files) { if ((Test-Path $f) -and (Get-Item $f).LastWriteTime -gt $cutoff) { return $true } }
  return $false
}

$tabs = @()
foreach ($w in $workers) {
  $files = foreach ($s in $w.slugs) { "$repo\data\manual\parts\${s}_log.csv"; "$repo\data\manual\parts\${s}_notes.md" }
  if (Test-Active $files) { Write-Output "skip $($w.title): still active"; continue }
  $prompt = "BRANDS for this session: $($w.brands). $rules"
  $tabs += "new-tab --title `"$($w.title)`" -d `"$repo`" cmd /k claude --chrome --model haiku --permission-mode auto `"$prompt`""
}
$mlRecent = (Test-Path $ml) -and (Get-ChildItem $ml -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -notmatch '\\\.git\\' -and $_.LastWriteTime -gt $cutoff } | Select-Object -First 1)
if ($mlRecent) { Write-Output "skip ML: still active" }
if ($tabs.Count -eq 0 -and $mlRecent) { exit 0 }
if ((Test-Path $ml) -and -not $mlRecent) {
  $mlPrompt = "Read $repo\scripts\overnight\ml_resume.md and follow it exactly."
  $tabs += "new-tab --title `"ML photo model`" -d `"$ml`" cmd /k claude --model sonnet --permission-mode auto `"$mlPrompt`""
}

if ($tabs.Count -eq 0) { Write-Output "nothing to start"; exit 0 }
# Start the tabs a little apart so the Chrome sessions do not all connect at once.
Start-Process wt -ArgumentList ("-w new " + $tabs[0])
for ($i = 1; $i -lt $tabs.Count; $i++) {
  Start-Sleep -Seconds 30
  Start-Process wt -ArgumentList ("-w 0 " + $tabs[$i])
}
