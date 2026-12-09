# -*- coding: utf-8 -*-
"""切换默认录音设备（IPolicyConfig）。用法：set_default_mic.py <设备名片段>"""

import sys
import ctypes
from ctypes import POINTER, c_int, c_void_p, c_wchar_p, c_long

import comtypes
from comtypes import GUID, COMMETHOD, HRESULT, IUnknown
from pycaw.utils import AudioUtilities


class IPolicyConfig(IUnknown):
    _iid_ = GUID("{f8679f50-850a-41cf-9c72-430f290290c8}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetMixFormat",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["out"], POINTER(c_void_p), "ppFormat")),
        COMMETHOD([], HRESULT, "GetDeviceFormat",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_int, "bDefault"),
                  (["out"], POINTER(c_void_p), "ppFormat")),
        COMMETHOD([], HRESULT, "ResetDeviceFormat",
                  (["in"], c_wchar_p, "pszDeviceName")),
        COMMETHOD([], HRESULT, "SetDeviceFormat",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_void_p, "pEndpointFormat"),
                  (["in"], c_void_p, "pMixFormat")),
        COMMETHOD([], HRESULT, "GetProcessingPeriod",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_int, "bDefault"),
                  (["out"], POINTER(c_long), "pmftDefaultPeriod"),
                  (["out"], POINTER(c_long), "pmftMinimumPeriod")),
        COMMETHOD([], HRESULT, "SetProcessingPeriod",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_void_p, "pmftPeriod")),
        COMMETHOD([], HRESULT, "GetShareMode",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["out"], POINTER(c_void_p), "pMode")),
        COMMETHOD([], HRESULT, "SetShareMode",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_void_p, "mode")),
        COMMETHOD([], HRESULT, "GetPropertyValue",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_void_p, "key"),
                  (["out"], POINTER(c_void_p), "pv")),
        COMMETHOD([], HRESULT, "SetPropertyValue",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_void_p, "key"),
                  (["in"], c_void_p, "pv")),
        COMMETHOD([], HRESULT, "SetDefaultEndpoint",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_int, "role")),
        COMMETHOD([], HRESULT, "SetEndpointVisibility",
                  (["in"], c_wchar_p, "pszDeviceName"),
                  (["in"], c_int, "bVisible")),
    ]


CLSID_PolicyConfigClient = GUID("{870af99c-171d-4f9e-af0d-e63df40c2bc9}")


def set_default(device_id, roles=(0, 1, 2)):
    obj = comtypes.CoCreateInstance(CLSID_PolicyConfigClient, interface=IPolicyConfig,
                                    clsctx=comtypes.CLSCTX_ALL)
    for role in roles:
        obj.SetDefaultEndpoint(device_id, role)
    return True


def main():
    spec = sys.argv[1] if len(sys.argv) > 1 else None
    if not spec:
        print("录音设备：")
        for d in AudioUtilities.GetAllDevices():
            if "{0.0.1.00000000}" in d.id:
                print(f"  {d.FriendlyName}   id={d.id}")
        return

    target = None
    for d in AudioUtilities.GetAllDevices():
        if "{0.0.1.00000000}" not in d.id:
            continue
        if "active" not in str(d.state).lower():
            continue
        if spec.lower() in d.FriendlyName.lower():
            target = d
            break
    if target is None:
        print(f"没找到含 {spec!r} 的录音设备")
        return
    set_default(target.id)
    print(f"已设为默认录音设备：{target.FriendlyName}")


if __name__ == "__main__":
    main()
