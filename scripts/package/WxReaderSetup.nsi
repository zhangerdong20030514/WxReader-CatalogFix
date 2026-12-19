Unicode true
!include "MUI2.nsh"
Name "WxReader CatalogFix @VERSION@ (@ARCH@)"
OutFile "@OUTPUT@"
RequestExecutionLevel user
SetCompressor zlib
InstallDir "$LOCALAPPDATA\Programs\WxReader-CatalogFix-@ARCH@"
ShowInstDetails show
ShowUninstDetails show
Icon "reader.ico"
UninstallIcon "reader.ico"
VIProductVersion "@VERSION@.0"
VIAddVersionKey "ProductName" "WxReader CatalogFix"
VIAddVersionKey "ProductVersion" "@VERSION@"
VIAddVersionKey "FileVersion" "@VERSION@"
VIAddVersionKey "FileDescription" "WxReader CatalogFix @ARCH@ Setup"
VIAddVersionKey "LegalCopyright" "WxReader CatalogFix contributors"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"

Section "WxReader" SEC01
    SetShellVarContext current
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\WxReader-CatalogFix-@ARCH@"
    IfFileExists "$INSTDIR\installed.arch" checkUpdates
    IfFileExists "$INSTDIR\*.*" conflict install
    conflict:
        MessageBox MB_ICONSTOP|MB_OK "安装目录已经有其他文件，未进行覆盖。$\r$\n$INSTDIR" /SD IDOK
        SetErrorLevel 4
        Abort
    checkUpdates:
        IfFileExists "$INSTDIR\WxReader.exe" 0 install
        ClearErrors
        FileOpen $1 "$INSTDIR\WxReader.exe" a
        IfErrors busy
        FileClose $1
        Goto install
    busy:
        MessageBox MB_ICONSTOP|MB_OK "请先退出运行中的微读自动阅读器。" /SD IDOK
        SetErrorLevel 3
        Abort
    install:
    SetOutPath "$INSTDIR"
    SetOverwrite on
    File /r "payload\*"
    FileOpen $1 "$INSTDIR\installed.arch" w
    FileWrite $1 "@ARCH@"
    FileClose $1
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateShortcut "$SMPROGRAMS\WxReader CatalogFix (@ARCH@).lnk" "$INSTDIR\WxReader.exe"
    CreateShortcut "$DESKTOP\WxReader CatalogFix (@ARCH@).lnk" "$INSTDIR\WxReader.exe"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "DisplayName" "WxReader CatalogFix (@ARCH@)"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "DisplayVersion" "@VERSION@"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "DisplayIcon" "$INSTDIR\WxReader.exe"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "Publisher" "WxReader CatalogFix contributors"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "NoModify" 1
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@" "NoRepair" 1
SectionEnd

Section "Uninstall"
    SetShellVarContext current
    StrCmp $INSTDIR "$LOCALAPPDATA\Programs\WxReader-CatalogFix-@ARCH@" 0 unsafe
    IfFileExists "$INSTDIR\installed.arch" 0 unsafe
    ClearErrors
    ExecWait '"$INSTDIR\WxReader.exe" --remove-startup' $0
    IfErrors busy
    StrCmp $0 "0" remove busy
    busy:
        MessageBox MB_ICONSTOP|MB_OK "请退出阅读器并关闭系统定时启动，然后重试。卸载已停止。" /SD IDOK
        SetErrorLevel 3
        Abort
    unsafe:
        SetErrorLevel 4
        Abort
    remove:
    Delete "$SMPROGRAMS\WxReader CatalogFix (@ARCH@).lnk"
    Delete "$DESKTOP\WxReader CatalogFix (@ARCH@).lnk"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-@ARCH@"
    ; Remove only files present in this exact, verified archive.
    !include "remove-files.nsh"
    Delete "$INSTDIR\installed.arch"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
SectionEnd
