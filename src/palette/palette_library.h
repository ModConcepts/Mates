/* Mates: the Plaits Palette builds on the MPC, and switching between them while it plays.
 *
 * A build is a configuration saved from Plaits Palette (*.plaits-palette.json). Mates finds
 * them in a folder named "Plaits Palette" at the top of any of the MPC's drives (the internal
 * drive, an SD card, a USB stick), in its own plugin folder's Palette folder (where the
 * install script puts them), and always offers the build it was made with.
 *
 * Reading drives and files is slow, so a Library does it on its own thread. The audio thread
 * only asks (RequestScan, RequestLoad, RequestFind) and collects a parsed build when one is
 * ready (TakeReady); it never waits. Each Mates instance has its own Library and plays its
 * own build. Builds stay in memory until the instance closes (a build is about 30 KB). */
#ifndef MATES_PALETTE_LIBRARY_H
#define MATES_PALETTE_LIBRARY_H

#include <atomic>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "palette/palette_config.h"

namespace palette {

constexpr int MAX_LISTED = 8;   /* the Builds panel's rows */

struct BuildEntry {
    std::string path;       /* empty: the build Mates was made with */
    std::string file;       /* the file's name */
    std::string name;       /* the build's name, as Palette saved it */
    std::string where;      /* MPC INTERNAL, SD CARD, the drive's name, WITH MATES, BUILT IN */
    int n_slots = 0, n_tables = 0, unknown = 0;
    long long mtime = 0;    /* seconds */
};

class Library {
 public:
    Library();
    ~Library();

    /* Start the thread: it looks for builds at once. plugin_folder: Mates' own folder. */
    void Start(const std::string &plugin_folder);

    /* From any thread. Each new request replaces one still waiting. */
    void RequestScan();
    void RequestLoad(int index);                                    /* a row of the list */
    void RequestFind(const std::string &name, const std::string &file);   /* a project's build */

    /* Audio thread: a build that is ready to play, or NULL. *index is its row. */
    const Config *TakeReady(int *index);

    /* Bumped whenever the list or the state below changes (for redrawing the screen). */
    int Generation() const { return generation_.load(std::memory_order_acquire); }

    /* A copy of the list (locks briefly: not from the audio thread). */
    std::vector<BuildEntry> List();
    int Count();                         /* lock-free: rows in the list */
    std::string Missing();               /* a project's build that was not found, or "" */
    BuildEntry EntryFor(const Config *c);   /* the row a build came from (by path) */

    /* Lock-free, for the audio thread's screen updates. */
    int RowStatus(int row) const;        /* 0 no build, 1 all engines in Mates, 2 some silent */
    bool HasMissing() const { return missing_flag_.load(std::memory_order_acquire) != 0; }
    /* The build this instance now plays (audio thread, after a switch); its row is kept
     * right as the list changes. PlayingRow: -1 when it is not in the list. */
    void SetPlaying(const Config *c, int row);
    int PlayingRow() const { return playing_row_.load(std::memory_order_acquire); }

 private:
    void Run();
    void Scan();
    const Config *Load(const BuildEntry &e);

    std::string plugin_folder_;
    std::thread thread_;
    std::mutex mutex_;
    std::condition_variable cv_;
    bool quit_ = false;
    bool want_scan_ = false;
    int want_load_ = -1;
    bool want_find_ = false;
    std::string find_name_, find_file_;
    bool scanned_ = false;

    std::vector<BuildEntry> list_;               /* guarded by mutex_ */
    std::string missing_;                        /* guarded by mutex_ */
    std::vector<std::unique_ptr<Config>> loaded_;   /* every build loaded, by path */
    std::vector<std::string> loaded_path_;
    std::atomic<const Config *> ready_;
    std::atomic<int> ready_index_;
    std::atomic<int> count_;
    std::atomic<int> generation_;
    std::atomic<int> row_status_[MAX_LISTED];
    std::atomic<int> missing_flag_;
    std::atomic<const Config *> playing_;
    std::atomic<int> playing_row_;
};

}  // namespace palette

#endif
