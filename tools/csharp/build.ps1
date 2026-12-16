# 编译 C# 导出器（需要 .NET Framework 4.x csc.exe 与 GARbroMod 的 DLL）
# 用法: .\build.ps1 -GARbroModDir <GARbroMod目录>
param(
  [Parameter(Mandatory=$true)][string]$GARbroModDir
)

$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$wpf = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\WPF'
$fx  = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319'

$common = @(
  "/nologo",
  "/r:$GARbroModDir\GameRes.dll",
  "/r:$GARbroModDir\ArcFormats.dll",
  "/r:$wpf\PresentationCore.dll",
  "/r:$wpf\WindowsBase.dll",
  "/r:$fx\System.Xaml.dll"
)

# 每个工具: 源文件名 -> 输出 exe 名（按需增删）
$tools = @(
  @{ src='batch_xp3.cs';     out='batch_xp3.exe' },
  @{ src='batch_extract.cs'; out='batch_extract.exe' },
  @{ src='extract_pimg.cs';  out='extract_pimg.exe' },
  @{ src='tlg2png.cs';       out='tlg2png.exe' },
  @{ src='paz_extract.cs';   out='paz_extract.exe' },
  @{ src='qlie_extract.cs';  out='qlie_extract.exe' },
  @{ src='otome_extract.cs'; out='otome_extract.exe' },
  @{ src='diag_types.cs';    out='diag_types.exe' }
)

Push-Location $PSScriptRoot
foreach ($t in $tools) {
  if (-not (Test-Path $t.src)) { Write-Warning "skip missing $($t.src)"; continue }
  Write-Host "compile $($t.src) -> $($t.out)"
  & $csc @common "/out:$($GARbroModDir)\$($t.out)" $t.src 2>&1 | Select-Object -First 10
}
Pop-Location
Write-Host "done. 生成的 exe 在 GARbroMod 目录（运行时需该目录的 DLL）。"
