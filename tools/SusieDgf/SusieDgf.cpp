#include <windows.h>
#include <wincodec.h>

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using GetPictureProc = int(WINAPI*)(LPSTR, long, unsigned int, HANDLE*, HANDLE*, FARPROC, long);

class ComScope {
public:
    ComScope() : result_(CoInitializeEx(nullptr, COINIT_MULTITHREADED)) {}
    ~ComScope() { if (SUCCEEDED(result_)) CoUninitialize(); }
    bool ok() const { return SUCCEEDED(result_) || result_ == RPC_E_CHANGED_MODE; }
private:
    HRESULT result_;
};

template <typename T>
class ComPtr {
public:
    ~ComPtr() { if (value_) value_->Release(); }
    T** put() { return &value_; }
    T* get() const { return value_; }
    T* operator->() const { return value_; }
private:
    T* value_ = nullptr;
};

std::vector<unsigned char> read_file(const std::filesystem::path& path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) throw std::runtime_error("cannot open input");
    const auto size = input.tellg();
    if (size <= 0 || size > LONG_MAX) throw std::runtime_error("invalid input size");
    std::vector<unsigned char> data(static_cast<size_t>(size));
    input.seekg(0);
    input.read(reinterpret_cast<char*>(data.data()), size);
    if (!input) throw std::runtime_error("cannot read input");
    return data;
}

class Decoder {
public:
    explicit Decoder(const std::filesystem::path& plugin) {
        module_ = LoadLibraryW(plugin.c_str());
        if (!module_) throw std::runtime_error("cannot load Susie plug-in");
        get_picture_ = reinterpret_cast<GetPictureProc>(GetProcAddress(module_, "GetPicture"));
        if (!get_picture_) throw std::runtime_error("GetPicture export is missing");
        const HRESULT result = CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(factory_.put()));
        if (FAILED(result)) throw std::runtime_error("cannot create WIC factory");
    }

    ~Decoder() { if (module_) FreeLibrary(module_); }

    void convert(const std::filesystem::path& input, const std::filesystem::path& output) {
        auto data = read_file(input);
        HANDLE info_handle = nullptr;
        HANDLE bits_handle = nullptr;
        const int result = get_picture_(reinterpret_cast<LPSTR>(data.data()), static_cast<long>(data.size()), 1, &info_handle, &bits_handle, nullptr, 0);
        if (result != 0 || !info_handle || !bits_handle) throw std::runtime_error("GetPicture failed: " + std::to_string(result));
        auto* info = static_cast<BITMAPINFO*>(LocalLock(info_handle));
        auto* bits = static_cast<unsigned char*>(LocalLock(bits_handle));
        if (!info || !bits) {
            if (info) LocalUnlock(info_handle);
            if (bits) LocalUnlock(bits_handle);
            LocalFree(info_handle);
            LocalFree(bits_handle);
            throw std::runtime_error("cannot lock Susie output");
        }
        try {
            write_png(info->bmiHeader, bits, output);
        } catch (...) {
            LocalUnlock(info_handle);
            LocalUnlock(bits_handle);
            LocalFree(info_handle);
            LocalFree(bits_handle);
            throw;
        }
        LocalUnlock(info_handle);
        LocalUnlock(bits_handle);
        LocalFree(info_handle);
        LocalFree(bits_handle);
    }

private:
    void write_png(const BITMAPINFOHEADER& header, const unsigned char* bits, const std::filesystem::path& output) {
        if (header.biWidth <= 0 || header.biHeight == 0 || header.biCompression != BI_RGB || (header.biBitCount != 24 && header.biBitCount != 32)) {
            throw std::runtime_error("unsupported Susie DIB format");
        }
        const UINT width = static_cast<UINT>(header.biWidth);
        const UINT height = static_cast<UINT>(header.biHeight < 0 ? -header.biHeight : header.biHeight);
        const UINT stride = ((width * header.biBitCount + 31) / 32) * 4;
        std::vector<unsigned char> top_down(static_cast<size_t>(stride) * height);
        for (UINT row = 0; row < height; ++row) {
            const UINT source_row = header.biHeight > 0 ? height - 1 - row : row;
            std::copy_n(bits + static_cast<size_t>(source_row) * stride, stride, top_down.data() + static_cast<size_t>(row) * stride);
        }
        std::filesystem::create_directories(output.parent_path());
        ComPtr<IWICStream> stream;
        ComPtr<IWICBitmapEncoder> encoder;
        ComPtr<IWICBitmapFrameEncode> frame;
        ComPtr<IPropertyBag2> properties;
        if (FAILED(factory_->CreateStream(stream.put())) || FAILED(stream->InitializeFromFilename(output.c_str(), GENERIC_WRITE))) throw std::runtime_error("cannot open PNG output");
        if (FAILED(factory_->CreateEncoder(GUID_ContainerFormatPng, nullptr, encoder.put())) || FAILED(encoder->Initialize(stream.get(), WICBitmapEncoderNoCache))) throw std::runtime_error("cannot initialize PNG encoder");
        if (FAILED(encoder->CreateNewFrame(frame.put(), properties.put())) || FAILED(frame->Initialize(properties.get())) || FAILED(frame->SetSize(width, height))) throw std::runtime_error("cannot initialize PNG frame");
        WICPixelFormatGUID format = header.biBitCount == 32 ? GUID_WICPixelFormat32bppBGRA : GUID_WICPixelFormat24bppBGR;
        if (FAILED(frame->SetPixelFormat(&format))) throw std::runtime_error("cannot set PNG pixel format");
        if (FAILED(frame->WritePixels(height, stride, static_cast<UINT>(top_down.size()), top_down.data())) || FAILED(frame->Commit()) || FAILED(encoder->Commit())) throw std::runtime_error("cannot write PNG pixels");
    }

    HMODULE module_ = nullptr;
    GetPictureProc get_picture_ = nullptr;
    ComPtr<IWICImagingFactory> factory_;
};

bool is_dgf(const std::filesystem::path& path) {
    std::wstring extension = path.extension().wstring();
    std::transform(extension.begin(), extension.end(), extension.begin(), towlower);
    return extension == L".dgf";
}

int wmain(int argc, wchar_t** argv) {
    if (argc != 4) {
        std::wcerr << L"usage: SusieDgf.exe <ifdgf.spi> <input-file-or-directory> <output-file-or-directory>\n";
        return 2;
    }
    ComScope com;
    if (!com.ok()) return 2;
    try {
        Decoder decoder(argv[1]);
        const std::filesystem::path input(argv[2]);
        const std::filesystem::path output(argv[3]);
        size_t converted = 0;
        size_t failed = 0;
        if (std::filesystem::is_regular_file(input)) {
            decoder.convert(input, output);
            converted = 1;
        } else {
            for (const auto& entry : std::filesystem::recursive_directory_iterator(input)) {
                if (!entry.is_regular_file() || !is_dgf(entry.path())) continue;
                auto relative = std::filesystem::relative(entry.path(), input);
                auto destination = output / relative;
                destination += L".png";
                try {
                    decoder.convert(entry.path(), destination);
                    ++converted;
                } catch (const std::exception& error) {
                    std::wcerr << relative.wstring() << L": " << error.what() << L"\n";
                    ++failed;
                }
            }
        }
        std::wcout << L"converted=" << converted << L" failed=" << failed << L"\n";
        return failed == 0 ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 2;
    }
}
