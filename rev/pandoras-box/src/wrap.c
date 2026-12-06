#define _GNU_SOURCE
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>

extern const unsigned char child_start[];
extern const unsigned char child_end[];

int main(void) {
  int fd = memfd_create("box", MFD_CLOEXEC);
  if (fd < 0) _exit(1);
  size_t len = (size_t)(child_end - child_start), off = 0;
  while (off < len) {
    ssize_t w = write(fd, child_start + off, len - off);
    if (w <= 0) _exit(1);
    off += (size_t)w;
  }
  char *argv[] = {"box", 0};
  char *envp[] = {0};
  execveat(fd, "", argv, envp, AT_EMPTY_PATH);
  _exit(1);
}
