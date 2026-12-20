// coilWinderGui.cpp - simple Windows interface for coil_gcode.exe (needle winding, axial mode)
//
// The interface does not contain its own copy of the winding algorithms: it runs coil_gcode.exe
// (the verified C++ generator, which must sit in the same folder) with the options you enter,
// shows its messages, a top and side view of the path, and the equivalent command line.
//
// Build (MSVC):  gui\build.bat     or, in an "x64 Native Tools Command Prompt":
//   cl /nologo /O2 /std:c++17 /EHsc /W4 /DUNICODE /D_UNICODE /Fe:build\coilWinderGui.exe gui\coilWinderGui.cpp
//      user32.lib gdi32.lib comdlg32.lib shell32.lib /link /SUBSYSTEM:WINDOWS
//
// Radial (stator) mode is deliberately not offered: with the vertical nozzle of the v3 apparatus
// the radial path drives the nozzle body through the stator teeth (see docs).

#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <commdlg.h>
#include <shellapi.h>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cwchar>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#ifdef _MSC_VER
#pragma comment(linker, "\"/manifestdependency:type='win32' name='Microsoft.Windows.Common-Controls' " \
                        "version='6.0.0.0' processorArchitecture='*' publicKeyToken='6595b64144ccf1df' language='*'\"")
#endif

// ------------------------------------------------------------------ fields
enum Kind { kEdit, kCombo, kFile };

struct Field {
    const wchar_t* key;      // generator option without "--"
    const wchar_t* label;
    const wchar_t* def;      // default text ("" = leave to the generator default)
    Kind kind;
    const wchar_t* choices;  // combo items separated by '|'
    int col;                 // 0 = left column, 1 = right column
    HWND edit = nullptr, label_ = nullptr, button = nullptr;
};

static Field fields[] = {
    // ---- left column: former
    {L"shape", L"Former shape", L"trapezoid", kCombo, L"trapezoid|rect|round", 0},
    // defaults = v4 example core (12/24 x 30, R3) plus its 0.2 mm liner
    {L"w-inner", L"Narrow / rect width (mm)", L"12.4", kEdit, nullptr, 0},
    {L"w-outer", L"Wide-end width (mm)", L"24.4", kEdit, nullptr, 0},
    {L"length", L"Length (mm)", L"30.4", kEdit, nullptr, 0},
    {L"diameter", L"Diameter, round (mm)", L"20", kEdit, nullptr, 0},
    {L"corner-r", L"Corner radius (mm)", L"3.2", kEdit, nullptr, 0},
    {L"height", L"Winding window height (mm)", L"8", kEdit, nullptr, 0},
    {L"flange", L"Top lip thickness (mm)", L"0", kEdit, nullptr, 0},
    {L"direction", L"Winding direction", L"ccw", kCombo, L"ccw|cw", 0},
    // ---- left column: nozzle and machine
    {L"needle-d", L"Nozzle tip OD (mm)", L"1.6", kEdit, nullptr, 0},
    {L"gap", L"Nozzle-to-wire gap (mm)", L"", kEdit, nullptr, 0},
    {L"reach", L"Tip to holder underside (mm)", L"32", kEdit, nullptr, 0},
    {L"tool", L"Tool number (G43 H)", L"1", kEdit, nullptr, 0},
    {L"feed", L"Feed (mm/min)", L"600", kEdit, nullptr, 0},
    {L"safe-z", L"Safe Z (mm)", L"40", kEdit, nullptr, 0},
    {L"path-mode", L"Path mode", L"blend", kCombo, L"blend|exact", 0},
    {L"controller", L"Controller", L"mach3", kCombo, L"mach3|mach4", 0},
    // ---- right column: winding
    {L"wire", L"Wire dia. incl. enamel (mm)", L"0.5", kEdit, nullptr, 1},
    {L"turns", L"Turns", L"60", kEdit, nullptr, 1},
    {L"pitch", L"Pitch or schedule (mm)", L"0.52", kEdit, nullptr, 1},
    {L"pitch-file", L"Pitch schedule file", L"", kFile, nullptr, 1},
    {L"layer-pitch", L"Layer pitch (mm)", L"", kEdit, nullptr, 1},
    {L"lay", L"Lay pattern", L"step", kCombo, L"step|helical", 1},
    {L"step-zone", L"Crossover zone (0-1)", L"0.1", kEdit, nullptr, 1},
    {L"lead", L"Lead compensation (mm)", L"0", kEdit, nullptr, 1},
    {L"pause-every", L"Pause every N turns", L"0", kEdit, nullptr, 1},
};
static const int nFields = sizeof(fields) / sizeof(fields[0]);

enum { idField = 1000, idBrowse = 2000, idGenerate = 3001, idSave = 3002, idReport = 3003, idOutput = 3004,
       idStatus = 3005, idPreview = 3006, idDefaults = 3007 };

// ------------------------------------------------------------------ state
struct PathPt { double x, y, z; bool rapid; };
static std::vector<PathPt> gPath;
static std::wstring gTempDir, gTempTap, gTempCsv, gLastStatus;
static bool gHaveResult = false;
static HWND gMain, gOutput, gStatus, gPreview, gSave, gReport, gRadialNote;
static HFONT gFont, gFontBold, gFontMono;
static int gDpi = 96;
static int S(int v) { return MulDiv(v, gDpi, 96); }

// ------------------------------------------------------------------ helpers
static std::wstring widen(const std::string& s) {
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], n);
    return w;
}

static std::wstring getText(HWND h) {
    int n = GetWindowTextLengthW(h);
    std::wstring s(n, L'\0');
    if (n) GetWindowTextW(h, &s[0], n + 1);
    size_t a = s.find_first_not_of(L" \t"), b = s.find_last_not_of(L" \t");
    return a == std::wstring::npos ? L"" : s.substr(a, b - a + 1);
}

static std::wstring comboText(HWND h) {
    int i = (int)SendMessageW(h, CB_GETCURSEL, 0, 0);
    if (i < 0) return L"";
    int n = (int)SendMessageW(h, CB_GETLBTEXTLEN, i, 0);
    std::wstring s(n, L'\0');
    SendMessageW(h, CB_GETLBTEXT, i, (LPARAM)&s[0]);
    return s;
}

static std::wstring quoteArg(const std::wstring& a) {
    if (!a.empty() && a.find_first_of(L" \t\"") == std::wstring::npos) return a;
    std::wstring q = L"\"";
    for (wchar_t c : a) { if (c == L'"') q += L'\\'; q += c; }
    return q + L"\"";
}

static std::wstring exeDir() {
    wchar_t buf[MAX_PATH];
    GetModuleFileNameW(nullptr, buf, MAX_PATH);
    std::wstring p = buf;
    return p.substr(0, p.find_last_of(L"\\/") + 1);
}

static bool fileExists(const std::wstring& p) {
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static void setOutput(const std::wstring& text) {
    std::wstring t;                                   // edit controls need CRLF
    for (size_t i = 0; i < text.size(); ++i) {
        if (text[i] == L'\n' && (i == 0 || text[i - 1] != L'\r')) t += L'\r';
        t += text[i];
    }
    SetWindowTextW(gOutput, t.c_str());
}

static void setStatus(const std::wstring& s) { gLastStatus = s; SetWindowTextW(gStatus, s.c_str()); }

// Run a program, capture stdout+stderr. Returns the exit code, or -1 if it could not start.
static int runCapture(const std::wstring& exe, const std::wstring& cmdLine, std::string& out) {
    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    HANDLE rd = nullptr, wr = nullptr;
    if (!CreatePipe(&rd, &wr, &sa, 0)) return -1;
    SetHandleInformation(rd, HANDLE_FLAG_INHERIT, 0);
    STARTUPINFOW si{}; si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES; si.hStdOutput = wr; si.hStdError = wr;
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    PROCESS_INFORMATION pi{};
    std::wstring cl = cmdLine;
    BOOL ok = CreateProcessW(exe.c_str(), &cl[0], nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr,
                             exeDir().c_str(), &si, &pi);
    CloseHandle(wr);
    if (!ok) { CloseHandle(rd); return -1; }
    char buf[4096]; DWORD n = 0;
    while (ReadFile(rd, buf, sizeof(buf), &n, nullptr) && n) out.append(buf, n);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1; GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess); CloseHandle(pi.hThread); CloseHandle(rd);
    return (int)code;
}

// ------------------------------------------------------------------ program file
static void loadProgram(const std::wstring& fn, std::vector<std::wstring>& header, int& nLines) {
    gPath.clear(); header.clear(); nLines = 0;
    std::ifstream f(fn.c_str());
    std::string line;
    double p[3] = {0, 0, 40};
    bool inHeader = true;
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        ++nLines;
        if (line == "%") continue;
        if (inHeader) {
            if (!line.empty() && line[0] == '(') { header.push_back(widen(line.substr(1, line.size() - 2))); continue; }
            inHeader = false;
        }
        bool g0 = line.rfind("G0 ", 0) == 0, g1 = line.rfind("G1 ", 0) == 0;
        if (!g0 && !g1) continue;
        std::istringstream ss(line.substr(3));
        std::string tok;
        while (ss >> tok) {
            if (tok.size() < 2) continue;
            int ax = tok[0] == 'X' ? 0 : tok[0] == 'Y' ? 1 : tok[0] == 'Z' ? 2 : -1;
            if (ax >= 0) p[ax] = std::atof(tok.c_str() + 1);
        }
        gPath.push_back({p[0], p[1], p[2], g0});
    }
}

// ------------------------------------------------------------------ generate
static bool fieldActive(const Field& f, const std::wstring& shape) {
    std::wstring k = f.key;
    if (k == L"w-outer") return shape == L"trapezoid";
    if (k == L"diameter") return shape == L"round";
    if (k == L"w-inner" || k == L"length" || k == L"corner-r") return shape != L"round";
    return true;
}

static void updateShapeFields() {
    std::wstring shape = comboText(fields[0].edit);
    for (int i = 0; i < nFields; ++i) {
        bool on = fieldActive(fields[i], shape);
        EnableWindow(fields[i].edit, on);
        EnableWindow(fields[i].label_, on);
    }
}

static void generate() {
    std::wstring gen = exeDir() + L"coil_gcode.exe";
    if (!fileExists(gen)) {
        setStatus(L"coil_gcode.exe not found");
        setOutput(L"coil_gcode.exe was not found next to this program:\n  " + gen +
                  L"\n\nBuild both programs with gui\\build.bat; it puts them together in the build folder.");
        return;
    }
    std::wstring shape = comboText(fields[0].edit);
    std::vector<std::wstring> args = {L"axial"};
    for (int i = 0; i < nFields; ++i) {
        const Field& f = fields[i];
        if (!fieldActive(f, shape)) continue;
        std::wstring v = f.kind == kCombo ? comboText(f.edit) : getText(f.edit);
        if (v.empty()) continue;
        args.push_back(std::wstring(L"--") + f.key);
        args.push_back(v);
    }
    std::wstring shown = L"coil_gcode.exe";
    for (auto& a : args) shown += L" " + quoteArg(a);
    std::wstring cmd = quoteArg(gen);
    for (auto& a : args) cmd += L" " + quoteArg(a);
    DeleteFileW(gTempTap.c_str()); DeleteFileW(gTempCsv.c_str());
    cmd += L" -o " + quoteArg(gTempTap) + L" --report " + quoteArg(gTempCsv);

    SetCursor(LoadCursor(nullptr, IDC_WAIT));
    std::string out;
    int code = runCapture(gen, cmd, out);
    SetCursor(LoadCursor(nullptr, IDC_ARROW));

    std::wstring text = L"Equivalent command:\n  " + shown + L" -o coil.tap --report coil_turns.csv\n\n";
    gHaveResult = false;
    if (code == -1) {
        text += L"Could not start coil_gcode.exe.";
        setStatus(L"Error: could not start the generator");
    } else if (code != 0 || !fileExists(gTempTap)) {
        std::wstring msg = widen(out);
        text += L"The generator stopped with this message - nothing was produced:\n\n  " + msg;
        while (!msg.empty() && (msg.back() == L'\n' || msg.back() == L'\r')) msg.pop_back();
        size_t nl = msg.find_last_of(L'\n');
        setStatus(L"Error: " + (nl == std::wstring::npos ? msg : msg.substr(nl + 1)));
        gPath.clear();
    } else {
        std::vector<std::wstring> header; int nLines = 0;
        loadProgram(gTempTap, header, nLines);
        bool warn = out.find("WARNING") != std::string::npos;
        text += L"Program header:\n";
        for (auto& h : header) text += L"  " + h + L"\n";
        std::wstring console = widen(out);
        if (!console.empty()) text += L"\nGenerator output:\n" + console;
        gHaveResult = true;
        size_t turns = 0;
        std::ifstream csv(gTempCsv.c_str()); std::string l;
        while (std::getline(csv, l)) ++turns;
        setStatus((warn ? L"Generated WITH WARNINGS - read them before using this program.   " : L"Generated OK.   ") +
                  std::to_wstring(nLines) + L" lines, " + std::to_wstring(turns ? turns - 1 : 0) + L" turns. Click Save to keep it.");
    }
    setOutput(text);
    EnableWindow(gSave, gHaveResult);
    InvalidateRect(gPreview, nullptr, FALSE);
}

static void save() {
    if (!gHaveResult) return;
    wchar_t file[MAX_PATH] = L"coil.tap";
    OPENFILENAMEW of{}; of.lStructSize = sizeof(of); of.hwndOwner = gMain;
    of.lpstrFilter = L"Mach3/Mach4 program (*.tap)\0*.tap\0All files (*.*)\0*.*\0";
    of.lpstrFile = file; of.nMaxFile = MAX_PATH; of.lpstrDefExt = L"tap";
    of.Flags = OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST;
    if (!GetSaveFileNameW(&of)) return;
    std::wstring tap = file;
    if (!CopyFileW(gTempTap.c_str(), tap.c_str(), FALSE)) { setStatus(L"Error: could not write " + tap); return; }
    std::wstring msg = L"Saved " + tap;
    if (SendMessageW(gReport, BM_GETCHECK, 0, 0) == BST_CHECKED) {
        std::wstring csv = tap.substr(0, tap.find_last_of(L'.')) + L"_turns.csv";
        if (CopyFileW(gTempCsv.c_str(), csv.c_str(), FALSE)) msg += L"  and  " + csv;
    }
    setStatus(msg);
}

static void browsePitchFile(int i) {
    wchar_t file[MAX_PATH] = L"";
    OPENFILENAMEW of{}; of.lStructSize = sizeof(of); of.hwndOwner = gMain;
    of.lpstrFilter = L"Pitch schedules (*.txt)\0*.txt\0All files (*.*)\0*.*\0";
    of.lpstrFile = file; of.nMaxFile = MAX_PATH; of.Flags = OFN_FILEMUSTEXIST;
    if (GetOpenFileNameW(&of)) SetWindowTextW(fields[i].edit, file);
}

static void setDefaults() {
    for (int i = 0; i < nFields; ++i) {
        Field& f = fields[i];
        if (f.kind == kCombo) {
            int idx = (int)SendMessageW(f.edit, CB_FINDSTRINGEXACT, (WPARAM)-1, (LPARAM)f.def);
            SendMessageW(f.edit, CB_SETCURSEL, idx < 0 ? 0 : idx, 0);
        } else SetWindowTextW(f.edit, f.def);
    }
    updateShapeFields();
}

// ------------------------------------------------------------------ preview window
static void drawView(HDC dc, RECT r, int ax, int ay, const wchar_t* title, const wchar_t* xl, const wchar_t* yl) {
    HPEN frame = CreatePen(PS_SOLID, 1, RGB(190, 190, 190));
    SelectObject(dc, frame); SelectObject(dc, GetStockObject(NULL_BRUSH));
    Rectangle(dc, r.left, r.top, r.right, r.bottom);
    SetBkMode(dc, TRANSPARENT);
    SelectObject(dc, gFontBold); SetTextColor(dc, RGB(60, 60, 60));
    TextOutW(dc, r.left + S(6), r.top + S(4), title, (int)wcslen(title));
    DeleteObject(frame);
    if (gPath.empty()) return;
    double lo[2] = {1e9, 1e9}, hi[2] = {-1e9, -1e9};
    for (auto& p : gPath) {
        if (p.rapid) continue;
        double v[3] = {p.x, p.y, p.z};
        lo[0] = std::min(lo[0], v[ax]); hi[0] = std::max(hi[0], v[ax]);
        lo[1] = std::min(lo[1], v[ay]); hi[1] = std::max(hi[1], v[ay]);
    }
    if (lo[0] > hi[0]) return;
    RECT pr = {r.left + S(40), r.top + S(30), r.right - S(14), r.bottom - S(34)};
    double sx = (pr.right - pr.left) / std::max(1e-6, hi[0] - lo[0]);
    double sy = (pr.bottom - pr.top) / std::max(1e-6, hi[1] - lo[1]);
    double s = std::min(sx, sy);
    double ox = pr.left + ((pr.right - pr.left) - s * (hi[0] - lo[0])) / 2;
    double oy = pr.bottom - ((pr.bottom - pr.top) - s * (hi[1] - lo[1])) / 2;
    auto P = [&](const PathPt& p) {
        double v[3] = {p.x, p.y, p.z};
        return POINT{(LONG)std::lround(ox + (v[ax] - lo[0]) * s), (LONG)std::lround(oy - (v[ay] - lo[1]) * s)};
    };
    int saved = SaveDC(dc);
    IntersectClipRect(dc, r.left + 1, r.top + 1, r.right - 1, r.bottom - 1);
    HPEN cu = CreatePen(PS_SOLID, 1, RGB(184, 99, 46)), gr = CreatePen(PS_DOT, 1, RGB(150, 150, 150));
    for (size_t i = 1; i < gPath.size(); ++i) {
        SelectObject(dc, gPath[i].rapid ? gr : cu);
        POINT a = P(gPath[i - 1]), b = P(gPath[i]);
        MoveToEx(dc, a.x, a.y, nullptr); LineTo(dc, b.x, b.y);
    }
    RestoreDC(dc, saved);
    DeleteObject(cu); DeleteObject(gr);
    SelectObject(dc, gFont); SetTextColor(dc, RGB(90, 90, 90));
    wchar_t buf[160];
    swprintf(buf, 160, L"%ls %.2f .. %.2f mm     %ls %.2f .. %.2f mm", xl, lo[0], hi[0], yl, lo[1], hi[1]);
    TextOutW(dc, r.left + S(6), r.bottom - S(22), buf, (int)wcslen(buf));
}

static LRESULT CALLBACK previewProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_PAINT) {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HDC mem = CreateCompatibleDC(dc);
        HBITMAP bmp = CreateCompatibleBitmap(dc, rc.right, rc.bottom);
        HGDIOBJ old = SelectObject(mem, bmp);
        FillRect(mem, &rc, (HBRUSH)GetStockObject(WHITE_BRUSH));
        if (gPath.empty()) {
            SelectObject(mem, gFont); SetTextColor(mem, RGB(120, 120, 120)); SetBkMode(mem, TRANSPARENT);
            const wchar_t* t = L"Click Generate to see the nozzle path (copper = winding moves, dotted = rapid moves).";
            RECT tr = rc; DrawTextW(mem, t, -1, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        } else {
            int mid = rc.bottom * 3 / 5;
            drawView(mem, RECT{0, 0, rc.right, mid - S(4)}, 0, 1, L"Top view (X-Y), nozzle tip path", L"X", L"Y");
            drawView(mem, RECT{0, mid + S(4), rc.right, rc.bottom}, 0, 2, L"Side view (X-Z)", L"X", L"Z");
        }
        BitBlt(dc, 0, 0, rc.right, rc.bottom, mem, 0, 0, SRCCOPY);
        SelectObject(mem, old); DeleteObject(bmp); DeleteDC(mem);
        EndPaint(h, &ps);
        return 0;
    }
    if (m == WM_ERASEBKGND) return 1;
    return DefWindowProcW(h, m, w, l);
}

// ------------------------------------------------------------------ layout
static const int colW = 320, labW = 182, editW = 112, rowH = 27, top0 = 10;

static void createControls(HWND h) {
    HINSTANCE inst = (HINSTANCE)GetWindowLongPtrW(h, GWLP_HINSTANCE);
    auto mk = [&](const wchar_t* cls, const wchar_t* text, DWORD style, int x, int y, int w, int hh, int id, DWORD ex = 0) {
        HWND c = CreateWindowExW(ex, cls, text, WS_CHILD | WS_VISIBLE | style, S(x), S(y), S(w), S(hh), h,
                                 (HMENU)(INT_PTR)id, inst, nullptr);
        SendMessageW(c, WM_SETFONT, (WPARAM)gFont, TRUE);
        return c;
    };
    auto heading = [&](const wchar_t* t, int x, int y) {
        HWND c = mk(L"STATIC", t, 0, x, y, colW - 20, 20, -1);
        SendMessageW(c, WM_SETFONT, (WPARAM)gFontBold, TRUE);
    };
    int y[2] = {top0, top0};
    heading(L"Former", 10, y[0]); y[0] += 24;
    heading(L"Winding", 10 + colW, y[1]); y[1] += 24;
    for (int i = 0; i < nFields; ++i) {
        Field& f = fields[i];
        int c = f.col, x = 10 + c * colW;
        if (std::wstring(f.key) == L"needle-d") { y[0] += 8; heading(L"Nozzle and machine", x, y[0]); y[0] += 24; }
        f.label_ = mk(L"STATIC", f.label, SS_LEFT, x, y[c] + 3, labW, 20, -1);
        if (f.kind == kCombo) {
            f.edit = mk(L"COMBOBOX", L"", CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, x + labW, y[c], editW, 200, idField + i);
            std::wstring items = f.choices;
            size_t a = 0;
            while (a <= items.size()) {
                size_t b = items.find(L'|', a); if (b == std::wstring::npos) b = items.size();
                SendMessageW(f.edit, CB_ADDSTRING, 0, (LPARAM)items.substr(a, b - a).c_str());
                a = b + 1;
            }
        } else if (f.kind == kFile) {
            f.edit = mk(L"EDIT", L"", ES_AUTOHSCROLL | WS_TABSTOP, x + labW, y[c], editW - 30, 23, idField + i, WS_EX_CLIENTEDGE);
            f.button = mk(L"BUTTON", L"...", BS_PUSHBUTTON | WS_TABSTOP, x + labW + editW - 28, y[c], 28, 23, idBrowse + i);
        } else {
            f.edit = mk(L"EDIT", L"", ES_AUTOHSCROLL | WS_TABSTOP, x + labW, y[c], editW, 23, idField + i, WS_EX_CLIENTEDGE);
        }
        y[c] += rowH;
    }
    int x1 = 10 + colW;
    y[1] += 6;
    mk(L"STATIC", L"Leave Pitch, Layer pitch and Gap empty to use the generator defaults. "
                  L"A schedule looks like 8*0.52,0.80,0.52.", SS_LEFT, x1, y[1], colW - 20, 48, -1);
    y[1] += 54;
    gReport = mk(L"BUTTON", L"Also save the per-turn report (CSV)", BS_AUTOCHECKBOX | WS_TABSTOP, x1, y[1], colW - 20, 22, idReport);
    SendMessageW(gReport, BM_SETCHECK, BST_CHECKED, 0);
    y[1] += 32;
    mk(L"BUTTON", L"Generate", BS_DEFPUSHBUTTON | WS_TABSTOP, x1, y[1], 95, 30, idGenerate);
    gSave = mk(L"BUTTON", L"Save...", BS_PUSHBUTTON | WS_TABSTOP, x1 + 101, y[1], 90, 30, idSave);
    mk(L"BUTTON", L"Defaults", BS_PUSHBUTTON | WS_TABSTOP, x1 + 197, y[1], 90, 30, idDefaults);
    EnableWindow(gSave, FALSE);
    y[1] += 44;
    gRadialNote = mk(L"STATIC", L"Radial (stator tooth) mode is not offered: with the vertical nozzle of the current "
                                L"apparatus, that path drives the nozzle body through the stator teeth. "
                                L"See docs/Needle_Winding_System_Guide.md.", SS_LEFT, x1, y[1], colW - 20, 66, -1);
    gStatus = mk(L"STATIC", L"Ready. Enter the coil, then click Generate.", SS_LEFT | SS_ENDELLIPSIS, 10, 0, 600, 20, idStatus);
    SendMessageW(gStatus, WM_SETFONT, (WPARAM)gFontBold, TRUE);
    gOutput = mk(L"EDIT", L"", ES_MULTILINE | ES_READONLY | ES_AUTOVSCROLL | ES_AUTOHSCROLL | WS_VSCROLL | WS_HSCROLL,
                 10, 0, 600, 100, idOutput, WS_EX_CLIENTEDGE);
    SendMessageW(gOutput, WM_SETFONT, (WPARAM)gFontMono, TRUE);
    gPreview = CreateWindowExW(WS_EX_CLIENTEDGE, L"CoilPreview", L"", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h,
                               (HMENU)(INT_PTR)idPreview, inst, nullptr);
    setDefaults();
}

static void layout(HWND h) {
    RECT rc; GetClientRect(h, &rc);
    int left = S(10 + 2 * colW), formsBottom = S(top0 + 24 + 9 * rowH + 8 + 24 + 8 * rowH + 10);
    MoveWindow(gPreview, left, S(10), std::max(S(200), (int)rc.right - left - S(10)), std::max(S(200), formsBottom - S(10)), TRUE);
    MoveWindow(gStatus, S(10), formsBottom + S(4), rc.right - S(20), S(22), TRUE);
    int oy = formsBottom + S(30);
    MoveWindow(gOutput, S(10), oy, rc.right - S(20), std::max(S(80), (int)rc.bottom - oy - S(10)), TRUE);
}

// ------------------------------------------------------------------ main window
static LRESULT CALLBACK mainProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE: gMain = h; createControls(h); return 0;
    case WM_SIZE: layout(h); return 0;
    case WM_GETMINMAXINFO: {
        auto* mm = (MINMAXINFO*)l;
        mm->ptMinTrackSize.x = S(1100); mm->ptMinTrackSize.y = S(820);
        return 0;
    }
    case WM_CTLCOLORSTATIC: {
        HDC dc = (HDC)w;
        if ((HWND)l == gStatus) SetTextColor(dc, gLastStatus.rfind(L"Error", 0) == 0 ? RGB(190, 0, 0)
                                               : gLastStatus.find(L"WARNING") != std::wstring::npos ? RGB(180, 100, 0) : RGB(0, 110, 0));
        if ((HWND)l == gOutput) { SetBkColor(dc, RGB(255, 255, 255)); return (LRESULT)GetStockObject(WHITE_BRUSH); }
        if ((HWND)l == gRadialNote) SetTextColor(dc, RGB(120, 120, 120));
        SetBkColor(dc, GetSysColor(COLOR_BTNFACE));
        return (LRESULT)GetSysColorBrush(COLOR_BTNFACE);
    }
    case WM_COMMAND: {
        int id = LOWORD(w), code = HIWORD(w);
        if (id == idGenerate) generate();
        else if (id == idSave) save();
        else if (id == idDefaults) { setDefaults(); setStatus(L"Defaults restored (v3 former, placeholder nozzle values)."); }
        else if (id >= idBrowse && id < idBrowse + nFields) browsePitchFile(id - idBrowse);
        else if (id >= idField && id < idField + nFields && (code == EN_CHANGE || code == CBN_SELCHANGE)) {
            if (id == idField) updateShapeFields();
            if (gHaveResult) {
                gHaveResult = false; EnableWindow(gSave, FALSE);
                setStatus(L"Inputs changed - click Generate again before saving.");
            }
        }
        return 0;
    }
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR, int show) {
    SetProcessDPIAware();
    HDC sdc = GetDC(nullptr); gDpi = GetDeviceCaps(sdc, LOGPIXELSY); ReleaseDC(nullptr, sdc);
    gFont = CreateFontW(-MulDiv(9, gDpi, 72), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    gFontBold = CreateFontW(-MulDiv(9, gDpi, 72), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    gFontMono = CreateFontW(-MulDiv(9, gDpi, 72), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Consolas");

    wchar_t tmp[MAX_PATH]; GetTempPathW(MAX_PATH, tmp);
    gTempDir = std::wstring(tmp) + L"coilWinderGui\\";
    CreateDirectoryW(gTempDir.c_str(), nullptr);
    gTempTap = gTempDir + L"preview.tap";
    gTempCsv = gTempDir + L"preview_turns.csv";

    WNDCLASSW pc{}; pc.lpfnWndProc = previewProc; pc.hInstance = inst; pc.lpszClassName = L"CoilPreview";
    pc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    RegisterClassW(&pc);
    WNDCLASSW wc{}; wc.lpfnWndProc = mainProc; wc.hInstance = inst; wc.lpszClassName = L"CoilWinderGui";
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW); wc.hbrBackground = GetSysColorBrush(COLOR_BTNFACE);
    wc.hIcon = LoadIcon(nullptr, IDI_APPLICATION);
    RegisterClassW(&wc);
    HWND h = CreateWindowExW(0, L"CoilWinderGui", L"Coil Winder - needle-winding G-code (axial mode)", WS_OVERLAPPEDWINDOW,
                             CW_USEDEFAULT, CW_USEDEFAULT, S(1240), S(900), nullptr, nullptr, inst, nullptr);
    ShowWindow(h, show);
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0)) {
        if (!IsDialogMessageW(h, &msg)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    return 0;
}
