#include "patch.h"
#include <psapi.h>
#include <cstring>
#include <vector>

// Write bytes to memory with protection change
bool PatchBytes(void* address, const BYTE* bytes, SIZE_T size) {
    DWORD oldProtect;
    if (!VirtualProtect(address, size, PAGE_EXECUTE_READWRITE, &oldProtect))
        return false;
    memcpy(address, bytes, size);
    FlushInstructionCache(GetCurrentProcess(), address, size);
    VirtualProtect(address, size, oldProtect, &oldProtect);
    return true;
}

// Compare memory to pattern using mask
static bool MatchPattern(const BYTE* data, const char* pattern, const char* mask) {
    for (; *mask; ++pattern, ++mask, ++data) {
        if (*mask == 'x' && *reinterpret_cast<const BYTE*>(pattern) != *data)
            return false;
    }
    return true;
}

// Find pattern in memory using mask
void* FindPattern(BYTE* base, SIZE_T size, const char* pattern, const char* mask) {
    SIZE_T patternLen = strlen(mask);
    for (SIZE_T i = 0; i <= size - patternLen; ++i) {
        if (MatchPattern(base + i, pattern, mask))
            return base + i;
    }
    return NULL;
}

// Find all pattern matches in memory using mask
std::vector<void*> FindAllPatterns(BYTE* base, SIZE_T size, const char* pattern, const char* mask) {
    std::vector<void*> results;
    SIZE_T patternLen = strlen(mask);
    for (SIZE_T i = 0; i <= size - patternLen; ++i) {
        if (MatchPattern(base + i, pattern, mask))
            results.push_back(base + i);
    }
    return results;
}

// Get base and size of loaded module
bool GetModuleInfo(const char* moduleName, BYTE*& base, SIZE_T& size) {
    HMODULE hMod = GetModuleHandleA(moduleName);
    if (!hMod) return false;

    MODULEINFO modInfo;
    if (!GetModuleInformation(GetCurrentProcess(), hMod, &modInfo, sizeof(modInfo)))
        return false;

    base = (BYTE*)modInfo.lpBaseOfDll;
    size = modInfo.SizeOfImage;
    return true;
}
