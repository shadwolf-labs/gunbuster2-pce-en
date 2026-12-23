# Apply one xdelta patch with the real Delta Patcher GUI (D:\Claude\Delta Patcher - no command-line mode), for the
# release check (tools/dp_check.py). Patches <original> IN PLACE (use a copy). Prints the message Delta Patcher shows.
# usage: powershell -NoProfile -File tools/dp_apply.ps1 <original> <patch>
param([string]$orig, [string]$patch)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public class DPW {
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, string l);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
}
"@
$A = [System.Windows.Automation.AutomationElement]; $T = [System.Windows.Automation.TreeScope]
$all = [System.Windows.Automation.Condition]::TrueCondition
$p = Start-Process "D:\Claude\Delta Patcher\DeltaPatcher.exe" -PassThru
$cond = New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, $p.Id)
$win = $null
for ($i = 0; $i -lt 50 -and -not $win; $i++) { Start-Sleep -Milliseconds 200; $win = $A::RootElement.FindFirst($T::Children, $cond) }
Start-Sleep 1
foreach ($e in $win.FindAll($T::Descendants, $all)) {
  $h = [IntPtr]$e.Current.NativeWindowHandle
  switch ($e.Current.AutomationId) {
    '-31994' { [DPW]::SendMessage($h, 0x000C, [IntPtr]::Zero, $orig) | Out-Null }
    '-31992' { [DPW]::SendMessage($h, 0x000C, [IntPtr]::Zero, $patch) | Out-Null }
    '1002'   { $apply = $h }
  }
}
[DPW]::PostMessage($apply, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null   # BM_CLICK
$msg = $null
for ($i = 0; $i -lt 600 -and -not $msg; $i++) {            # up to 10 minutes for big files
  Start-Sleep 1
  foreach ($w in $A::RootElement.FindAll($T::Children, $cond)) {
    foreach ($e in $w.FindAll($T::Descendants, $all)) {
      $n = $e.Current.Name
      if ($e.Current.ClassName -eq 'Static' -and $n -and $n -ne 'Notice') { $msg = $n }
    }
  }
}
"RESULT: $msg"
Stop-Process -Id $p.Id -Force
