#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Save','Verify','Install')]
    [string]$Action = 'Install',
    [string]$Printer = 'root@10.0.0.137',
    [string]$Identity = "$HOME/.ssh/k1max_ecdsa"
)
$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'K1-Max-CFS-Mod'
$file = Join-Path $folder 'klipper-backup.dpapi'
$sshPath = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$sshOptions = @('-F','none','-T','-a','-x','-o','BatchMode=yes','-o','IdentitiesOnly=yes',
    '-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','ConnectTimeout=10',
    '-i',$Identity,$Printer)
function Open-Printer([string]$Command) {
    $info = [Diagnostics.ProcessStartInfo]::new($sshPath)
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    $info.RedirectStandardOutput = $true
    foreach ($arg in $sshOptions) { $info.ArgumentList.Add($arg) }
    $info.ArgumentList.Add($Command)
    [Diagnostics.Process]::Start($info)
}
function Read-Profile {
    $p = Open-Printer 'test -f /usr/data/klipper-backup/.env && test ! -L /usr/data/klipper-backup/.env && cat /usr/data/klipper-backup/.env'
    $p.StandardInput.Close()
    $stream = [IO.MemoryStream]::new()
    try {
        $p.StandardOutput.BaseStream.CopyTo($stream)
        $p.WaitForExit()
        if ($p.ExitCode -ne 0 -or $stream.Length -eq 0 -or $stream.Length -gt 65536) {
            throw 'Cannot read the private backup profile.'
        }
        return ,$stream.ToArray()
    } finally {
        [Array]::Clear($stream.GetBuffer(),0,$stream.Capacity)
        $stream.Dispose()
        $p.Dispose()
    }
}
$plain = $null
$source = $null
try {
    if ($Action -eq 'Save') {
        $source = Read-Profile
        $encrypted = [Security.Cryptography.ProtectedData]::Protect($source,$null,'CurrentUser')
        [IO.Directory]::CreateDirectory($folder) | Out-Null
        $tmp = Join-Path $folder ([IO.Path]::GetRandomFileName())
        [IO.File]::WriteAllBytes($tmp,$encrypted)
        [IO.File]::Move($tmp,$file,$true)
    }
    $plain = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($file),$null,'CurrentUser')
    if ($Action -ne 'Install') {
        if ($null -eq $source) { $source = Read-Profile }
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($source)) -ne
            [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($plain))) {
            throw 'The saved profile differs from the printer.'
        }
        Write-Host "Encrypted profile verified at $file"
        return
    }
    $p = Open-Printer 'cd /usr/data && { test -d K1-Max-CFS-Mod || git clone --single-branch --branch k1-cfs https://github.com/StofflHD/K1-Max-CFS-Mod.git </dev/null; } && cd K1-Max-CFS-Mod && sh helper.sh install --fresh --backup --backup-stdin'
    try {
        $p.StandardInput.BaseStream.Write($plain,0,$plain.Length)
        $p.StandardInput.Close()
        $p.StandardOutput.ReadToEnd() | Write-Host
        $p.WaitForExit()
        if ($p.ExitCode -ne 0) { throw 'Installation failed. Review the printer output.' }
    } finally { $p.Dispose() }
} finally {
    foreach ($bytes in @($plain,$source)) {
        if ($null -ne $bytes) { [Array]::Clear($bytes,0,$bytes.Length) }
    }
}
