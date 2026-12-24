#define UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE app,HINSTANCE prev,LPWSTR args,int show) {
    wchar_t root[4096],python[4200],cmd[8500];
    DWORD n=GetModuleFileNameW(NULL,root,4096);
    if(!n||n>=4096) return 1;
    *wcsrchr(root,L'\\')=0;
    swprintf(python,4200,L"%ls\\runtime\\pythonw.exe",root);
    swprintf(cmd,8500,L"\"%ls\" \"%ls\\start.py\"",python,root);
    STARTUPINFOW si={sizeof(si)};
    PROCESS_INFORMATION pi={0};
    if(!CreateProcessW(python,cmd,NULL,NULL,FALSE,0,NULL,root,&si,&pi)){
        MessageBoxW(NULL,L"Extract the complete portable ZIP first. For the source edition, run Setup.bat.",L"Subora",MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
