#pragma once

#include <Windows.h>

typedef int (WINAPI* fnMessageBoxA)(
	_In_opt_ HWND   hWnd,
	_In_opt_ LPCSTR lpText,
	_In_opt_ LPCSTR lpCaption,
	_In_     UINT   uType
	);
typedef int (WINAPI* fnMessageboxW)(
	_In_opt_ HWND    hWnd,
	_In_opt_ LPCWSTR lpText,
	_In_opt_ LPCWSTR lpCaption,
	_In_     UINT    uType
	);
typedef HFONT(WINAPI* fnCreateFontA)(
	_In_ int    cHeight,
	_In_ int    cWidth,
	_In_ int    cEscapement,
	_In_ int    cOrientation,
	_In_ int    cWeight,
	_In_ DWORD  bItalic,
	_In_ DWORD  bUnderline,
	_In_ DWORD  bStrikeOut,
	_In_ DWORD  iCharSet,
	_In_ DWORD  iOutPrecision,
	_In_ DWORD  iClipPrecision,
	_In_ DWORD  iQuality,
	_In_ DWORD  iPitchAndFamily,
	_In_ LPCSTR pszFaceName
	);
typedef BOOL(WINAPI* fnSetWindowTextA)(
	_In_     HWND   hWnd,
	_In_opt_ LPCSTR lpString
	);
typedef HWND(WINAPI* fnCreateWindowExA)(
	_In_     DWORD     dwExStyle,
	_In_opt_ LPCSTR    lpClassName,
	_In_opt_ LPCSTR    lpWindowName,
	_In_     DWORD     dwStyle,
	_In_     int       X,
	_In_     int       Y,
	_In_     int       nWidth,
	_In_     int       nHeight,
	_In_opt_ HWND      hWndParent,
	_In_opt_ HMENU     hMenu,
	_In_opt_ HINSTANCE hInstance,
	_In_opt_ LPVOID    lpParam
	);