// Loaded with LD_PRELOAD in the process of the driver. A pseudo terminal holds about 12 KiB and a USB
// serial adapter 4 KiB: this blocks write() when 4 KiB are waiting, as the adapter does.
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include "shared.hpp"
static Wire * wires = nullptr;
static int side[4096];
extern "C" int open(const char * path, int flags, ...)
{
  static auto real = reinterpret_cast<int (*)(const char *, int, ...)>(dlsym(RTLD_NEXT, "open"));
  va_list list; va_start(list, flags); const int mode = va_arg(list, int); va_end(list);
  const int fd = real(path, flags, mode);
  if (path && fd >= 0 && fd < 4096) {
    side[fd] = 0;
    if (!strncmp(path, "/tmp/alpha_", 11)) {
      if (!wires) {
        const int shm = shm_open(kWireName, O_RDWR, 0666);
        wires = static_cast<Wire *>(mmap(nullptr, 2 * sizeof(Wire), PROT_READ | PROT_WRITE, MAP_SHARED, shm, 0));
      }
      side[fd] = path[11] == 'l' ? 1 : 2;
    }
  }
  return fd;
}
extern "C" ssize_t write(int fd, const void * data, size_t size)
{
  static auto real = reinterpret_cast<ssize_t (*)(int, const void *, size_t)>(dlsym(RTLD_NEXT, "write"));
  if (fd >= 0 && fd < 4096 && side[fd]) {
    Wire & wire = wires[side[fd] - 1];
    const timespec pause{0, 100000};
    while (wire.written - wire.consumed + int64_t(size) > 4096) {syscall(SYS_nanosleep, &pause, nullptr);}
    wire.written += size;
  }
  return real(fd, data, size);
}
