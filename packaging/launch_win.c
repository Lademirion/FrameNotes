/* SPDX-License-Identifier: GPL-3.0-only */
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int show) {
    static wchar_t d[32768], cmd[65536];
    GetModuleFileNameW(NULL, d, 32768);
    *wcsrchr(d, L'\\') = 0;
    _snwprintf(cmd, 65535, L"\"%ls\\program\\python\\pythonw.exe\" -I -B \"%ls\\program\\app\\main.py\" %ls", d, d, args);
    STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, d, &si, &pi)) {
        MessageBoxW(NULL, L"The 'program' folder next to FrameNotes.exe is missing or incomplete.\n\nUnzip the whole download first, then start FrameNotes.exe from the unzipped folder.", L"FrameNotes", MB_ICONERROR);
        return 1;
    }
    return 0;
}
