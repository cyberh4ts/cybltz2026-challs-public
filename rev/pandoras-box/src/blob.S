.section .rodata
.global child_start
child_start:
.incbin "child.elf"
.global child_end
child_end:
