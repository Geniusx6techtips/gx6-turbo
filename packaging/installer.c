/*
 * Boost GX6 Windows installer (formerly GX6 Turbo — same app, new
 * name; install dir, registry key and gx6-turbo shim unchanged so
 * upgrades replace the old install) — native, user-space, no admin.
 * Created by GeniusX6 (Adhip Pandey). MIT licence.
 *
 * Installs to %LOCALAPPDATA%\GX6\Turbo, adds a gx6-turbo.cmd shim in
 * bin\, appends bin\ to the *user* PATH (HKCU\Environment), and writes
 * an uninstall entry (Settings > Apps) pointing at uninstall.ps1.
 * Payload files are embedded at build time via payload.h, generated
 * by packaging/build-exe.sh from gx6_turbo.py / README.md /
 * CHANGELOG.md / LICENSE.
 *
 * Usage: gx6-turbo-<version>-setup.exe [--silent] [--dir PATH]
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "payload.h"

#ifndef GX6_VERSION
#define GX6_VERSION "1.3.0"
#endif

static int g_silent = 0;

static int write_file(const char *path, const unsigned char *data, size_t len) {
    FILE *f = fopen(path, "wb");
    if (!f) return 0;
    size_t w = fwrite(data, 1, len, f);
    fclose(f);
    return w == len;
}

static int write_text(const char *path, const char *text) {
    return write_file(path, (const unsigned char *)text, strlen(text));
}

static void join(char *out, size_t cap, const char *a, const char *b) {
    snprintf(out, cap, "%s\\%s", a, b);
}

/* Append binDir to HKCU\Environment\Path if not already present. */
static int add_user_path(const char *binDir) {
    HKEY key;
    if (RegOpenKeyExA(HKEY_CURRENT_USER, "Environment", 0,
                      KEY_READ | KEY_WRITE, &key) != ERROR_SUCCESS)
        return 0;
    char cur[8192];
    DWORD type = 0, size = sizeof(cur) - 1;
    LONG rc = RegQueryValueExA(key, "Path", NULL, &type, (BYTE *)cur, &size);
    if (rc != ERROR_SUCCESS) { cur[0] = '\0'; type = REG_EXPAND_SZ; }
    else cur[size] = '\0';

    /* Case-insensitive "already there?" check. */
    int present = 0;
    size_t bl = strlen(binDir);
    for (const char *p = cur; *p; p++) {
        if (_strnicmp(p, binDir, bl) == 0 &&
            (p == cur || p[-1] == ';') &&
            (p[bl] == ';' || p[bl] == '\0')) { present = 1; break; }
    }
    int ok = 1;
    if (!present) {
        char next[8192];
        if (cur[0]) snprintf(next, sizeof(next), "%s;%s", cur, binDir);
        else snprintf(next, sizeof(next), "%s", binDir);
        ok = RegSetValueExA(key, "Path", 0, REG_EXPAND_SZ,
                            (const BYTE *)next,
                            (DWORD)strlen(next) + 1) == ERROR_SUCCESS;
    }
    RegCloseKey(key);
    if (ok && !present)
        SendMessageTimeoutA(HWND_BROADCAST, WM_SETTINGCHANGE, 0,
                            (LPARAM)"Environment", SMTO_ABORTIFHUNG, 5000, NULL);
    return ok;
}

static void set_reg_str(HKEY key, const char *name, const char *value) {
    RegSetValueExA(key, name, 0, REG_SZ, (const BYTE *)value,
                   (DWORD)strlen(value) + 1);
}

/* Settings > Apps uninstall entry (per-user, no admin). */
static void write_uninstall_entry(const char *installDir) {
    HKEY key;
    const char *sub =
        "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\GX6Turbo";
    if (RegCreateKeyExA(HKEY_CURRENT_USER, sub, 0, NULL, 0, KEY_WRITE,
                        NULL, &key, NULL) != ERROR_SUCCESS)
        return;
    char buf[MAX_PATH * 2];
    set_reg_str(key, "DisplayName", "Boost GX6");
    set_reg_str(key, "DisplayVersion", GX6_VERSION);
    set_reg_str(key, "Publisher", "GeniusX6 (Adhip Pandey)");
    set_reg_str(key, "InstallLocation", installDir);
    snprintf(buf, sizeof(buf),
             "powershell -ExecutionPolicy Bypass -File \"%s\\uninstall.ps1\"",
             installDir);
    set_reg_str(key, "UninstallString", buf);
    DWORD one = 1;
    RegSetValueExA(key, "NoModify", 0, REG_DWORD, (const BYTE *)&one, 4);
    RegSetValueExA(key, "NoRepair", 0, REG_DWORD, (const BYTE *)&one, 4);
    RegCloseKey(key);
}

static int have_python(void) {
    /* py launcher first, then python on PATH. Output silenced. */
    if (system("where py >nul 2>nul") == 0) return 1;
    if (system("where python >nul 2>nul") == 0) return 1;
    return 0;
}

int main(int argc, char **argv) {
    char installDir[MAX_PATH] = "";
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--silent") == 0 || strcmp(argv[i], "/S") == 0)
            g_silent = 1;
        else if (strcmp(argv[i], "--dir") == 0 && i + 1 < argc)
            snprintf(installDir, sizeof(installDir), "%s", argv[++i]);
        else if (strcmp(argv[i], "--help") == 0 || strcmp(argv[i], "/?") == 0) {
            printf("Boost GX6 %s installer\n"
                   "Created by GeniusX6 (Adhip Pandey).\n"
                   "Usage: setup.exe [--silent] [--dir PATH]\n"
                   "Default install dir: %%LOCALAPPDATA%%\\GX6\\Turbo (no admin)\n",
                   GX6_VERSION);
            return 0;
        }
    }
    if (!installDir[0]) {
        const char *local = getenv("LOCALAPPDATA");
        if (!local || !local[0]) {
            fprintf(stderr, "LOCALAPPDATA is not set; cannot install.\n");
            return 1;
        }
        snprintf(installDir, sizeof(installDir), "%s\\GX6\\Turbo", local);
    }

    printf("Boost GX6 %s (formerly GX6 Turbo)\n"
           "Created by GeniusX6 (Adhip Pandey).\n"
           "Run a bigger LLM on the GPU you already own.\n\n"
           "Installing to: %s\n", GX6_VERSION, installDir);

    char binDir[MAX_PATH], path[MAX_PATH];
    join(binDir, sizeof(binDir), installDir, "bin");

    /* Create installDir + bin (parents via SHCreateDirectoryEx would need
       shell32; CreateDirectory chain is enough for the default path). */
    char tmp[MAX_PATH];
    snprintf(tmp, sizeof(tmp), "%s", installDir);
    for (char *p = tmp + 3; *p; p++) {
        if (*p == '\\') { *p = '\0'; CreateDirectoryA(tmp, NULL); *p = '\\'; }
    }
    CreateDirectoryA(installDir, NULL);
    CreateDirectoryA(binDir, NULL);

    int ok = 1;
    join(path, sizeof(path), installDir, "gx6_turbo.py");
    ok &= write_file(path, gx6_turbo_py, gx6_turbo_py_len);
    join(path, sizeof(path), installDir, "README.md");
    ok &= write_file(path, readme_md, readme_md_len);
    join(path, sizeof(path), installDir, "CHANGELOG.md");
    ok &= write_file(path, changelog_md, changelog_md_len);
    join(path, sizeof(path), installDir, "LICENSE");
    ok &= write_file(path, license_txt, license_txt_len);
    if (!ok) {
        fprintf(stderr, "Failed to write files to %s\n", installDir);
        return 1;
    }

    /* Shim: prefer the py launcher, fall back to python. */
    join(path, sizeof(path), binDir, "gx6-turbo.cmd");
    ok &= write_text(path,
        "@echo off\r\n"
        "where py >nul 2>nul && (py \"%~dp0..\\gx6_turbo.py\" %* & exit /b %ERRORLEVEL%)\r\n"
        "python \"%~dp0..\\gx6_turbo.py\" %*\r\n");

    /* Uninstaller script: PATH cleanup + registry + delayed self-delete. */
    char uninst[4096];
    snprintf(uninst, sizeof(uninst),
        "# Boost GX6 uninstaller. Created by GeniusX6 (Adhip Pandey).\r\n"
        "$Bin = \"%s\"\r\n"
        "$Dir = \"%s\"\r\n"
        "$p = [Environment]::GetEnvironmentVariable('Path','User')\r\n"
        "if ($p) { $n = ($p -split ';' | Where-Object { $_ -and $_ -ne $Bin }) -join ';';"
        " [Environment]::SetEnvironmentVariable('Path', $n, 'User') }\r\n"
        "Remove-Item 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\GX6Turbo'"
        " -Recurse -Force -ErrorAction SilentlyContinue\r\n"
        "Write-Host 'Boost GX6 uninstalled. Open a new terminal for PATH changes.'\r\n"
        "Start-Process cmd -ArgumentList '/c', \"timeout /t 2 >nul & rmdir /s /q `\"$Dir`\"\""
        " -WindowStyle Hidden\r\n",
        binDir, installDir);
    join(path, sizeof(path), installDir, "uninstall.ps1");
    ok &= write_text(path, uninst);
    if (!ok) {
        fprintf(stderr, "Failed to write launcher/uninstaller.\n");
        return 1;
    }

    if (!add_user_path(binDir))
        printf("Warning: could not update your user PATH. "
               "Add this folder manually: %s\n", binDir);
    write_uninstall_entry(installDir);

    if (!have_python())
        printf("\nPython 3.10+ was not found. Install it from "
               "https://www.python.org/downloads/ (tick 'Add python.exe "
               "to PATH'), then gx6-turbo will work.\n");

    printf("\nBoost GX6 installed (command unchanged: gx6-turbo).\n"
           "Open a NEW terminal, then try:\n"
           "  gx6-turbo explain\n"
           "  gx6-turbo profile\n"
           "  gx6-turbo plan --model qwen3:30b-a3b\n"
           "Uninstall any time from Settings > Apps > Boost GX6.\n");

    if (!g_silent) {
        printf("\nPress Enter to finish...");
        fflush(stdout);
        getchar();
    }
    return 0;
}
