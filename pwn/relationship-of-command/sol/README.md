# relationship-of-command Writeup

## double free (advanced skibidi mode)

problem with this challenge is that u have control of one alloc and one alloc only, so you can't do any of the regular double-freeing tricks which requires multiple allocs (free a, free b, free a again in fastbins). you therefore need to get your alloc'd chunk to be the same as the allocated command chunk, which is the third allocation of size 0x220 all in one big row.

if it wasn't the third allocation, u could just alloc 0x220, free, and then trigger the Cmd allocation, and your stored pointer is now aliased to the Cmd alloc and u can free it and win.

as such this requires elite fengshui through stashing chunks in unsorted bin and tcache. you can stash one chunk of the correct size in tcache, but naturally you cannot populate tcache more (because doing so would require holding onto multiple mallocs)

you need to use remaindering. allocate big big chunk (maybe size 0x700), free it to go to unsorted, and then allocate a size of 0x5d0 (0x700 - 0x220) to leave youreslf with a chunk of size 0x220 in smallbins.

then, do another large allocation and free it. now, your aliased pointer will point to top chunk! after triggering the cmd alloc, the first alloc will be serviced from tcache, next one from smallbins, and third one will be sectioned off from top chunk. therefore you are now winner.
