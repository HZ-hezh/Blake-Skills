[CmdletBinding()]
param([switch]$Update, [string]$SkillsDir = (Join-Path $HOME '.agents/skills'))
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$name = 'blake-ui-motion'
$expected = @('SKILL.md','agents/openai.yaml','assets/icon.svg','references/layout.md','references/motion.md')
$legacy = '1B6BA63D2A2051D2C4D22A352BA17DA71825A47D43AF08D9B5C01E560DDC78AF'
function Get-TreeDigest([string]$Root) {
    $items = @(Get-ChildItem -LiteralPath $Root -Force -Recurse)
    if ($items | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }) { throw 'Link detected. Inspect the skill folder manually.' }
    $lines = foreach ($item in $items) {
        if (!$item.PSIsContainer) {
            $rel = $item.FullName.Substring($Root.Length+1).Replace('\','/')
            $bytes = [Text.Encoding]::UTF8.GetBytes([IO.File]::ReadAllText($item.FullName).Replace("`r`n","`n"))
            $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-','')
            "$rel=$hash"
        }
    }
    $joined = (@($lines | Sort-Object) -join "`n")
    [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($joined))).Replace('-','')
}
$root = [IO.Directory]::CreateDirectory($SkillsDir).FullName
$dest = Join-Path $root $name
$store = [IO.Directory]::CreateDirectory((Join-Path (Split-Path $root -Parent) '.blake-skills')).FullName
$id = [guid]::NewGuid().ToString('N')
$tmp = [IO.Directory]::CreateDirectory((Join-Path $store $id)).FullName
$state = Join-Path $store "$name.sha256"
$backup = Join-Path $store ("backup-" + (Get-Date -Format yyyyMMdd-HHmmss) + '-' + $id.Substring(0,6))
$archive = Join-Path $PSScriptRoot "$name.zip"
$stage = Join-Path $tmp $name
try {
    if ($Update) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $archive = Join-Path $tmp 'download.zip'
        $uri = "https://raw.githubusercontent.com/HZ-hezh/Blake-Skills/main/$name.zip"
        Invoke-WebRequest -UseBasicParsing -Uri $uri -OutFile $archive -TimeoutSec 60
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($archive)
    try {
        $allowed = @($expected | ForEach-Object { "$name/$_" })
        if ($zip.Entries.Count -ne $allowed.Count) { throw 'Wrong ZIP version or file count.' }
        foreach ($entry in $zip.Entries) {
            if ($allowed -cnotcontains $entry.FullName -or $entry.Length -gt 2MB -or $entry.Length -eq 0) { throw 'Invalid archive entry.' }
            $file = Join-Path $tmp $entry.FullName
            [void][IO.Directory]::CreateDirectory((Split-Path $file -Parent))
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$file)
        }
    } finally { $zip.Dispose() }
    if ([IO.File]::ReadAllText((Join-Path $stage 'SKILL.md')) -notmatch '(?m)^name: blake-ui-motion\s*$') { throw 'Invalid skill name.' }
    $new = Get-TreeDigest $stage
    $exists = Test-Path -LiteralPath $dest
    if ($exists) {
        $item = Get-Item -LiteralPath $dest -Force
        if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Unexpected destination. No changes made.' }
        $current = Get-TreeDigest $dest
        if ($current -eq $new) {
            [IO.File]::WriteAllText($state,$new)
            Write-Host "Already current: $dest"
            return
        }
        $last = if (Test-Path -LiteralPath $state) { [IO.File]::ReadAllText($state).Trim() } else { '' }
        if ($current -ne $last -and $current -ne $legacy) { throw "Local changes or unknown copy. Kept intact: $dest. Move it outside the skills folder before retrying." }
        if (!$Update -and $current -eq $last -and $current -ne $legacy) {
            throw 'A different managed version is installed. Use Update.cmd to avoid an offline downgrade.'
        }
        [IO.Directory]::Move($dest,$backup)
        Write-Host "Backup: $backup"
    }
    try {
        [IO.Directory]::Move($stage,$dest)
        if ((Get-TreeDigest $dest) -ne $new) { throw 'Verification failed.' }
        [IO.File]::WriteAllText($state,$new)
    } catch {
        if ((Test-Path -LiteralPath $dest) -and !(Test-Path -LiteralPath $stage)) { [IO.Directory]::Move($dest,$stage) }
        if ($exists -and !(Test-Path -LiteralPath $dest)) { [IO.Directory]::Move($backup,$dest) }
        throw
    }
    Write-Host "Installed: $dest [$($new.Substring(0,12))]"
} finally { Remove-Item -LiteralPath $tmp -Recurse -Force }
