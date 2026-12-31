# SPDX-License-Identifier: GPL-3.0-only
# Local, unprivileged SP6 P1 template setup. ASCII for Windows PowerShell 5.1.
[CmdletBinding()]
param([string]$IdentityFile)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$base = [IO.Path]::GetFullPath($PSScriptRoot)
if ($base.TrimEnd('\') -eq [IO.Path]::GetPathRoot($base).TrimEnd('\')) {
    throw 'Extract the ZIP to a new folder, away from the root of a drive.'
}
function Get-KitDigest([string]$path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($path))).Replace('-', '') }
    finally { $sha.Dispose() }
}
function Confirm-PublicFile([string]$name, [string]$hash) {
    $item = Get-Item -LiteralPath (Join-Path $base $name) -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        ((Get-KitDigest $item.FullName) -ne $hash)) {
        throw "Already prepared or modified ($name). No files replaced. Use a fresh extraction."
    }
    return $item.FullName
}
function Read-Descriptor([string]$source) {
    $item = Get-Item -LiteralPath $source -Force
    if ($item.Length -gt 2MB -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Use a regular XML plist smaller than 2 MiB.'
    }
    $settings = New-Object System.Xml.XmlReaderSettings
    $settings.XmlResolver = $null
    $settings.DtdProcessing = [System.Xml.DtdProcessing]::Ignore
    $reader = [Xml.XmlReader]::Create($item.FullName, $settings)
    try {
        $xml = New-Object System.Xml.XmlDocument
        $xml.XmlResolver = $null
        $xml.Load($reader)
    } finally { $reader.Close() }
    $node = $xml.SelectSingleNode("/plist/dict/key[.='PlatformInfo']/following-sibling::*[1][self::dict]/key[.='Generic']/following-sibling::*[1][self::dict]")
    if (!$node) { throw 'Expected PlatformInfo/Generic.' }
    $result = @{}
    foreach ($name in @('SystemProductName','SystemSerialNumber','MLB','SystemUUID','ROM')) {
        $field = $node.SelectNodes("key[.='$name']/following-sibling::*[1]")
        $kind = if ($name -eq 'ROM') { 'data' } else { 'string' }
        if ($field.Count -ne 1 -or $field[0].Name -ne $kind) { throw "Missing or duplicate $name." }
        $result[$name] = $field[0].InnerText.Trim()
    }
    return $result
}
foreach ($name in @('Tools','EFI','EFI/OC')) {
    if ((Get-Item -LiteralPath (Join-Path $base $name) -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Please use a regular extracted folder.'
    }
}
$original = '713fc95e52645d6e460daf7d5ebae6006a86b91c7a07f296158721ed2cd84686'
$cfg = Confirm-PublicFile 'EFI/OC/config.plist' $original
$gen = Confirm-PublicFile 'Tools/macserial.exe' 'efec1b85ecc107bf442ecf96aacfd0000e7f918eebdec3368d690c27619180f5'
$check = Confirm-PublicFile 'Tools/ocvalidate.exe' 'f459053cefdf1b2ff8c1d74d61d9dc5bb30ce72a4fcbf15bb29333e77d8d045f'
if (!$IdentityFile) {
    $candidate = Join-Path $base 'MyConfig.plist'
    if (Test-Path -LiteralPath $candidate) { $IdentityFile = $candidate }
}
Write-Output 'Surface Pro 6  /  P1 + S4  /  Local setup'
if ($IdentityFile) {
    $identity = Read-Descriptor $IdentityFile
    if ($identity.SystemProductName -cne 'MacBookPro16,2') { throw 'Incompatible SMBIOS. Adapt a copy of your own profile manually.' }
    Write-Output 'Migrating four values from the local profile.'
} else {
    $pair = & $gen -m MacBookPro16,2 -n 1
    if ($LASTEXITCODE -ne 0 -or $pair -isnot [string] -or $pair -cnotmatch '^([A-Z0-9]{12})\s*\|\s*([A-Z0-9]{17})$') {
        throw 'macserial failed.'
    }
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 6
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $bytes[0] = 2
    $identity = @{
        SystemSerialNumber = $Matches[1]
        MLB = $Matches[2]
        SystemUUID = [guid]::NewGuid().ToString().ToUpperInvariant()
        ROM = [Convert]::ToBase64String($bytes)
    }
    Write-Output 'Generated a new offline test profile.'
}
if ($identity.SystemSerialNumber -cnotmatch '^[A-Z0-9]{12}$' -or
    $identity.SystemSerialNumber -in @('W00000000001','000000000000') -or
    $identity.MLB -cnotmatch '^[A-Z0-9]{17}$' -or
    $identity.MLB -in @('M0000000000000001','00000000000000000') -or
    $identity.SystemUUID -notmatch '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' -or
    $identity.SystemUUID -eq [guid]::Empty.ToString() -or
    $identity.ROM -cnotmatch '^[A-Za-z0-9+/]{8}$' -or $identity.ROM -cin @('AAAAAAAA','ESIzRFVm','////////')) {
    throw 'Invalid or placeholder platform data. Original file unchanged.'
}
$raw = [IO.File]::ReadAllText($cfg)
$raw = $raw.Replace('AAAAAAAA', $identity.ROM).Replace('W00000000001', $identity.SystemSerialNumber).Replace('M0000000000000001', $identity.MLB).Replace('00000000-0000-0000-0000-000000000000', $identity.SystemUUID)
$tmp = Join-Path ([IO.Path]::GetDirectoryName($cfg)) ([IO.Path]::GetRandomFileName())
try {
    $stream = [IO.File]::Open($tmp, [IO.FileMode]::CreateNew)
    try { $data = [Text.Encoding]::UTF8.GetBytes($raw); $stream.Write($data, 0, $data.Length) }
    finally { $stream.Dispose() }
    $saved = Read-Descriptor $tmp
    foreach ($field in @('SystemSerialNumber','MLB','SystemUUID','ROM')) {
        if ($saved[$field] -cne $identity[$field]) { throw 'Validation failed. Original untouched.' }
    }
    & $check $tmp | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'ocvalidate failed. Original untouched.' }
    $null = Confirm-PublicFile 'EFI/OC/config.plist' $original
    $template = Join-Path $base ([IO.Path]::GetRandomFileName() + '.template')
    [IO.File]::Replace($tmp, $cfg, $template)
    if ((Get-KitDigest $template) -eq $original) {
        Remove-Item -LiteralPath $template -Force
    }
    Write-Output 'READY. Copy only the EFI folder to the root of a spare FAT32 USB. Keep this copy private.'
} finally {
    if (Test-Path -LiteralPath $tmp -PathType Leaf) { Remove-Item -LiteralPath $tmp -Force }
}
