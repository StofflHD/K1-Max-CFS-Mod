#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Save','Verify','Install','Reset')]
    [string]$Action = 'Install',
    [string]$Printer = 'root@10.0.0.137',
    [string]$Identity = "$HOME/.ssh/k1max_ecdsa",
    [switch]$PasswordLogin
)
$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'K1-Max-CFS-Mod'
$file = Join-Path $folder '.env'
$sshPath = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$sshOptions = @('-F','none','-T','-a','-x','-o','BatchMode=yes','-o','IdentitiesOnly=yes',
    '-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','ConnectTimeout=10',
    '-i',$Identity,$Printer)
$passwordOptions = @('-F','none','-T','-a','-x','-o','StrictHostKeyChecking=yes',
        '-o','UpdateHostKeys=no','-o','ConnectTimeout=10','-o','NumberOfPasswordPrompts=1',
        '-o','PreferredAuthentications=password,keyboard-interactive',$Printer)
if ($PasswordLogin -and $Action -ne 'Reset') {
    $sshOptions = $passwordOptions
}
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
function Invoke-Printer([string]$Command) {
    $p = Open-Printer $Command
    try {
        $p.StandardInput.Close()
        $result = $p.StandardOutput.ReadToEnd()
        $p.WaitForExit()
        if ($p.ExitCode -ne 0) { throw "SSH command failed with exit code $($p.ExitCode)." }
        return $result.Trim()
    } finally { $p.Dispose() }
}

function Reset-Printer {
    $preflight = @'
import json,urllib.request,pathlib
url="http://127.0.0.1:7125/printer/objects/query?webhooks=state&print_stats=state&virtual_sdcard=is_active&pause_resume=is_paused&motion_report=live_velocity&AFC=current_state,current_toolchange&extruder=temperature,target,power&heater_bed=temperature,target,power"
with urllib.request.urlopen(url,timeout=5) as response:
    s=json.load(response)["result"]["status"]
if not (s["webhooks"]["state"]=="ready" and s["print_stats"]["state"] in ("standby","complete","cancelled")
        and not s["virtual_sdcard"]["is_active"] and not s["pause_resume"]["is_paused"]
        and abs(s["motion_report"]["live_velocity"])<1e-10
        and s["AFC"]["current_state"]=="Idle" and s["AFC"]["current_toolchange"]==-1
        and all(s[h]["target"]==s[h]["power"]==0 and s[h]["temperature"]<50 for h in ("extruder","heater_bed"))):
    raise SystemExit("Printer must be idle with both heaters below 50 C.")
print(pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip())
'@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($preflight))
    $check = "test -x /etc/init.d/S58factoryreset && python3 -I -B -c `"import base64;exec(base64.b64decode('$encoded'))`""
    $before = Invoke-Printer $check
    if ($before -notmatch '^[a-f0-9-]{36}$') { throw 'Cannot confirm the printer boot ID.' }
    Write-Host "Factory reset will erase printer settings, G-code, local backups and SSH access on $Printer."
    Write-Host 'The installer restores the private .env and supported printer settings from GitHub.'
    if ((Read-Host 'Type RESET to continue') -cne 'RESET') { throw 'Reset cancelled.' }
    if ((Invoke-Printer $check) -ne $before) { throw 'Printer state changed. Reset cancelled.' }
    $p = Open-Printer '/etc/init.d/S58factoryreset reset'
    try {
        $p.StandardInput.Close()
        $message = $p.StandardOutput.ReadToEnd()
        $p.WaitForExit()
        if ($message -notmatch 'Executing factory reset') {
            throw 'Reset acknowledgement missing. Check the printer before continuing. Do not retry automatically.'
        }
    } finally { $p.Dispose() }
    Write-Host 'Waiting for reboot. Enable root SSH on the printer if required.'
    if ($PasswordLogin) { $script:sshOptions = $passwordOptions }
    $deadline = [DateTime]::UtcNow.AddMinutes(10)
    do {
        Start-Sleep -Seconds 5
        if ($PasswordLogin) {
            $socket = [Net.Sockets.TcpClient]::new()
            try {
                if (-not $socket.ConnectAsync(($Printer.Split('@')[-1]),22).Wait(2000)) { continue }
            } catch { continue } finally { $socket.Dispose() }
            $after = Invoke-Printer 'cat /proc/sys/kernel/random/boot_id'
        } else {
            try { $after = Invoke-Printer 'cat /proc/sys/kernel/random/boot_id' } catch { continue }
        }
        if ($after -match '^[a-f0-9-]{36}$' -and $after -ne $before) { return }
    } while ([DateTime]::UtcNow -lt $deadline)
    throw 'Reboot or SSH access could not be verified. Restore root SSH and run -Action Install -PasswordLogin if needed.'
}

$plain = $null
$source = $null
try {
    if ($Action -eq 'Save') {
        $source = Read-Profile
        [IO.Directory]::CreateDirectory($folder) | Out-Null
        $tmp = Join-Path $folder ([IO.Path]::GetRandomFileName())
        [IO.File]::WriteAllBytes($tmp,$source)
        [IO.File]::Move($tmp,$file,$true)
    }
    $plain = [IO.File]::ReadAllBytes($file)
    $restore = '--restore-backup'
    if ($Action -ne 'Install') {
        if ($null -eq $source) { $source = Read-Profile }
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($source)) -ne
            [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($plain))) {
            throw 'The saved profile differs from the printer.'
        }
        Write-Host "Private profile verified at $file"
        if ($Action -ne 'Reset') { return }
        $check = Invoke-Printer 'cd /usr/data/K1-Max-CFS-Mod && sh helper.sh check --backup --restore-backup'
        if ($check -notmatch 'Verified backup commit: ([a-f0-9]{40})') {
            throw 'Cannot verify the active configuration against GitHub. Reset cancelled.'
        }
        $commit = $Matches[1]
        Write-Host "Verified GitHub backup $commit"
        $restore += " --restore-commit $commit"
        Reset-Printer
    }
    $install = 'cd /usr/data && { test -d K1-Max-CFS-Mod || git clone --single-branch --branch k1-cfs https://github.com/StofflHD/K1-Max-CFS-Mod.git </dev/null; } && cd K1-Max-CFS-Mod && sh helper.sh install --fresh --backup --backup-stdin'
    $p = Open-Printer "$install $restore"
    try {
        $p.StandardInput.BaseStream.Write($plain,0,$plain.Length)
        $p.StandardInput.Close()
        $p.StandardOutput.ReadToEnd() | Write-Host
        $p.WaitForExit()
        if ($p.ExitCode -ne 0) { throw 'Installation failed. Review the printer output.' }
    } finally { $p.Dispose() }
    $source = Read-Profile
    if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($source)) -ne
        [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($plain))) {
        throw 'The printer profile differs from the saved copy.'
    }
    Write-Host 'Klipper-Backup profile restored and verified.'
} finally {
    foreach ($bytes in @($plain,$source)) {
        if ($null -ne $bytes) { [Array]::Clear($bytes,0,$bytes.Length) }
    }
}
