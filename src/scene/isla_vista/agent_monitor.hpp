#pragma once
#ifdef _WIN32
#include <windows.h>
#include <winternl.h>
#include <tlhelp32.h>
#include <d3dkmthk.h>
#include <filesystem>
#include <fstream>
#include <map>
#include <string>
#include <vector>
#include <optional>
#include <chrono>
#include <future>
#include <algorithm>
#pragma comment(lib,"gdi32.lib")

namespace aether::isla_vista {
struct Worker {
    DWORD pid{};
    std::string name;
    bool active{};
    std::optional<UINT64> bytes;
    ULONGLONG born{};
};

struct AgentReport {
    std::vector<Worker> workers;
    std::vector<std::string> waiting;
    std::optional<UINT64> desktop;
    bool incomplete{};
    bool occupied{};
};

// The driver supplies per-process local usage on the exact Vulkan adapter.
// Driver pool reservations and an agent's live image sizes are different metrics.
struct LocalMemory {
    D3DKMT_OPENADAPTERFROMLUID adapter{};
    explicit LocalMemory(LUID id) {
        adapter.AdapterLuid = id;
        if (!(id.HighPart || id.LowPart) || D3DKMTOpenAdapterFromLuid(&adapter) != 0)
            adapter.hAdapter = 0;
    }
    ~LocalMemory() {
        if (adapter.hAdapter) {
            D3DKMT_CLOSEADAPTER close{adapter.hAdapter};
            (void)D3DKMTCloseAdapter(&close);
        }
    }
    std::optional<UINT64> read(HANDLE process) const {
        if (!adapter.hAdapter) return {};
        D3DKMT_QUERYVIDEOMEMORYINFO info{};
        info.hAdapter = adapter.hAdapter;
        info.hProcess = process;
        info.MemorySegmentGroup = D3DKMT_MEMORY_SEGMENT_GROUP_LOCAL;
        if (D3DKMTQueryVideoMemoryInfo(&info) != 0) return {};
        return info.CurrentUsage;
    }
};

inline bool byteOccupied(const std::filesystem::path& file, DWORD byte) {
    HANDLE h = CreateFileW(file.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                           nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return GetLastError() != ERROR_FILE_NOT_FOUND;
    OVERLAPPED offset{};
    offset.Offset = byte;
    BOOL ok = LockFileEx(h, LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, &offset);
    if (ok) UnlockFileEx(h, 0, 1, 0, &offset);
    CloseHandle(h);
    return !ok;
}

inline AgentReport collectAgents(const std::filesystem::path& build, LUID id, const std::vector<Worker>& previous) {
    AgentReport report;
    LocalMemory memory(id);
    report.desktop = memory.read(nullptr);
    report.occupied = byteOccupied(build/L"frontage-gpu.lock",0);
    std::map<DWORD,std::string> owners;
    std::error_code ec;
    auto folder = build/L"studio-queue";
    if (std::filesystem::is_directory(folder,ec)) {
        for (auto& entry : std::filesystem::directory_iterator(folder)) {
            if (entry.path().extension() != ".job" || !byteOccupied(entry.path(),16384)) continue;
            // studio_queue emits a bounded, single-line record. Older tickets
            // lack cpu_only and use the same pid, tool and state fields.
            std::ifstream file(entry.path());
            char buf[4096]{};
            if (!file.getline(buf,sizeof(buf))) { report.incomplete = true; continue; }
            std::string row(buf);
            auto start = row.find("\"tool\": \"");
            auto pid = row.find("\"pid\": ");
            if (pid == std::string::npos || start == std::string::npos) { report.incomplete=true; continue; }
            if (row.find("frontage-gpu.lock")==std::string::npos ||
                row.find("\"cpu_only\": true")!=std::string::npos) continue;
            auto name = row.substr(start+9,row.find('"',start+9)-(start+9));
            if (row.find("\"state\": \"running\"")!=std::string::npos)
                owners[std::strtoul(row.c_str()+pid+7,nullptr,10)] = name;
            else report.waiting.push_back(name);
        }
    }
    if (ec && ec != std::errc::no_such_file_or_directory) report.incomplete=true;
    std::map<DWORD,DWORD> parent;
    std::map<DWORD,std::string> engines;
    auto snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    PROCESSENTRY32W proc{};
    proc.dwSize = sizeof(proc);
    if (snapshot == INVALID_HANDLE_VALUE || !Process32FirstW(snapshot,&proc)) report.incomplete = true;
    else do {
        parent[proc.th32ProcessID] = proc.th32ParentProcessID;
        if (proc.th32ProcessID != GetCurrentProcessId() &&
            (!_wcsicmp(proc.szExeFile,L"cybrvybe_engine.exe") || !_wcsicmp(proc.szExeFile,L"cybrvybe_studio.exe")))
            engines[proc.th32ProcessID] = "Other Studio process";
    } while (Process32NextW(snapshot,&proc));
    if (snapshot != INVALID_HANDLE_VALUE) CloseHandle(snapshot);
    std::map<DWORD,Worker> candidates;
    for (auto& old : previous) {
        if (parent.count(old.pid) && old.born)
            candidates[old.pid] = {old.pid,old.name,false,{},old.born};
    }
    for (auto& [pid,name] : engines) candidates.try_emplace(pid,Worker{pid,name,false});
    for (auto& [pid,name] : owners) candidates[pid] = {pid,name,true};
    for (auto& [pid,ppid] : parent) {
        if (pid == GetCurrentProcessId() || owners.count(pid)) continue;
        DWORD ancestor=ppid;
        for (unsigned i=0; ancestor && i<16; ++i) {
            if (owners.count(ancestor)) {
                candidates[pid]={pid,owners[ancestor],true};
                break;
            }
            auto it=parent.find(ancestor);
            if (it==parent.end()) break;
            ancestor=it->second;
        }
    }
    for (auto& [pid,w] : candidates) {
        auto handle=OpenProcess(PROCESS_QUERY_INFORMATION,FALSE,pid);
        if (handle) {
            FILETIME start{},exit{},kernel{},user{};
            GetProcessTimes(handle,&start,&exit,&kernel,&user);
            auto born = (ULONGLONG(start.dwHighDateTime)<<32) | start.dwLowDateTime;
            if (w.born && w.born!=born) { CloseHandle(handle); continue; }
            w.born=born;
            w.bytes=memory.read(handle);
            CloseHandle(handle);
        }
        if (w.active || !w.bytes || *w.bytes) report.workers.push_back(w);
    }
    return report;
}

// Never enumerate processes or query the driver on a presentation frame.
class AgentMonitor {
    std::future<AgentReport> pending;
    std::chrono::steady_clock::time_point next{};
public:
    AgentReport report;
    bool sampled{};
    void refresh(const std::filesystem::path& build, LUID id) {
        using namespace std::chrono;
        auto now=steady_clock::now();
        if (pending.valid()) {
            if (pending.wait_for(seconds(0))!=std::future_status::ready) return;
            try { report=pending.get(); sampled=true; }
            catch (...) { report.incomplete=true; }
            next=now+seconds(1);
        }
        if (now < next) return;
        try { pending=std::async(std::launch::async,collectAgents,build,id,report.workers); }
        catch (...) { report.incomplete=true; next=now+seconds(2); }
    }
};
}
#endif
