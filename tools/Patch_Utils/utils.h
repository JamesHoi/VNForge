#pragma once

#define _CRT_SECURE_NO_WARNINGS
#include "detours.h"
#pragma comment(lib, "detours.lib")

#include <Windows.h>

#include "winapi.h"
#include "patch.h"
#include "charset.h"

__declspec(dllexport)void WINAPI Dummy()
{

}