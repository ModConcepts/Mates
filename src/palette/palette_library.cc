// Mates: finding Plaits Palette builds on the MPC's drives and loading them off the audio
// thread. See palette_library.h.
#include "palette/palette_library.h"

#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include <algorithm>
#include <cctype>

namespace palette {

namespace {

bool read_file(const std::string &path, std::string &out) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) return false;
    char buf[8192];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        out.append(buf, n);
        if (out.size() > (8u << 20)) break;
    }
    fclose(f);
    return true;
}

bool ends_with(const std::string &s, const char *ext) {
    size_t n = strlen(ext);
    return s.size() > n && s.compare(s.size() - n, n, ext) == 0;
}

std::vector<std::string> list_dir(const std::string &dir, bool dirs) {
    std::vector<std::string> out;
    DIR *d = opendir(dir.c_str());
    if (!d) return out;
    while (struct dirent *e = readdir(d)) {
        std::string n = e->d_name;
        if (n.empty() || n[0] == '.') continue;
        struct stat st;
        if (stat((dir + "/" + n).c_str(), &st) != 0) continue;
        if (dirs ? S_ISDIR(st.st_mode) : S_ISREG(st.st_mode)) out.push_back(n);
    }
    closedir(d);
    std::sort(out.begin(), out.end());
    return out;
}

std::string upper(std::string s) {
    for (char &c : s) c = (char)toupper((unsigned char)c);
    return s;
}

}  // namespace

Library::Library()
    : ready_(nullptr), ready_index_(-1), count_(0), generation_(0), missing_flag_(0), playing_(&builtin()),
      playing_row_(0) {
    for (int i = 0; i < MAX_LISTED; ++i) row_status_[i].store(0);
    BuildEntry b;
    const Config &c = builtin();
    b.name = c.name;
    b.where = "BUILT INTO MATES";
    b.n_slots = c.n_slots;
    b.n_tables = c.n_tables;
    b.unknown = c.unknown;
    list_.push_back(b);
    count_.store(1);
    row_status_[0].store(c.unknown ? 2 : 1);
}

int Library::RowStatus(int row) const {
    return row >= 0 && row < MAX_LISTED ? row_status_[row].load(std::memory_order_acquire) : 0;
}

void Library::SetPlaying(const Config *c, int row) {
    playing_.store(c, std::memory_order_release);
    playing_row_.store(row, std::memory_order_release);
    generation_.fetch_add(1, std::memory_order_acq_rel);
}

Library::~Library() {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        quit_ = true;
    }
    cv_.notify_all();
    if (thread_.joinable()) thread_.join();
}

void Library::Start(const std::string &plugin_folder) {
    plugin_folder_ = plugin_folder;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        want_scan_ = true;
    }
    thread_ = std::thread(&Library::Run, this);
}

void Library::RequestScan() {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        want_scan_ = true;
    }
    cv_.notify_all();
}

void Library::RequestLoad(int index) {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        want_load_ = index;
        want_find_ = false;
    }
    cv_.notify_all();
}

void Library::RequestFind(const std::string &name, const std::string &file) {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        want_find_ = true;
        want_load_ = -1;
        find_name_ = name;
        find_file_ = file;
    }
    cv_.notify_all();
}

const Config *Library::TakeReady(int *index) {
    const Config *c = ready_.exchange(nullptr, std::memory_order_acq_rel);
    if (c && index) *index = ready_index_.load(std::memory_order_acquire);
    return c;
}

std::vector<BuildEntry> Library::List() {
    std::lock_guard<std::mutex> lock(mutex_);
    return list_;
}

int Library::Count() {
    return count_.load(std::memory_order_acquire);
}

std::string Library::Missing() {
    std::lock_guard<std::mutex> lock(mutex_);
    return missing_;
}

BuildEntry Library::EntryFor(const Config *c) {
    std::lock_guard<std::mutex> lock(mutex_);
    const std::string path = c && c->from_file ? c->path : "";
    for (const BuildEntry &e : list_)
        if (e.path == path) return e;
    BuildEntry b;
    if (c) {
        b.name = c->name;
        b.path = path;
        b.where = c->from_file ? "NO LONGER FOUND" : "BUILT INTO MATES";
        b.n_slots = c->n_slots;
        b.n_tables = c->n_tables;
        b.unknown = c->unknown;
    }
    return b;
}

void Library::Run() {
    for (;;) {
        bool scan = false, find = false;
        int load = -1;
        std::string name, file;
        {
            std::unique_lock<std::mutex> lock(mutex_);
            cv_.wait(lock, [this] { return quit_ || want_scan_ || want_load_ >= 0 || want_find_; });
            if (quit_) return;
            scan = want_scan_ || !scanned_;
            want_scan_ = false;
            load = want_load_;
            want_load_ = -1;
            find = want_find_;
            want_find_ = false;
            name = find_name_;
            file = find_file_;
        }
        if (scan) {
            Scan();
            scanned_ = true;
        }
        std::vector<BuildEntry> list = List();
        int pick = -1;
        if (find) {
            // 1.0 called the built-in build "Plaits"; it is "Stock" now.
            if (file.empty() && name == "Plaits") name = builtin().name;
            // A project's build: the same file first, else the same name.
            for (size_t i = 0; i < list.size() && pick < 0; ++i)
                if (!file.empty() && list[i].file == file && list[i].name == name) pick = (int)i;
            for (size_t i = 0; i < list.size() && pick < 0; ++i)
                if (list[i].name == name) pick = (int)i;
            std::lock_guard<std::mutex> lock(mutex_);
            missing_ = pick < 0 ? name : std::string();
            missing_flag_.store(pick < 0 ? 1 : 0, std::memory_order_release);
        } else if (load >= 0 && load < (int)list.size()) {
            pick = load;
            std::lock_guard<std::mutex> lock(mutex_);
            missing_.clear();
            missing_flag_.store(0, std::memory_order_release);
        }
        // (Starting up with no project plays the build built into Mates: stock Plaits.)
        if (pick >= 0) {
            const Config *c = Load(list[(size_t)pick]);
            if (c) {
                ready_index_.store(pick, std::memory_order_release);
                ready_.store(c, std::memory_order_release);
            }
        }
        generation_.fetch_add(1, std::memory_order_acq_rel);
    }
}

void Library::Scan() {
    std::vector<BuildEntry> found;
    struct Place { std::string dir, where; };
    std::vector<Place> places;
    const char *env = getenv("MATES_PALETTE_DIR");   /* for testing on a computer */
    if (env && *env) places.push_back({env, "TEST FOLDER"});
    if (!plugin_folder_.empty()) places.push_back({plugin_folder_ + "/Palette", "WITH MATES"});
    places.push_back({"/nvme/Plaits Palette", "MPC INTERNAL"});
    for (const std::string &drive : list_dir("/media", true)) {
        if (!strncmp(drive.c_str(), "acvs-", 5)) continue;   /* the MPC's own sound content */
        const bool internal = !strncmp(drive.c_str(), "az01-internal", 13) || !strncmp(drive.c_str(), "nvme", 4);
        places.push_back({"/media/" + drive + "/Plaits Palette", internal ? "MPC INTERNAL" : upper(drive)});
    }
    std::unique_ptr<Config> probe(new Config);
    for (const Place &pl : places) {
        for (const std::string &f : list_dir(pl.dir, false)) {
            if (!ends_with(f, ".plaits-palette.json")) continue;
            std::string text;
            const std::string path = pl.dir + "/" + f;
            if (!read_file(path, text) || !parse_config(text.c_str(), probe.get())) continue;
            const Config &pc = *probe;
            BuildEntry e;
            e.path = path;
            e.file = f;
            e.name = pc.name[0] ? pc.name : f.substr(0, f.size() - 20);
            e.where = pl.where;
            e.n_slots = pc.n_slots;
            e.n_tables = pc.n_tables;
            e.unknown = pc.unknown;
            struct stat st;
            if (stat(path.c_str(), &st) == 0) e.mtime = (long long)st.st_mtime;
            found.push_back(e);
        }
    }
    // Newest first; the built-in build always leads the list.
    std::stable_sort(found.begin(), found.end(),
                     [](const BuildEntry &a, const BuildEntry &b) { return a.mtime > b.mtime; });
    std::lock_guard<std::mutex> lock(mutex_);
    list_.resize(1);
    for (const BuildEntry &e : found) {
        if ((int)list_.size() >= MAX_LISTED) break;
        list_.push_back(e);
    }
    count_.store((int)list_.size(), std::memory_order_release);
    for (int i = 0; i < MAX_LISTED; ++i)
        row_status_[i].store(i < (int)list_.size() ? (list_[(size_t)i].unknown ? 2 : 1) : 0, std::memory_order_release);
    // Where the build playing now sits in the new list.
    const Config *p = playing_.load(std::memory_order_acquire);
    const std::string path = p && p->from_file ? p->path : "";
    int row = -1;
    for (size_t i = 0; i < list_.size(); ++i)
        if (list_[i].path == path) row = (int)i;
    playing_row_.store(row, std::memory_order_release);
}

const Config *Library::Load(const BuildEntry &e) {
    if (e.path.empty()) return &builtin();
    // A file read before is read again (it may have been saved over since).
    std::string text;
    std::unique_ptr<Config> c(new Config);
    if (!read_file(e.path, text) || !parse_config(text.c_str(), c.get())) return NULL;
    c->from_file = 1;
    snprintf(c->path, sizeof c->path, "%s", e.path.c_str());
    if (!c->name[0]) snprintf(c->name, sizeof c->name, "%s", e.name.c_str());
    const Config *out = c.get();
    loaded_.push_back(std::move(c));   /* kept until the instance closes: the audio thread may hold any */
    loaded_path_.push_back(e.path);
    return out;
}

}  // namespace palette
