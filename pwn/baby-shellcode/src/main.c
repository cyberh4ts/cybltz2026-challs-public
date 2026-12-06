// gcc main.c -o main -fPIE -pie

#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <unistd.h>

int main(void) {
  setbuf(stdout, NULL);
  void *addr = mmap(
    NULL, 
    0x1000, 
    PROT_READ | PROT_WRITE | PROT_EXEC, 
    MAP_PRIVATE | MAP_ANONYMOUS, 
    -1, 
    0
  );
  printf(" > ");
  read(0, addr, 0x1000);
  ((void (*)(void))addr)();
}
