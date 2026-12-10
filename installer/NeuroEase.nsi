Unicode True
Name "NeuroEase"
OutFile "..\release\NeuroEase_Setup_v1.0.0.exe"
InstallDir "$LOCALAPPDATA\Programs\NeuroEase"
InstallDirRegKey HKCU "Software\NeuroEase" "InstallDir"
RequestExecutionLevel user

!include "MUI2.nsh"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "NeuroEase"
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "..\dist\NeuroEase\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\NeuroEase"
  CreateShortcut "$SMPROGRAMS\NeuroEase\NeuroEase.lnk" "$INSTDIR\NeuroEase.exe"
  WriteRegStr HKCU "Software\NeuroEase" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NeuroEase" "DisplayName" "NeuroEase"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NeuroEase" "DisplayVersion" "1.0.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NeuroEase" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd

Section /o "Desktop shortcut"
  CreateShortcut "$DESKTOP\NeuroEase.lnk" "$INSTDIR\NeuroEase.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\NeuroEase.lnk"
  Delete "$SMPROGRAMS\NeuroEase\NeuroEase.lnk"
  RMDir "$SMPROGRAMS\NeuroEase"
  Delete "$INSTDIR\NeuroEase.exe"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\_internal"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\NeuroEase"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NeuroEase"
SectionEnd
