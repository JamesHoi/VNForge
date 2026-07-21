

#include "charset.h"

std::wstring AnsiToWide(LPCSTR ansiStr, UINT codePage) {
	if (!ansiStr) return L"";
	int wideCharLen = MultiByteToWideChar(codePage, 0, ansiStr, -1, NULL, 0);
	if (wideCharLen == 0) return L"";
	std::vector<wchar_t> wideBuf(wideCharLen);
	MultiByteToWideChar(codePage, 0, ansiStr, -1, &wideBuf[0], wideCharLen);
	return std::wstring(wideBuf.begin(), wideBuf.end() - 1); // -1 to exclude null terminator
}

std::string WideToAnsi(LPCWSTR wideStr, UINT codePage) {
	if (!wideStr) return "";
	int ansiCharLen = WideCharToMultiByte(codePage, 0, wideStr, -1, NULL, 0, NULL, NULL);
	if (ansiCharLen == 0) return "";
	std::vector<char> ansiBuf(ansiCharLen);
	WideCharToMultiByte(codePage, 0, wideStr, -1, &ansiBuf[0], ansiCharLen, NULL, NULL);
	return std::string(ansiBuf.begin(), ansiBuf.end() - 1); // -1 to exclude null terminator
}
