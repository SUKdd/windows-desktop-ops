# _gpu_adl.ps1 -- 只读：用 AMD 自己的驱动库 ADL 直接问显卡"你还活着吗"
# 这个脚本单独走普通 SSH 跑（session 0），不进直播台 —— 万一定时阻塞也不会卡死直播台。
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '########## AMD Display Library (ADL) 直连探测 ##########'

$dll = @('C:\Windows\System32\atiadlxx.dll', 'C:\Windows\System32\atiadlxy.dll')
foreach ($d in $dll) {
    if (Test-Path $d) {
        $i = Get-Item $d
        Say ("   找到 " + $d + "  版本=" + $i.VersionInfo.FileVersion + "  日期=" + $i.LastWriteTime.ToString('yyyy-MM-dd') + "  大小=" + [math]::Round($i.Length / 1KB) + " KB")
    } else { Say ("   没有 " + $d) }
}

try {
    $src = @'
using System;
using System.Runtime.InteropServices;
public static class AdlProbe {
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    public delegate IntPtr MallocCb(int size);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Main_Control_Create(MallocCb cb, int enumConnected, out IntPtr ctx);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Main_Control_Destroy(IntPtr ctx);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Adapter_NumberOfAdapters_Get(IntPtr ctx, out int num);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Adapter_Active_Get(IntPtr ctx, int idx, out int active);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Overdrive5_Temperature_Get(IntPtr ctx, int idx, int ctrl, ref AdlTemp t);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Overdrive5_CurrentActivity_Get(IntPtr ctx, int idx, ref AdlActivity a);
    [StructLayout(LayoutKind.Sequential)]
    public struct AdlTemp { public int iSize; public int iTemperature; }
    [StructLayout(LayoutKind.Sequential)]
    public struct AdlActivity {
        public int iSize;
        public int iEngineClock;
        public int iMemoryClock;
        public int iVddc;
        public int iActivityPercent;
        public int iCurrentPerformanceLevel;
        public int iCurrentBusSpeed;
        public int iCurrentBusLanes;
        public int iMaximumBusLanes;
    }
}
'@
    Add-Type -TypeDefinition $src -ErrorAction Stop
    Say '   C# 互操作代码编译成功'

    $buf = [Runtime.InteropServices.Marshal]::AllocHGlobal(131072)
    $cb = [AdlProbe+MallocCb] { param($n) return $buf }
    $ctx = [IntPtr]::Zero
    $rc = [AdlProbe]::ADL2_Main_Control_Create($cb, 0, [ref]$ctx)
    Say ("   ADL2_Main_Control_Create 返回码 = " + $rc + "   (0 = 成功)")
    if ($rc -eq 0 -and $ctx -ne [IntPtr]::Zero) {
        $n = 0
        $rc2 = [AdlProbe]::ADL2_Adapter_NumberOfAdapters_Get($ctx, [ref]$n)
        Say ("   ADL 看到的适配器数量 = " + $n + "   (rc=" + $rc2 + ")")
        for ($i = 0; $i -lt $n; $i++) {
            $act = -1
            $rca = [AdlProbe]::ADL2_Adapter_Active_Get($ctx, $i, [ref]$act)
            $t = New-Object AdlProbe+AdlTemp
            $t.iSize = 8
            $rct = [AdlProbe]::ADL2_Overdrive5_Temperature_Get($ctx, $i, 0, [ref]$t)
            $tstr = '读取失败 rc=' + $rct
            if ($rct -eq 0) { $tstr = ('{0:N1} °C' -f ($t.iTemperature / 1000.0)) }
            $a = New-Object AdlProbe+AdlActivity
            $a.iSize = 36
            $rcc = [AdlProbe]::ADL2_Overdrive5_CurrentActivity_Get($ctx, $i, [ref]$a)
            Say ("     适配器 #{0}：active={1} (rc={2})   温度={3}" -f $i, $act, $rca, $tstr)
            if ($rcc -eq 0) {
                Say ("        核心频率={0} (10kHz 单位)  显存频率={1}  负载={2}%  电压={3} mV" -f $a.iEngineClock, $a.iMemoryClock, $a.iActivityPercent, $a.iVddc)
            } else {
                Say ("        活动信息读取失败 rc=" + $rcc)
            }
        }
        [void][AdlProbe]::ADL2_Main_Control_Destroy($ctx)
    }
    [Runtime.InteropServices.Marshal]::FreeHGlobal($buf)
} catch {
    Say ('   ADL 探测失败：' + $_.Exception.Message)
}
Say '########## 完 ##########'
