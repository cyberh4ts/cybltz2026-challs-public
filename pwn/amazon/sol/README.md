# amazon-warehouse Writeup

## The bug

"Parse all boxes" walks a linked list by a raw, attacker-controlled byte offset
and then writes into whatever it lands on:

```c
case '2':
  struct Box* box = &local_box_A;
  while (1) {
    if ((long long)(box->next_box_offset) < 0) break;
    box = (struct Box*)((void*)box + box->next_box_offset);  // byte offset, no bound
    if (!box->next_box_offset) { puts("[!] found invalid box"); break; }
    if (box->buf[0] != 'A')
      fgets(box->buf, box->sz, stdin);   // write to a buf/sz we can control
  }
```

`local_box_A` is a global in its own section (`.box_section`), so the walk always
starts from a known image offset. The `allocate` menu lets us spray heap boxes
whose `next_box_offset`, `sz`, and `buf` contents we choose, so we can groom the
heap until the cursor stops on a box whose `buf` points where we want and whose
`sz` lets us write as much as we need — an arbitrary write.

## Leak

We first steer the write onto `_IO_2_1_stdout_` and set its `_flags` to
`0xfbad3887`. That makes the next write flush the stdout buffer, which dumps a
libc pointer. Subtracting the fixed offset `0x205644` (into the bundled libc)
gives the libc base. The dump can interleave with menu text, so the solver
validates that the leak is page-aligned and reconnects/retries when it is not.

## House of Apple 2

With libc known, a second parse writes a House of Apple 2 FILE struct over
`_IO_2_1_stdout_` / `_IO_wfile_jumps` (via `pwncli`'s
`house_of_apple2_execmd_when_do_IO_operation`). The large offset table in the
solver is a snapshot of the stdout + wide-data + rtld region with the
libc-relative words relocated to the leaked base, leaving only the vtable and
handler words we hijack. The next operation on stdout calls `system`, and we run
`cat flag.txt`.

```sh
python3 solve.py <CHALLENGE_HOST> 22029
```

`solve.py` needs `pwntools` and `pwncli`. Flag:
`CYBLTZ2026{e9a0562d09d96f91b9aaca96e14e08f6}`
