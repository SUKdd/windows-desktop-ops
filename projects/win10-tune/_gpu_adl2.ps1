# _gpu_adl2.ps1 -- 只读：ADL 正确枚举适配器（用 iAdapterIndex，不是数组下标）再问显卡
# 走普通 SSH（session 0）跑，不进直播台。
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '########## AMD Display Library 正确枚举 ##########'

$src = @'
using System;
using System.Runtime.InteropServices;
public static class Adl2 {
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    public delegate IntPtr MallocCb(int size);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Main_Control_Create(MallocCb cb, int enumConnected, out IntPtr ctx);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Main_Control_Destroy(IntPtr ctx);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Adapter_NumberOfAdapters_Get(IntPtr ctx, out int num);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Adapter_AdapterInfo_Get(IntPtr ctx, IntPtr buf, int size);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Adapter_Active_Get(IntPtr ctx, int idx, out int active);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Overdrive5_Temperature_Get(IntPtr ctx, int idx, int ctrl, ref AdlTemp t);
    [DllImport("atiadlxx.dll", CallingConvention = CallingConvention.Cdecl)]
    public static extern int ADL2_Overdrive5_CurrentActivity_Get(IntPtr ctx, int idx, ref AdlAct a);
    [StructLayout(LayoutKind.Sequential)]
    public struct AdlTemp { public int iSize; public int iTemperature; }
    [StructLayout(LayoutKind.Sequential)]
    public struct AdlAct {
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

try {
    Add-Type -TypeDefinition $src -ErrorAction Stop
} catch {
    Say ('   编译失败：' + $_.Exception.Message)
    return
}

$ENTRY = 1820   # sizeof(ADLAdapterInfo)，ADL_MAX_PATH=256
$buf = [Runtime.InteropServices.Marshal]::AllocHGlobal(131072)
$mbuf = [Runtime.InteropServices.Marshal]::AllocHGlobal(131072)
$cb = [Adl2+MallocCb] { param($n) return $mbuf }
$ctx = [IntPtr]::Zero
$rc = [Adl2]::ADL2_Main_Control_Create($cb, 0, [ref]$ctx)
Say ("   Main_Control_Create rc = " + $rc)
if ($rc -ne 0 -or $ctx -eq [IntPtr]::Zero) { Say '   拿不到 ADL 上下文，退出'; return }

$n = 0
[void][Adl2]::ADL2_Adapter_NumberOfAdapters_Get($ctx, [ref]$n)
Say ("   适配器数量 = " + $n)

for ($i = 0; $i -lt $n; $i++) { [Runtime.InteropServices.Marshal]::WriteInt32($buf, $i * $ENTRY, $ENTRY) }
$rcInfo = [Adl2]::ADL2_Adapter_AdapterInfo_Get($ctx, $buf, $n * $ENTRY)
Say ("   AdapterInfo_Get rc = " + $rcInfo)

for ($i = 0; $i -lt $n; $i++) {
    $o = $i * $ENTRY
    $idx = [Runtime.InteropServices.Marshal]::ReadInt32($buf, $o + 4)
    $bus = [Runtime.InteropServices.Marshal]::ReadInt32($buf, $o + 264)
    $dev = [Runtime.InteropServices.Marshal]::ReadInt32($buf, $o + 268)
    $fnc = [Runtime.InteropServices.Marshal]::ReadInt32($buf, $o + 272)
    $vid = [Runtime.InteropServices.Marshal]::ReadInt32($buf, $o + 276)
    $nameP = [IntPtr]::new($buf.ToInt64() + $o + 280)
    $pnpP = [IntPtr]::new($buf.ToInt64() + $o + 1560)
    $name = [Runtime.InteropServices.Marshal]::PtrToStringAnsi($nameP)
    $pnp = [Runtime.InteropServices.Marshal]::PtrToStringAnsi($pnpP)

    Say ("   ---- 数组第 {0} 项" -f $i)
    Say ("        iAdapterIndex = {0}   VendorID = 0x{1:X4}   PCI {2}:{3}.{4}" -f $idx, $vid, $bus, $dev, $fnc)
    Say ("        AdapterName   = " + $name)
    Say ("        PNPString     = " + $pnp)

    $act = -1
    $rca = [Adl2]::ADL2_Adapter_Active_Get($ctx, $idx, [ref]$act)
    $t = New-Object Adl2+AdlTemp
    $t.iSize = 8
    $rct = [Adl2]::ADL2_Overdrive5_Temperature_Get($ctx, $idx, 0, [ref]$t)
    $a = New-Object Adl2+AdlAct
    $a.iSize = 36
    $rcc = [Adl2]::ADL2_Overdrive5_CurrentActivity_Get($ctx, $idx, [ref]$a)
    $tstr = 'rc=' + $rct
    if ($rct -eq 0) { $tstr = ('{0:N1} °C' -f ($t.iTemperature / 1000.0)) }
    Say ("        Active_Get rc={0} active={1}   温度: {2}" -f $rca, $act, $tstr)
    if ($rcc -eq 0) {
        Say ("        核心频率={0}  显存频率={1}  负载={2}%  电压={3}mV" -f $a.iEngineClock, $a.iMemoryClock, $a.iActivityPercent, $a.iVddc)
    } else {
        Say ("        CurrentActivity rc=" + $rcc)
    }
}

[void][Adl2]::ADL2_Main_Control_Destroy($ctx)
[Runtime.InteropServices.Marshal]::FreeHGlobal($buf)
[Runtime.InteropServices.Marshal]::FreeHGlobal($mbuf)
Say '########## 完 ##########'
