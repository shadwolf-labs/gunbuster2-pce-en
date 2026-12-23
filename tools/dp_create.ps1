# Make one xdelta patch with the real Delta Patcher GUI (create mode, default settings: checksum in the patch on),
# as the user's other translation projects do. Used by tools/dp_make.py. Prints the message Delta Patcher shows.
# usage: powershell -NoProfile -File tools/dp_create.ps1 <original> <modified> <patch out> <description>
param([string]$orig, [string]$modified, [string]$patch, [string]$desc)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public class DPC {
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
foreach ($e in $win.FindAll($T::Descendants, $all)) {                 # mode switch: the arrows button, bottom row
  if ($e.Current.AutomationId -eq '1000' -and $e.Current.ClassName -eq 'Button' -and
      $e.Current.BoundingRectangle.Y -gt $win.Current.BoundingRectangle.Y + 200) {
    [DPC]::PostMessage([IntPtr]$e.Current.NativeWindowHandle, 0xF5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null }
}
Start-Sleep 2
$edits = @(); $create = $null
foreach ($e in $win.FindAll($T::Descendants, $all)) {
  if ($e.Current.ClassName -eq 'Edit') { $edits += ,@($e.Current.BoundingRectangle.Y, [IntPtr]$e.Current.NativeWindowHandle) }
  if ($e.Current.Name -eq 'Create patch') { $create = [IntPtr]$e.Current.NativeWindowHandle }
}
$edits = $edits | Sort-Object { $_[0] }
if ($edits.Count -ne 4 -or -not $create) { "RESULT: create mode not found"; Stop-Process -Id $p.Id -Force; exit 1 }
$vals = @($orig, $modified, $patch, $desc)
for ($k = 0; $k -lt 4; $k++) { [DPC]::SendMessage($edits[$k][1], 0x000C, [IntPtr]::Zero, $vals[$k]) | Out-Null }
[DPC]::PostMessage($create, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
$msg = $null
for ($i = 0; $i -lt 1200 -and -not $msg; $i++) {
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
