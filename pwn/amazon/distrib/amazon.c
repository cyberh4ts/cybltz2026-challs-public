// gcc amazon.c -o amazon -g -fPIE -pie -fno-stack-protector -Wl,-rpath,. -Wl,--dynamic-linker=./ld-2.39.so

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

struct Box {
  unsigned long long next_box_offset;
  unsigned long long sz;
  char* buf;
};

struct Box local_box_A __attribute__((section(".box_section"))) = {0x20, 0x10, 0};

void menu() {
  char c;
  struct Box* heap_b = 0;

  puts("[1] allocate heap box (bulk order)");
  puts("[2] parse all boxes");
  puts("[3] delete heap box");

  while (1) {
    printf("[?] option > ");

    c = getc(stdin);
    getchar();

    switch (c) {
      case '1':
        int bulk;
        char buf[0x2000] = {0};
        unsigned long long next_offset;
        unsigned long long sz;

        printf("[? enter num boxes > ");
        scanf("%ld", &bulk);
        getchar();

        printf("[?] enter box offset > ");
        scanf("%ld", &next_offset);
        getchar();

        printf("[?] enter box sz > ");
        scanf("%ld", &sz);
        getchar();

        if (sz > 0x2000) break;

        printf("[?] enter box content > ");
        fgets(buf, sz, stdin);

        for (int i = 0; i < bulk; i++) {
          char* heap_bbuf = (char*) malloc(sz);
          heap_b = (struct Box*) malloc(sizeof(struct Box));
          heap_b->sz = 0x10;
          heap_b->buf = heap_bbuf;
          memcpy(&heap_b->next_box_offset, &next_offset, sizeof(next_offset));
          memcpy(&heap_b->sz,              &sz,          sizeof(sz));
          memcpy(heap_bbuf, buf, sz);
        }

        break;

      case '2':
        struct Box* box = &local_box_A;
        while (1) {
          if ((long long)(box->next_box_offset) < 0) break;
          box = (struct Box*)((void*)box + box->next_box_offset);

          if (!box->next_box_offset) {
            printf("[!] found invalid box\n");
            break;
          }

          if (box->buf[0] != 'A') {
            printf("[!] empty box found, enter contents > ");
            fgets(box->buf, box->sz, stdin);
          };

        }
        break;

      case '3':
        free(heap_b->buf);
        free(heap_b);
        heap_b = 0;
        break;

      case 'q':
      default:
        exit(0);
    }
  }
}

int main(void) {
  setbuf(stdin, NULL);
  setbuf(stdout, NULL);

  local_box_A.buf = malloc(0x20);

  puts("[!] THE AMAZON WAREHOUSE!!!");

  printf("[?] fill first box > ");
  fgets(local_box_A.buf, 0x20, stdin);

  printf("[?] define first box offset > ");
  scanf("%ld", &local_box_A.next_box_offset);
  getchar();

  menu();
}
