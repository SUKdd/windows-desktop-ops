# 只读：用 DXGI 枚举系统里到底有几个图形适配器
# 说明：session 0（SSH）里 DXGI 可能受限；若工厂创建失败，改走直播台在会话 1 执行。
$ErrorActionPreference = 'SilentlyContinue'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public class WbDxgiProbe {
    [DllImport("dxgi.dll", SetLastError = true)]
    private static extern int CreateDXGIFactory(ref Guid riid, out IntPtr ppFactory);

    [ComImport, Guid("7b7166ec-21c7-44ae-b21a-ae91e3f2a0e8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IDXGIFactory {
        int SetPrivateData(ref Guid Name, uint DataSize, IntPtr pData);
        int SetPrivateDataInterface(ref Guid Name, [MarshalAs(UnmanagedType.IUnknown)] object pUnknown);
        int GetPrivateData(ref Guid Name, ref uint pDataSize, IntPtr pData);
        int GetParent(ref Guid riid, out IntPtr ppParent);
        int EnumAdapters(uint Adapter, out IntPtr ppAdapter);
        int MakeWindowAssociation(IntPtr WindowHandle, uint Flags);
        int GetWindowAssociation(out IntPtr pWindowHandle);
        int CreateSwapChain(IntPtr pDevice, IntPtr pDesc, out IntPtr ppSwapChain);
        int CreateSoftwareAdapter(IntPtr Module, out IntPtr ppAdapter);
    }

    public static string Run() {
        var sb = new StringBuilder();
        var iid = new Guid("7b7166ec-21c7-44ae-b21a-ae91e3f2a0e8");
        IntPtr pFac = IntPtr.Zero;
        int hr = CreateDXGIFactory(ref iid, out pFac);
        sb.AppendLine("CreateDXGIFactory hr = 0x" + hr.ToString("X8"));
        if (hr != 0 || pFac == IntPtr.Zero) {
            sb.AppendLine(">>> 工厂创建失败，DXGI 在当前会话不可用");
            return sb.ToString();
        }
        IDXGIFactory fac = (IDXGIFactory)Marshal.GetObjectForIUnknown(pFac);
        uint n = 0;
        for (uint i = 0; i < 8; i++) {
            IntPtr pAd = IntPtr.Zero;
            int hr2 = fac.EnumAdapters(i, out pAd);
            if (hr2 != 0) {
                sb.AppendLine("EnumAdapters(" + i + ") -> 无  (hr=0x" + hr2.ToString("X8") + ")");
                break;
            }
            n++;
            sb.AppendLine("EnumAdapters(" + i + ") -> 有");
            Marshal.Release(pAd);
        }
        sb.AppendLine(">>> DXGI 可见的图形适配器数量 = " + n);
        Marshal.Release(pFac);
        return sb.ToString();
    }
}
'@

Write-Host '===== DXGI 适配器枚举 =====' -ForegroundColor Cyan
Write-Host ('  当前会话 ID: ' + (Get-Process -Id $PID).SessionId)
Write-Host ''
Write-Host ([WbDxgiProbe]::Run())

Write-Host ''
Write-Host '===== 对照：GPU 计数器里的适配器 =====' -ForegroundColor Cyan
$MemAll = Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
if ($MemAll) {
    foreach ($Sample in $MemAll.CounterSamples) { Write-Host ('  ' + $Sample.InstanceName) }
} else {
    Write-Host '  读不到' -ForegroundColor Yellow
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
