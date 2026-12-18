; PCG 集團版：Windows 安裝程式（Inno Setup 6）
; 產生：GitHub Actions（.github/workflows/windows-installer.yml）；本機：ISCC.exe /DAppVersion=1.0.0 group\windows\PCG-Setup.iss
; 安裝時需要旁邊有離線資源包 PCG-offline（group/windows/build_bundle.py 產生），全程不連網、不需要系統管理員
; 三種產出：
;   /DEmbedBundle=資源包路徑 → 單一完整安裝檔（約 1.6 GB）
;   /DPatchOnly /DReqSha=… /DBundleSha=… → 小更新包（約 10 MB，只換程式；執行環境與模型沿用已安裝的）
;   都不帶 → Setup.exe（旁邊要放 PCG-offline 資料夾）
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef ReqSha
  #define ReqSha ""
#endif
#ifndef BundleSha
  #define BundleSha ""
#endif
#define LangDir "lang"

[Setup]
AppId=PCG-live-whisper
AppName=Lingu Meeting Translator
AppVersion={#AppVersion}
AppVerName=Lingu Meeting Translator {#AppVersion}
AppPublisher=PCG
DefaultDirName={code:GetDefaultDir}
DisableProgramGroupPage=yes
#ifdef PatchOnly
; 小更新包：裝到原本的位置，不讓使用者改
DisableDirPage=yes
UsePreviousAppDir=no
#endif
PrivilegesRequired=lowest
UsedUserAreasWarning=no
DirExistsWarning=no
OutputDir=..\..\dist
#ifdef PatchOnly
OutputBaseFilename=PCG-Update-{#AppVersion}
#elif defined(EmbedBundle)
; 單一安裝檔：離線資源包包在裡面（/DEmbedBundle=資源包路徑），同仁只要這一個檔案
OutputBaseFilename=PCG-Meeting-Translator-Setup-{#AppVersion}
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
#else
OutputBaseFilename=PCG-Setup-{#AppVersion}
#endif
; r39：圖示與安裝畫面換成靈咕（Lingu）。安裝檔與更新檔的檔名、AppId、安裝資料夾都不改（改了已安裝的電腦收不到更新）
SetupIconFile=..\lingu\lingu.ico
UninstallDisplayIcon={app}\group\lingu\lingu.ico
WizardImageFile=wizard\wizard-164.bmp,wizard\wizard-328.bmp
WizardSmallImageFile=wizard\small-55.bmp,wizard\small-83.bmp,wizard\small-110.bmp
UninstallDisplayName=Lingu Meeting Translator
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
#ifexist LangDir + "\ChineseTraditional.isl"
Name: "zh"; MessagesFile: "{#LangDir}\ChineseTraditional.isl"
#endif
Name: "en"; MessagesFile: "compiler:Default.isl"
#ifexist LangDir + "\Indonesian.isl"
Name: "id"; MessagesFile: "{#LangDir}\Indonesian.isl"
#endif
#ifexist LangDir + "\Vietnamese.isl"
Name: "vi"; MessagesFile: "{#LangDir}\Vietnamese.isl"
#endif
#ifexist LangDir + "\Hindi.isl"
Name: "hi"; MessagesFile: "{#LangDir}\Hindi.isl"
#endif

[CustomMessages]
en.ShortcutName=Lingu Meeting Translator
en.Installing=Installing the runtime and models (about 3-10 minutes). Please wait...
en.InstallFailed=Setting up the runtime failed. Please send this file to IT:%n%1
en.BundleMissing=The offline package was not found:%n%1%n%nPut the PCG-offline folder next to this Setup file and run it again.
en.LaunchNow=Open Lingu Meeting Translator now
en.NotInstalled=Lingu Meeting Translator is not installed on this computer.%n%nThis small update only works on a computer that already has it. Use the full installer (PCG-Meeting-Translator-Setup-….exe).
en.NeedFull=This update needs new components that are only in the full installer.%n%nPlease use PCG-Meeting-Translator-Setup-{#AppVersion}.exe instead. Your settings and recordings are kept.
en.Updating=Updating and checking the program. Please wait...
en.UpdateFailed=The update was installed but the self-check failed. Please send this file to IT:%n%1
en.StepFmt=Step %1 of %2: %3
en.Step1=Preparing Python
en.Step2=Installing packages (the longest step)
en.Step3=Copying speech and translation models (about 1 GB)
en.Step4=Checking that everything works
en.PkgCount=%1 of %2 packages
en.Elapsed=%1 elapsed
en.SlowHint=Antivirus scanning can make this step slow. Please do not close this window.
#ifexist LangDir + "\ChineseTraditional.isl"
zh.ShortcutName=靈咕會議翻譯
zh.Installing=正在安裝執行環境與模型（約 3～10 分鐘），請稍候…
zh.InstallFailed=執行環境安裝失敗。請把這個檔案交給 IT：%n%1
zh.BundleMissing=找不到離線資源包：%n%1%n%n請把 PCG-offline 資料夾放在這個安裝程式旁邊，再執行一次。
zh.LaunchNow=立即開啟 靈咕會議翻譯
zh.NotInstalled=這台電腦還沒有安裝 靈咕會議翻譯。%n%n小更新包只能更新已經裝好的電腦，請改用完整安裝檔（PCG-Meeting-Translator-Setup-….exe）。
zh.NeedFull=這次更新包含新的套件或模型，只有完整安裝檔才有。%n%n請改用 PCG-Meeting-Translator-Setup-{#AppVersion}.exe，設定與錄音都會保留。
zh.Updating=正在更新並檢查程式，請稍候…
zh.UpdateFailed=已更新，但自我檢查沒有通過。請把這個檔案交給 IT：%n%1
zh.StepFmt=第 %1 步，共 %2 步：%3
zh.Step1=準備 Python
zh.Step2=安裝套件（最久的一步）
zh.Step3=複製語音辨識與翻譯模型（約 1 GB）
zh.Step4=檢查能不能正常使用
zh.PkgCount=已裝好 %1 / %2 個套件
zh.Elapsed=已經過 %1
zh.SlowHint=防毒軟體掃描會讓這一步變慢，請不要關閉視窗。
#endif
#ifexist LangDir + "\Indonesian.isl"
id.ShortcutName=Penerjemah Rapat Lingu
id.Installing=Memasang runtime dan model (sekitar 3-10 menit). Mohon tunggu...
id.InstallFailed=Pemasangan runtime gagal. Kirim file ini ke IT:%n%1
id.BundleMissing=Paket offline tidak ditemukan:%n%1%n%nLetakkan folder PCG-offline di samping file Setup ini, lalu jalankan lagi.
id.LaunchNow=Buka Penerjemah Rapat Lingu sekarang
id.NotInstalled=Penerjemah Rapat Lingu belum terpasang di komputer ini.%n%nPembaruan kecil ini hanya untuk komputer yang sudah memasangnya. Gunakan penginstal lengkap (PCG-Meeting-Translator-Setup-….exe).
id.NeedFull=Pembaruan ini memerlukan komponen baru yang hanya ada di penginstal lengkap.%n%nGunakan PCG-Meeting-Translator-Setup-{#AppVersion}.exe. Pengaturan dan rekaman tetap disimpan.
id.Updating=Memperbarui dan memeriksa program. Mohon tunggu...
id.UpdateFailed=Pembaruan terpasang, tetapi pemeriksaan mandiri gagal. Kirim file ini ke IT:%n%1
id.StepFmt=Langkah %1 dari %2: %3
id.Step1=Menyiapkan Python
id.Step2=Memasang paket (langkah terlama)
id.Step3=Menyalin model suara dan terjemahan (sekitar 1 GB)
id.Step4=Memeriksa apakah semuanya berfungsi
id.PkgCount=%1 dari %2 paket terpasang
id.Elapsed=Sudah berjalan %1
id.SlowHint=Pemindaian antivirus bisa membuat langkah ini lambat. Jangan tutup jendela ini.
#endif
#ifexist LangDir + "\Vietnamese.isl"
vi.ShortcutName=Phiên dịch cuộc họp Lingu
vi.Installing=Đang cài đặt môi trường chạy và mô hình (khoảng 3-10 phút). Vui lòng chờ...
vi.InstallFailed=Cài đặt môi trường chạy thất bại. Hãy gửi tệp này cho IT:%n%1
vi.BundleMissing=Không tìm thấy gói cài đặt ngoại tuyến:%n%1%n%nHãy đặt thư mục PCG-offline cạnh tệp Setup này rồi chạy lại.
vi.LaunchNow=Mở Phiên dịch cuộc họp Lingu ngay
vi.NotInstalled=Máy tính này chưa cài Phiên dịch cuộc họp Lingu.%n%nGói cập nhật nhỏ chỉ dùng cho máy đã cài. Hãy dùng bộ cài đầy đủ (PCG-Meeting-Translator-Setup-….exe).
vi.NeedFull=Bản cập nhật này cần thành phần mới, chỉ có trong bộ cài đầy đủ.%n%nHãy dùng PCG-Meeting-Translator-Setup-{#AppVersion}.exe. Cài đặt và bản ghi âm vẫn được giữ.
vi.Updating=Đang cập nhật và kiểm tra chương trình. Vui lòng chờ...
vi.UpdateFailed=Đã cập nhật nhưng tự kiểm tra không đạt. Hãy gửi tệp này cho IT:%n%1
vi.StepFmt=Bước %1/%2: %3
vi.Step1=Chuẩn bị Python
vi.Step2=Cài đặt các gói (bước lâu nhất)
vi.Step3=Sao chép mô hình nhận dạng giọng nói và dịch (khoảng 1 GB)
vi.Step4=Kiểm tra mọi thứ hoạt động
vi.PkgCount=Đã cài %1/%2 gói
vi.Elapsed=Đã chạy %1
vi.SlowHint=Phần mềm diệt virus quét có thể làm bước này chậm. Vui lòng không đóng cửa sổ.
#endif
#ifexist LangDir + "\Hindi.isl"
hi.ShortcutName=Lingu मीटिंग अनुवादक
hi.Installing=रनटाइम और मॉडल इंस्टॉल हो रहे हैं (लगभग 3-10 मिनट)। कृपया प्रतीक्षा करें...
hi.InstallFailed=रनटाइम इंस्टॉल नहीं हो सका। यह फ़ाइल IT को भेजें:%n%1
hi.BundleMissing=ऑफ़लाइन पैकेज नहीं मिला:%n%1%n%nPCG-offline फ़ोल्डर को इस Setup फ़ाइल के पास रखें और फिर से चलाएँ।
hi.LaunchNow=Lingu मीटिंग अनुवादक अभी खोलें
hi.NotInstalled=इस कंप्यूटर पर Lingu मीटिंग अनुवादक इंस्टॉल नहीं है।%n%nयह छोटा अपडेट केवल पहले से इंस्टॉल कंप्यूटर के लिए है। पूरा इंस्टॉलर (PCG-Meeting-Translator-Setup-….exe) उपयोग करें।
hi.NeedFull=इस अपडेट के लिए नए घटक चाहिए जो केवल पूरे इंस्टॉलर में हैं।%n%nकृपया PCG-Meeting-Translator-Setup-{#AppVersion}.exe उपयोग करें। सेटिंग्स और रिकॉर्डिंग सुरक्षित रहेंगी।
hi.Updating=प्रोग्राम अपडेट और जाँच हो रही है। कृपया प्रतीक्षा करें...
hi.UpdateFailed=अपडेट इंस्टॉल हो गया, लेकिन स्व-जाँच विफल रही। यह फ़ाइल IT को भेजें:%n%1
hi.StepFmt=चरण %1 / %2: %3
hi.Step1=Python तैयार हो रहा है
hi.Step2=पैकेज इंस्टॉल हो रहे हैं (सबसे लंबा चरण)
hi.Step3=भाषण पहचान और अनुवाद मॉडल कॉपी हो रहे हैं (लगभग 1 GB)
hi.Step4=जाँच हो रही है कि सब ठीक चल रहा है
hi.PkgCount=%2 में से %1 पैकेज इंस्टॉल हुए
hi.Elapsed=बीता समय %1
hi.SlowHint=एंटीवायरस स्कैन से यह चरण धीमा हो सकता है। कृपया यह विंडो बंद न करें।
#endif

; group\docs（宣傳影片、README 的截圖，約 27 MB）程式用不到，不放進安裝檔：完整安裝檔離 GitHub 單檔 2 GB 上限很近
[InstallDelete]
; 舊版（r25 以前）裝過的 group\docs：升級時順便刪掉
Type: filesandordirs; Name: "{app}\group\docs"
; r39 改名「靈咕會議翻譯」：舊名稱的捷徑（桌面、開始功能表，五種語言）刪掉，不然會有兩個圖示
Type: files; Name: "{autodesktop}\PCG 會議翻譯.lnk"
Type: files; Name: "{autoprograms}\PCG 會議翻譯.lnk"
Type: files; Name: "{autodesktop}\PCG Meeting Translator.lnk"
Type: files; Name: "{autoprograms}\PCG Meeting Translator.lnk"
Type: files; Name: "{autodesktop}\Penerjemah Rapat PCG.lnk"
Type: files; Name: "{autoprograms}\Penerjemah Rapat PCG.lnk"
Type: files; Name: "{autodesktop}\Phiên dịch cuộc họp PCG.lnk"
Type: files; Name: "{autoprograms}\Phiên dịch cuộc họp PCG.lnk"
Type: files; Name: "{autodesktop}\PCG मीटिंग अनुवादक.lnk"
Type: files; Name: "{autoprograms}\PCG मीटिंग अनुवादक.lnk"

[Files]
Source: "..\..\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion; Excludes: "\.git\*,\.github\*,\dist\*,\group\tests\*,\group\docs\*,\group\windows\lang\*,\group\windows\wizard\*,\docs\*,\images\*,\logs\*,\recordings\*,\venv\*,\python\*,\hf_cache\*,\models\*,\tools\*,\group_data\*,\PCG-offline\*,\config.json,*.pyc,__pycache__"

#if defined(EmbedBundle) && !defined(PatchOnly)
Source: "{#EmbedBundle}\*"; DestDir: "{tmp}\PCG-offline"; Flags: recursesubdirs createallsubdirs ignoreversion deleteafterinstall
#endif

[Icons]
Name: "{autodesktop}\{cm:ShortcutName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\group\windows\launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\group\lingu\lingu.ico"
Name: "{autoprograms}\{cm:ShortcutName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\group\windows\launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\group\lingu\lingu.ico"

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\group\windows\launch.vbs"""; Description: "{cm:LaunchNow}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Get-Process python -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\python\*' } | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "StopPCG"

[UninstallDelete]
; 執行環境與模型一起移除；同仁的錄音（recordings）、逐字稿（logs）、設定（config.json）保留
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\hf_cache"
Type: filesandordirs; Name: "{app}\models"
Type: filesandordirs; Name: "{app}\tools"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\group\__pycache__"
Type: filesandordirs; Name: "{app}\jtlw_api\__pycache__"
Type: filesandordirs; Name: "{app}\jtdt_meeting\__pycache__"
Type: filesandordirs; Name: "{app}\jtlw_tts\__pycache__"

[Code]
var
  BundleDir: String;
  PrevDir: String;
  ProgFile: String;
  ProgStart: Longword;

{ 安裝執行環境時的進度：pcg-install.ps1 寫 group_data\install-progress.txt（「第幾步 共幾步 已裝套件 套件總數」），
  這裡每秒讀一次，顯示目前在做哪一步、進度條、已經過多久（原本只有一句「正在安裝…」，同仁以為當掉了） }
{ 寫法照 Inno Setup 6.7.1 的官方範例（Examples\CodeDll.iss，32 位元安裝程式）。
  之後換 Inno Setup 7（64 位元安裝程式）要改成 7 的範例：HWND／UINT_PTR／NativeInt }
function SetTimer(hWnd, nIDEvent, uElapse, lpTimerFunc: Longword): Longword; external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd, nIDEvent: Longword): Bool; external 'KillTimer@user32.dll stdcall';
function GetTickCount: Longword; external 'GetTickCount@kernel32.dll stdcall';

function NextNum(var S: String): Integer;
var
  P: Integer;
begin
  S := Trim(S);
  P := Pos(' ', S);
  if P = 0 then
  begin
    Result := StrToIntDef(S, 0);
    S := '';
  end else begin
    Result := StrToIntDef(Copy(S, 1, P - 1), 0);
    S := Copy(S, P + 1, Length(S));
  end;
end;

procedure ShowInstallProgress(Arg1, Arg2, Arg3, Arg4: Longword);
var
  Raw: AnsiString;
  S, Detail, Elapsed: String;
  Step, Steps, Done, Total, Secs, Pct: Integer;
begin
  Secs := (GetTickCount - ProgStart) div 1000;
  Elapsed := FmtMessage(CustomMessage('Elapsed'), [Format('%d:%.2d', [Secs div 60, Secs mod 60])]);
  Step := 0; Steps := 4; Done := 0; Total := 0;
  if LoadStringFromFile(ProgFile, Raw) then
  begin
    S := String(Raw);
    Step := NextNum(S); Steps := NextNum(S); Done := NextNum(S); Total := NextNum(S);
  end;
  if (Step < 1) or (Step > 4) or (Steps < 1) then
  begin
    WizardForm.StatusLabel.Caption := CustomMessage('Installing');
    WizardForm.FilenameLabel.Caption := Elapsed;
    exit;
  end;
  { 不能把「[」放在行首：Inno Setup 會當成區段標題（[Files] 之類） }
  Detail := CustomMessage('Step' + IntToStr(Step));
  WizardForm.StatusLabel.Caption := FmtMessage(CustomMessage('StepFmt'), [IntToStr(Step), IntToStr(Steps), Detail]);
  Detail := Elapsed;
  if (Step = 2) and (Total > 0) then
    Detail := FmtMessage(CustomMessage('PkgCount'), [IntToStr(Done), IntToStr(Total)]) + '  ·  ' + Elapsed;
  if (Step = 2) and (Secs > 480) then
    Detail := Detail + '  ·  ' + CustomMessage('SlowHint');
  WizardForm.FilenameLabel.Caption := Detail;
  { 進度條：準備 0-5%、套件 5-80%（照已裝的套件數）、模型 80-95%、檢查 95-100% }
  case Step of
    1: Pct := 2;
    2: if Total > 0 then Pct := 5 + (75 * Done) div Total else Pct := 5;
    3: Pct := 85;
  else
    Pct := 96;
  end;
  WizardForm.ProgressGauge.Style := npbstNormal;
  WizardForm.ProgressGauge.Min := 0;
  WizardForm.ProgressGauge.Max := 100;
  WizardForm.ProgressGauge.Position := Pct;
end;

function WantRelaunch(): Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;

{ 命令列有沒有這個參數（不分大小寫） }
function HasParam(Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then
      Result := True;
end;

{ 一鍵更新在背景安裝、不跳訊息：結果寫進 group_data\update.log（同仁頁面讀「[錯誤]」那一行顯示給同仁） }
procedure LogUpdate(AppDir, Msg: String);
var
  Lines: TArrayOfString;
begin
  if AppDir = '' then
    exit;
  ForceDirectories(AddBackslash(AppDir) + 'group_data');
  SetArrayLength(Lines, 1);
  Lines[0] := '[' + GetDateTimeString('yyyy/mm/dd hh:nn:ss', '-', ':') + '] ' + Msg;
  SaveStringsToUTF8File(AddBackslash(AppDir) + 'group_data\update.log', Lines, True);
end;

{ 已安裝的位置：PrivilegesRequired=lowest 寫在 HKCU；以系統管理員執行過的會在 HKLM }
function FindPrevDir(): String;
var
  Key: String;
begin
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\PCG-live-whisper_is1';
  Result := '';
  if not RegQueryStringValue(HKCU, Key, 'Inno Setup: App Path', Result) then
    if not RegQueryStringValue(HKLM64, Key, 'Inno Setup: App Path', Result) then
      RegQueryStringValue(HKLM32, Key, 'Inno Setup: App Path', Result);
end;

{ 檔案的 SHA-256（小寫）；不存在回空字串（GetSHA256OfFile 遇到不存在的檔案會丟例外） }
function FileSha(Path: String): String;
begin
  Result := '';
  if FileExists(Path) then
    Result := Lowercase(GetSHA256OfFile(Path));
end;

function GetDefaultDir(Param: String): String;
begin
#ifdef PatchOnly
  Result := PrevDir;
  exit;
#endif
  { 有 D 槽就裝 D 槽，沒有就裝系統磁碟（不放使用者資料夾：中文使用者名稱會讓部分套件出錯） }
  if DirExists('D:\') then
    Result := 'D:\PCG-live-whisper'
  else
    Result := ExpandConstant('{sd}') + '\PCG-live-whisper';
end;

{ 訊息裡的換行改成空白（寫進記錄檔用） }
function OneLine(S: String): String;
begin
  StringChangeEx(S, #13#10, ' ', True);
  StringChangeEx(S, #10, ' ', True);
  Result := S;
end;

function InitializeSetup(): Boolean;
var
  RC: Integer;
begin
#ifdef PatchOnly
  { 小更新包：只有在「已安裝、而且執行環境跟這一版要的一樣」時才裝。
    比對已安裝的套件清單與資源包腳本（完整安裝時跟著程式一起放進去的）；不一樣就是這次有新套件或模型，要用完整安裝檔 }
  PrevDir := FindPrevDir();
  if (PrevDir = '') or (not FileExists(AddBackslash(PrevDir) + 'python\python.exe')) then
  begin
    SuppressibleMsgBox(CustomMessage('NotInstalled'), mbCriticalError, MB_OK, IDOK);
    Result := False;
    exit;
  end;
  if (FileSha(AddBackslash(PrevDir) + 'group\windows\requirements-cpu.txt') <> Lowercase('{#ReqSha}')) or
     (FileSha(AddBackslash(PrevDir) + 'group\windows\build_bundle.py') <> Lowercase('{#BundleSha}')) then
  begin
    LogUpdate(PrevDir, '[錯誤] ' + OneLine(CustomMessage('NeedFull')));
    SuppressibleMsgBox(CustomMessage('NeedFull'), mbCriticalError, MB_OK, IDOK);
    Result := False;
    exit;
  end;
  { 一鍵更新（/RELAUNCH=1）在背景安裝，不跳安裝視窗。2026-12-18 以前的版本叫小更新包時用的是 /SILENT（會顯示進度視窗），
    這裡改用 /VERYSILENT /SUPPRESSMSGBOXES 重新執行自己，這一個結束（舊版電腦的下一次更新就不跳視窗）。
    參數要跟 group/updater.py 的 PATCH_ARGS 一樣 }
  if WantRelaunch() and not HasParam('/VERYSILENT') then
  begin
    LogUpdate(PrevDir, '改在背景安裝（不顯示安裝視窗）');
    { Inno Setup 不讓安裝程式在安裝開始前直接 Exec 自己（{srcexe} 會回 ERROR_ACCESS_DENIED），所以經過 cmd 的 start；
      重跑的那一份帶 /VERYSILENT，不會再重跑 }
    if Exec(ExpandConstant('{cmd}'), '/c start "" "' + ExpandConstant('{srcexe}') + '" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /RELAUNCH=1',
            '', SW_HIDE, ewWaitUntilTerminated, RC) and (RC = 0) then
    begin
      Result := False;
      exit;
    end;
    LogUpdate(PrevDir, '無法改在背景安裝（' + SysErrorMessage(RC) + '），照原本的方式安裝');
  end;
  Result := True;
  exit;
#endif
  BundleDir := ExpandConstant('{param:BUNDLE|}');
#ifdef EmbedBundle
  { 單一安裝檔：資源包在安裝檔裡面，安裝時解到暫存資料夾（CurStepChanged 再決定路徑） }
  Result := True;
  exit;
#endif
  if BundleDir = '' then
    BundleDir := ExpandConstant('{src}\PCG-offline');
  Result := FileExists(AddBackslash(BundleDir) + 'manifest.json');
  if not Result then
    SuppressibleMsgBox(FmtMessage(CustomMessage('BundleMissing'), [BundleDir]), mbCriticalError, MB_OK, IDOK);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  RC: Integer;
begin
  { 更新時先關掉還在跑的程式，否則檔案被佔用 }
  Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like ''' +
       ExpandConstant('{app}') + '\python\*'' } | Stop-Process -Force"', '', SW_HIDE, ewWaitUntilTerminated, RC);
  Result := '';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  RC: Integer;
  Params: String;
  Timer: Longword;
begin
  if CurStep = ssPostInstall then
  begin
#ifdef PatchOnly
    WizardForm.StatusLabel.Caption := CustomMessage('Updating');
    WizardForm.ProgressGauge.Style := npbstMarquee;
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\group\windows\pcg-update.ps1') +
              '" -AppDir "' + ExpandConstant('{app}') + '"';
    if not Exec('powershell.exe', Params, '', SW_HIDE, ewWaitUntilTerminated, RC) then
    begin
      LogUpdate(ExpandConstant('{app}'), '[錯誤] 無法執行 pcg-update.ps1：' + SysErrorMessage(RC));
      RC := 1;
    end;
    { 失敗原因 pcg-update.ps1 已經寫進 update.log（「[錯誤]」那一行） }
    if RC <> 0 then
      SuppressibleMsgBox(FmtMessage(CustomMessage('UpdateFailed'), [ExpandConstant('{app}\group_data\update.log')]),
                         mbCriticalError, MB_OK, IDOK);
    WizardForm.ProgressGauge.Style := npbstNormal;
    { 一鍵更新（/RELAUNCH=1）：自我檢查做完才在背景重新開啟程式，不開新的瀏覽器分頁（原本那一頁會自己重新整理）。
      不放在 [Run]：[Run] 會在這一步之前執行，程式會在自我檢查還沒做完時就開起來 }
    if WantRelaunch() then
      Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' +
           ExpandConstant('{app}\group\windows\launch.ps1') + '" -NoBrowser', '', SW_HIDE, ewNoWait, RC);
    exit;
#endif
    if BundleDir = '' then
      BundleDir := ExpandConstant('{tmp}\PCG-offline');
    WizardForm.StatusLabel.Caption := CustomMessage('Installing');
    WizardForm.ProgressGauge.Style := npbstMarquee;
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\group\windows\pcg-install.ps1') +
              '" -AppDir "' + ExpandConstant('{app}') + '" -Bundle "' + BundleDir + '"';
    ProgFile := ExpandConstant('{app}\group_data\install-progress.txt');
    DeleteFile(ProgFile);
    ProgStart := GetTickCount;
    { Exec 等待時照樣處理視窗訊息，計時器每秒更新畫面 }
    Timer := SetTimer(0, 0, 1000, CreateCallback(@ShowInstallProgress));
    if (not Exec('powershell.exe', Params, '', SW_HIDE, ewWaitUntilTerminated, RC)) or (RC <> 0) then
    begin
      KillTimer(0, Timer);
      SuppressibleMsgBox(FmtMessage(CustomMessage('InstallFailed'), [ExpandConstant('{app}\group_data\install.log')]),
                         mbCriticalError, MB_OK, IDOK);
    end else
      KillTimer(0, Timer);
    DeleteFile(ProgFile);
    WizardForm.FilenameLabel.Caption := '';
    WizardForm.ProgressGauge.Style := npbstNormal;
  end;
end;
