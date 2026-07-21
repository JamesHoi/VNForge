#pragma once
#include <windows.h>
#include <vector>

// Patch memory with given bytes
bool PatchBytes(void* address, const BYTE* bytes, SIZE_T size);

// Search memory using pattern and mask
void* FindPattern(BYTE* base, SIZE_T size, const char* pattern, const char* mask);

std::vector<void*> FindAllPatterns(BYTE* base, SIZE_T size, const char* pattern, const char* mask);

// Get module base and size
bool GetModuleInfo(const char* moduleName, BYTE*& base, SIZE_T& size);
