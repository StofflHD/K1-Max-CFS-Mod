.option pic0
.text
.globl __start
.type __start,@function
.ent __start
__start:
  move $31,$0
  la $28,_gp
  la $4,main
  lw $5,0($29)
  addiu $6,$29,4
  and $29,-8
  addiu $29,$29,-32
  la $7,noop
  la $8,noop
  sw $8,16($29)
  sw $2,20($29)
  sw $29,24($29)
  la $25,__libc_start_main
  jalr $25
  break
.end __start
noop:
  jr $31
  nop
.data
.globl __data_start
__data_start:
.word 0
.bss
.space 64
.section .init,"ax",@progbits
.globl _init
_init:
 jr $31
 nop
.section .fini,"ax",@progbits
.globl _fini
_fini:
 jr $31
 nop
.section .rodata
.globl _IO_stdin_used
.type _IO_stdin_used,@object
_IO_stdin_used:
.word 0x20001
.size _IO_stdin_used,4
