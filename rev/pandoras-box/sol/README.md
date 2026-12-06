# pandora's box Writeup

## Spotting the trick

`strace -f ./packed` is enough to see what is going on:

```text
memfd_create("box", MFD_CLOEXEC) = 3
execveat(3, "", ["box"], ..., AT_EMPTY_PATH) = 0
memfd_create("box", MFD_CLOEXEC) = 3
execveat(3, "", ["box"], ..., AT_EMPTY_PATH) = 0
...
```

Each layer writes the next ELF into an anonymous memory file and `execveat`s it,
replacing itself. This repeats about 100 times before the innermost layer prints
`> ` and reads a line. Nothing ever touches disk.

## Getting the innermost layer

Catch the final `execveat` and copy the memfd it is about to run. Under gdb:

```python
gdb.execute("catch syscall execveat")
gdb.execute("run < /dev/null")
while True:
    pid = gdb.selected_inferior().pid
    shutil.copy(f"/proc/{pid}/fd/3", "inner.elf")  # keep overwriting
    try:
        gdb.execute("continue")
    except gdb.error:
        break  # last copy is the innermost layer
```

## Breaking the check

The innermost layer still has symbols. It runs RC4 over your input with
`key = "just_one_more_layer_bro"` and compares to `enc_flag`. RC4 is its own
inverse, so:

```python
flag = rc4(b"just_one_more_layer_bro", enc_flag)
```

`solve.py` dumps the innermost layer, reads `enc_flag` and `key` from it, and
prints the flag.

```sh
python3 solve.py
```

Flag: `CYBLTZ2026{just_keep_unpacking_and_unpacking_and_unpacking_and_unpacking...}`
