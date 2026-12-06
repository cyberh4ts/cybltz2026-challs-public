// gcc main.c -o main -g -fPIE -pie -Wl,-z,relro,-z,now -Wl,-rpath,. -Wl,--dynamic-linker=./ld-linux-x86-64.so.2

#include <stdio.h>
#include <stdlib.h>

typedef struct {
  char metadata[0x10];
  void* input;
  void* output;
  char command[0x200];
} Command;

char *chunk = NULL;
Command *main_command = NULL;

int main(void) {
  setbuf(stdin, NULL);
  setbuf(stdout, NULL);

  char* c;
  unsigned short sz;
  char tmp[0x10];

  char* cmd_a;
  char* cmd_b;

  while (1) {
    printf("cmd > ");
    c = malloc(0x10);
    fgets(c, 0x10, stdin);

    if (c[0]) {
      switch (c[0]) {
        case 'm':
          sz = *(unsigned short*) (c+1);
          chunk = malloc(sz);
          printf("content > ");
          if (sz <= 0x10) break; 
          fgets(chunk+0x10, sz-0x10, stdin);
          break;
        case 'f':
          free(chunk);
          break;
        case 'i':
          if (!main_command) {
            cmd_a = malloc(sizeof(Command));
            cmd_b = malloc(sizeof(Command));
            main_command = malloc(sizeof(Command));
            main_command->input = cmd_a;
            main_command->output = cmd_b;
            puts("successfully initialized");
          }
          break;
        case 'w':
          if (main_command) {
            printf("write > ");
            fgets(((Command*)(main_command->output))->command, 0x200, stdin);
          }
          break;
        case 'l':
          if (main_command) {
            printf("input > %s, output > %s\n", main_command->input, main_command->output);
          }
          break;
        case 'q':
        default:
          exit(0);
      }
      free(c);
    }
  }
}
