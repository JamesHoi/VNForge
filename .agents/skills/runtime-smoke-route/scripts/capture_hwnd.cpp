// One bounded Windows.Graphics.Capture request for one explicit HWND/PID.
// stdout is little-endian client width, height and packed BGRX. No display capture.
#define NOMINMAX
#include <windows.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <fcntl.h>
#include <io.h>
#include <cstdio>
#include <stdexcept>
#include <string>
using namespace winrt;
using namespace winrt::Windows::Graphics::Capture;
using namespace winrt::Windows::Graphics::DirectX;
using namespace winrt::Windows::Graphics::DirectX::Direct3D11;

static void validate(HWND window, DWORD expected) {
    DWORD pid = 0;
    if (!window || !expected || !GetWindowThreadProcessId(window, &pid) ||
        pid != expected || !IsWindowVisible(window) || IsIconic(window))
        throw std::runtime_error("window closed, changed ownership or minimized");
}

static int capture(HWND window, DWORD pid) {
    validate(window, pid);
    init_apartment(apartment_type::multi_threaded);
    if (!GraphicsCaptureSession::IsSupported())
        throw std::runtime_error("WGC unavailable");
    auto factory = get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
    GraphicsCaptureItem item{nullptr};
    check_hresult(factory->CreateForWindow(window, guid_of<GraphicsCaptureItem>(), put_abi(item)));
    com_ptr<ID3D11Device> device;
    com_ptr<ID3D11DeviceContext> context;
    check_hresult(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr,
        D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION,
        device.put(), nullptr, context.put()));
    com_ptr<::IInspectable> surfaceDevice;
    check_hresult(CreateDirect3D11DeviceFromDXGIDevice(
        device.as<IDXGIDevice>().get(), surfaceDevice.put()));
    auto pool = Direct3D11CaptureFramePool::CreateFreeThreaded(
        surfaceDevice.as<IDirect3DDevice>(), DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, item.Size());
    auto session = pool.CreateCaptureSession(item);
    // Capture the game pixels, not cursor motion. Releases before 2004 lack this property.
    try { session.IsCursorCaptureEnabled(false); } catch (hresult_error const&) {}
    session.StartCapture();
    Direct3D11CaptureFrame frame{nullptr};
    auto deadline = GetTickCount64() + 1100;
    while (!(frame = pool.TryGetNextFrame()) && GetTickCount64() < deadline) Sleep(12);
    if (!frame) throw std::runtime_error("no WGC frame before timeout");
    auto access = frame.Surface().as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
    com_ptr<ID3D11Texture2D> texture;
    check_hresult(access->GetInterface(IID_PPV_ARGS(texture.put())));
    D3D11_TEXTURE2D_DESC spec{};
    texture->GetDesc(&spec);
    RECT client{}, bounds{};
    POINT origin{};
    validate(window, pid);
    if (!GetClientRect(window, &client) || !ClientToScreen(window, &origin))
        throw std::runtime_error("invalid client rectangle");
    auto size = frame.ContentSize();
    auto sameSize = [&]() {
        return bounds.right - bounds.left == size.Width && bounds.bottom - bounds.top == size.Height;
    };
    if (FAILED(DwmGetWindowAttribute(window, DWMWA_EXTENDED_FRAME_BOUNDS, &bounds, sizeof(bounds)))
        || !sameSize()) {
        if (!GetWindowRect(window, &bounds) || !sameSize())
            throw std::runtime_error("WGC frame changed size or DPI");
    }
    LONG x = origin.x - bounds.left, y = origin.y - bounds.top;
    LONG w = client.right, h = client.bottom;
    if (x < 0 || y < 0 || w <= 0 || h <= 0 || x+w > size.Width || y+h > size.Height ||
        x+w > static_cast<LONG>(spec.Width) || y+h > static_cast<LONG>(spec.Height))
        throw std::runtime_error("client crop out of bounds");
    spec.Usage = D3D11_USAGE_STAGING;
    spec.BindFlags = spec.MiscFlags = 0;
    spec.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    com_ptr<ID3D11Texture2D> staging;
    check_hresult(device->CreateTexture2D(&spec, nullptr, staging.put()));
    context->CopyResource(staging.get(), texture.get());
    D3D11_MAPPED_SUBRESOURCE data{};
    check_hresult(context->Map(staging.get(), 0, D3D11_MAP_READ, 0, &data));
    validate(window, pid);
    _setmode(_fileno(stdout), _O_BINARY);
    fwrite(&w, 4, 1, stdout);
    fwrite(&h, 4, 1, stdout);
    for (LONG i = 0; i < h; ++i)
        fwrite(static_cast<BYTE*>(data.pData) + (i+y)*data.RowPitch + x*4, 4, w, stdout);
    context->Unmap(staging.get(), 0);
    frame.Close();
    session.Close();
    pool.Close();
    return ferror(stdout) ? 3 : 0;
}

int wmain(int argc, wchar_t** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: capture_hwnd HWND PID DESKTOP_OR_EMPTY");
        if (*argv[3]) {
            HDESK desk = OpenDesktopW(argv[3], 0, FALSE, DESKTOP_READOBJECTS |
                                     DESKTOP_CREATEWINDOW | DESKTOP_WRITEOBJECTS | DESKTOP_ENUMERATE);
            if (!desk || !SetThreadDesktop(desk))
                throw std::runtime_error("cannot access requested desktop");
            // Process termination closes the worker's desktop handle.
        }
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
        return capture(reinterpret_cast<HWND>(std::stoull(argv[1])), std::stoul(argv[2]));
    } catch (hresult_error const& err) {
        fprintf(stderr, "WGC HRESULT 0x%08x\n", static_cast<unsigned>(err.code().value));
    } catch (std::exception const& err) {
        fprintf(stderr, "%s\n", err.what());
    }
    return 2;
}
