# _gpu_opencl.ps1 -- 只读性质：用 OpenCL 直接让独显算一道题（不改任何系统设置）
# 走普通 SSH（session 0）跑。这是"绕过显示链路、直接验证 GPU 能不能干活"的硬测试。
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '########## 0. OpenCL 运行时是否装着 ##########'
foreach ($f in @('C:\Windows\System32\OpenCL.dll', 'C:\Windows\System32\amdocl64.dll', 'C:\Windows\System32\amdocl.dll')) {
    if (Test-Path $f) {
        $i = Get-Item $f
        Say ("   有 " + $f + "  版本=" + $i.VersionInfo.FileVersion + "  日期=" + $i.LastWriteTime.ToString('yyyy-MM-dd'))
    } else { Say ("   没有 " + $f) }
}
Say '   --- OpenCL ICD 注册（谁提供 OpenCL 实现）---'
$kv = 'HKLM:\SOFTWARE\Khronos\OpenCL\Vendors'
if (Test-Path $kv) {
    $it = Get-Item $kv
    foreach ($n in $it.GetValueNames()) { Say ("     " + $n + "  =  " + $it.GetValue($n)) }
} else { Say '     ICD 注册键不存在' }

Say ''
Say '########## 1. 枚举 OpenCL 平台与设备 ##########'
$src = @'
using System;
using System.Text;
using System.Runtime.InteropServices;

public static class ClProbe {
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clGetPlatformIDs(uint n, IntPtr[] p, out uint num);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clGetPlatformInfo(IntPtr p, uint param, IntPtr sz, byte[] val, out IntPtr ret);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clGetDeviceIDs(IntPtr plat, ulong type, uint n, IntPtr[] d, out uint num);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clGetDeviceInfo(IntPtr d, uint param, IntPtr sz, byte[] val, out IntPtr ret);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr clCreateContext(IntPtr props, uint n, IntPtr[] d, IntPtr cb, IntPtr ud, out int err);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr clCreateCommandQueue(IntPtr ctx, IntPtr d, ulong props, out int err);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr clCreateBuffer(IntPtr ctx, ulong flags, IntPtr size, IntPtr host, out int err);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr clCreateProgramWithSource(IntPtr ctx, uint n, string[] src, IntPtr[] lens, out int err);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clBuildProgram(IntPtr prog, uint n, IntPtr[] d, string opts, IntPtr cb, IntPtr ud);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clGetProgramBuildInfo(IntPtr prog, IntPtr d, uint param, IntPtr sz, byte[] val, out IntPtr ret);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr clCreateKernel(IntPtr prog, string name, out int err);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clSetKernelArg(IntPtr k, uint i, IntPtr sz, IntPtr val);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clEnqueueNDRangeKernel(IntPtr q, IntPtr k, uint dim, IntPtr off, IntPtr[] gws, IntPtr[] lws, uint nw, IntPtr w, IntPtr e);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clEnqueueReadBuffer(IntPtr q, IntPtr b, uint blocking, IntPtr off, IntPtr sz, IntPtr ptr, uint nw, IntPtr w, IntPtr e);
    [DllImport("OpenCL.dll", CallingConvention=CallingConvention.Cdecl)]
    static extern int clFinish(IntPtr q);

    static string S(byte[] b) {
        int k = 0; while (k < b.Length && b[k] != 0) k++;
        return Encoding.ASCII.GetString(b, 0, k);
    }

    public static string Run() {
        StringBuilder sb = new StringBuilder();
        uint np = 0;
        int rc = clGetPlatformIDs(0, null, out np);
        sb.AppendLine("   clGetPlatformIDs rc=" + rc + "   平台数=" + np);
        if (rc != 0 || np == 0) { sb.AppendLine("   没有可用的 OpenCL 平台"); return sb.ToString(); }
        IntPtr[] plats = new IntPtr[np];
        clGetPlatformIDs(np, plats, out np);

        for (uint i = 0; i < np; i++) {
            byte[] pb = new byte[1024]; IntPtr rl;
            clGetPlatformInfo(plats[i], 0x0900, (IntPtr)1024, pb, out rl);
            string pname = S(pb);
            clGetPlatformInfo(plats[i], 0x0902, (IntPtr)1024, pb, out rl);
            string pver = S(pb);
            sb.AppendLine("   平台 #" + i + " : " + pname + "   (" + pver + ")");

            uint nd = 0;
            rc = clGetDeviceIDs(plats[i], 0xFFFFFFFFUL, 0, null, out nd);
            sb.AppendLine("      clGetDeviceIDs(ALL) rc=" + rc + "   设备数=" + nd);
            if (nd == 0) continue;
            IntPtr[] devs = new IntPtr[nd];
            clGetDeviceIDs(plats[i], 0xFFFFFFFFUL, nd, devs, out nd);

            for (uint j = 0; j < nd; j++) {
                byte[] db = new byte[4096]; IntPtr dr;
                clGetDeviceInfo(devs[j], 0x102B, (IntPtr)4096, db, out dr); string dn = S(db);
                clGetDeviceInfo(devs[j], 0x102C, (IntPtr)4096, db, out dr); string dv = S(db);
                clGetDeviceInfo(devs[j], 0x102F, (IntPtr)4096, db, out dr); string dver = S(db);
                clGetDeviceInfo(devs[j], 0x102D, (IntPtr)4096, db, out dr); string drv = S(db);
                sb.AppendLine("      设备 #" + j + " : " + dn);
                sb.AppendLine("          厂商 = " + dv);
                sb.AppendLine("          设备版本 = " + dver + "   驱动版本 = " + drv);
            }

            // ---- 真的跑一段 ----
            sb.AppendLine("      === 在这块设备上实际执行一段计算 ===");
            int err;
            IntPtr ctx = clCreateContext(IntPtr.Zero, nd, devs, IntPtr.Zero, IntPtr.Zero, out err);
            sb.AppendLine("      clCreateContext err=" + err);
            if (err != 0) continue;

            IntPtr q = clCreateCommandQueue(ctx, devs[0], 0, out err);
            sb.AppendLine("      clCreateCommandQueue err=" + err);
            if (err != 0) continue;

            int N = 4096;
            int[] ha = new int[N], hb = new int[N];
            for (int t = 0; t < N; t++) { ha[t] = t + 3; hb[t] = 7; }
            IntPtr pa = Marshal.AllocHGlobal(N * 4), pb2 = Marshal.AllocHGlobal(N * 4), pc = Marshal.AllocHGlobal(N * 4);
            Marshal.Copy(ha, 0, pa, N); Marshal.Copy(hb, 0, pb2, N);

            IntPtr ba = clCreateBuffer(ctx, (1UL << 2) | (1UL << 5), (IntPtr)(N * 4), pa, out err);
            IntPtr bb = clCreateBuffer(ctx, (1UL << 2) | (1UL << 5), (IntPtr)(N * 4), pb2, out err);
            IntPtr bc = clCreateBuffer(ctx, (1UL << 1), (IntPtr)(N * 4), IntPtr.Zero, out err);
            sb.AppendLine("      三个显存缓冲区 err=" + err);

            string[] srcs = new string[] {
                "__kernel void wbtest(__global const int* a, __global const int* b, __global int* c) { int i = get_global_id(0); c[i] = a[i] * b[i] + 1; }"
            };
            IntPtr prog = clCreateProgramWithSource(ctx, 1, srcs, null, out err);
            sb.AppendLine("      clCreateProgramWithSource err=" + err);
            int brc = clBuildProgram(prog, 0, null, null, IntPtr.Zero, IntPtr.Zero);
            sb.AppendLine("      clBuildProgram rc=" + brc);
            if (brc != 0) {
                byte[] log = new byte[8192]; IntPtr lr;
                clGetProgramBuildInfo(prog, devs[0], 0x1183, (IntPtr)8192, log, out lr);
                sb.AppendLine("      编译日志: " + S(log));
                continue;
            }
            IntPtr kern = clCreateKernel(prog, "wbtest", out err);
            sb.AppendLine("      clCreateKernel err=" + err);
            if (err != 0) continue;

            IntPtr ah = Marshal.AllocHGlobal(8), bh = Marshal.AllocHGlobal(8), ch = Marshal.AllocHGlobal(8);
            Marshal.WriteIntPtr(ah, ba); Marshal.WriteIntPtr(bh, bb); Marshal.WriteIntPtr(ch, bc);
            clSetKernelArg(kern, 0, (IntPtr)8, ah);
            clSetKernelArg(kern, 1, (IntPtr)8, bh);
            clSetKernelArg(kern, 2, (IntPtr)8, ch);

            IntPtr[] gws = new IntPtr[] { (IntPtr)N };
            int krc = clEnqueueNDRangeKernel(q, kern, 1, IntPtr.Zero, gws, null, 0, IntPtr.Zero, IntPtr.Zero);
            sb.AppendLine("      clEnqueueNDRangeKernel rc=" + krc);
            int frc = clFinish(q);
            sb.AppendLine("      clFinish rc=" + frc);
            int rrc = clEnqueueReadBuffer(q, bc, 1, IntPtr.Zero, (IntPtr)(N * 4), pc, 0, IntPtr.Zero, IntPtr.Zero);
            sb.AppendLine("      clEnqueueReadBuffer rc=" + rrc);

            int[] hc = new int[N];
            Marshal.Copy(pc, hc, 0, N);
            int bad = 0;
            for (int t = 0; t < N; t++) { if (hc[t] != (t + 3) * 7 + 1) bad++; }
            sb.AppendLine("      >>> 期望 c[0]=" + ((0 + 3) * 7 + 1) + "  实得 c[0]=" + hc[0]);
            sb.AppendLine("      >>> 期望 c[4095]=" + ((4095 + 3) * 7 + 1) + "  实得 c[4095]=" + hc[4095]);
            sb.AppendLine("      >>> 4096 个结果里错误 " + bad + " 个");
            if (bad == 0) sb.AppendLine("      >>>>>> ★ 这块 GPU 真的算出来了，结果全部正确 ★ <<<<<<");
            else sb.AppendLine("      >>>>>> 结果有错，需要进一步判断 <<<<<<");

            Marshal.FreeHGlobal(pa); Marshal.FreeHGlobal(pb2); Marshal.FreeHGlobal(pc);
            Marshal.FreeHGlobal(ah); Marshal.FreeHGlobal(bh); Marshal.FreeHGlobal(ch);
        }
        return sb.ToString();
    }
}
'@

try {
    Add-Type -TypeDefinition $src -ErrorAction Stop
    Say '   C# 互操作编译成功'
    Say ''
    Say ([ClProbe]::Run())
} catch {
    Say ('   OpenCL 探测失败：' + $_.Exception.Message)
}
Say '########## 完 ##########'
