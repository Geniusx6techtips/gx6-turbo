; GX6 Turbo Windows installer (NSIS) — user-space, no admin.
; Created by GeniusX6 (Adhip Pandey). MIT licence.
; Build on Windows:  makensis packaging\installer.nsi
; (The shipped .exe is built from packaging/installer.c via
;  packaging/build-exe.sh; this script produces an equivalent install.)
Unicode True
RequestExecutionLevel user
Name "GX6 Turbo"
OutFile "..\dist\gx6-turbo-1.2.0-setup.exe"
InstallDir "$LOCALAPPDATA\GX6\Turbo"
VIProductVersion "1.2.0.0"
VIAddVersionKey "ProductName" "GX6 Turbo"
VIAddVersionKey "CompanyName" "GeniusX6 (Adhip Pandey)"
VIAddVersionKey "FileDescription" "GX6 Turbo installer — run a bigger LLM on the GPU you already own"
VIAddVersionKey "FileVersion" "1.2.0"

Page directory
Page instfiles

Section "GX6 Turbo"
  SetOutPath "$INSTDIR"
  File "..\gx6_turbo.py"
  File "..\README.md"
  File "..\CHANGELOG.md"
  File "..\LICENSE"
  CreateDirectory "$INSTDIR\bin"
  FileOpen $0 "$INSTDIR\bin\gx6-turbo.cmd" w
  FileWrite $0 "@echo off$\r$\n"
  FileWrite $0 "where py >nul 2>nul && (py $\"%~dp0..\gx6_turbo.py$\" %* & exit /b %ERRORLEVEL%)$\r$\n"
  FileWrite $0 "python $\"%~dp0..\gx6_turbo.py$\" %*$\r$\n"
  FileClose $0
  WriteUninstaller "$INSTDIR\uninstall.exe"
  ; Append bin to the user PATH if absent.
  ReadRegStr $1 HKCU "Environment" "Path"
  StrCpy $2 "$INSTDIR\bin"
  Push $1
  Push $2
  Call StrContains
  Pop $3
  StrCmp $3 "" 0 path_done
  WriteRegExpandStr HKCU "Environment" "Path" "$1;$2"
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
  path_done:
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo" "DisplayName" "GX6 Turbo"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo" "DisplayVersion" "1.2.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo" "Publisher" "GeniusX6 (Adhip Pandey)"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo" "UninstallString" "$\"$INSTDIR\uninstall.exe$\""
  DetailPrint "Open a NEW terminal, then: gx6-turbo explain"
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\bin\gx6-turbo.cmd"
  RMDir "$INSTDIR\bin"
  Delete "$INSTDIR\gx6_turbo.py"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\CHANGELOG.md"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GX6Turbo"
  ; Note: user PATH entry for $INSTDIR\bin is left in place (harmless);
  ; remove it in Settings > Environment Variables if desired.
SectionEnd

; StrContains: adapted from the NSIS Wiki StrContains example
; (NSIS is distributed under the zlib/libpng licence); credit
; retained here. Haystack, needle on stack -> match or "" pushed.
Function StrContains
  Exch $R1
  Exch
  Exch $R2
  Push $R3
  Push $R4
  Push $R5
  StrLen $R3 $R1
  StrCpy $R4 0
  loop:
    StrCpy $R5 $R2 $R3 $R4
    StrCmp $R5 $R1 found
    StrCmp $R5 "" notfound
    IntOp $R4 $R4 + 1
    Goto loop
  found:
    StrCpy $R1 $R2 "" $R4
    Goto done
  notfound:
    StrCpy $R1 ""
  done:
    Pop $R5
    Pop $R4
    Pop $R3
    Pop $R2
    Exch $R1
FunctionEnd
