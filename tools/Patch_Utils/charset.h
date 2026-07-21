#pragma once

#include <Windows.h>
#include <iostream>
#include <string>
#include <vector>

extern std::wstring AnsiToWide(LPCSTR ansiStr, UINT codePage);
extern std::string WideToAnsi(LPCWSTR wideStr, UINT codePage);
