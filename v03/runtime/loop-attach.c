// QEMU-only source adaptation for review. No launcher. Do not execute on the host.
typedef unsigned long u64;
typedef unsigned int u32;
typedef unsigned char u8;
typedef long s64;
#define AT_FDCWD -100
#define O_NOFOLLOW 0100000
#define O_CLOEXEC 02000000
#define SYS_OPENAT 56
#define SYS_CLOSE 57
#define SYS_READ 63
#define SYS_IOCTL 29
#define SYS_NANOSLEEP 101
#define SYS_EXIT 93
#define SYS_GETUID 174
#define LOOP_CTL_GET_FREE 0x4c82
#define LOOP_CONFIGURE 0x4c0a
struct info64 {u64 dev,inode,rdev,offset,sizelimit;u32 number,enc,keysize,flags;u8 file[64],crypt[64],key[32];u64 init[2];};
struct config {u32 fd,block_size;struct info64 info;u64 reserved[8];};
struct ts {long sec,nsec;};
_Static_assert(sizeof(struct info64)==232,"ABI size");
_Static_assert(sizeof(struct config)==304,"ABI size");
static inline s64 call(s64 n,s64 a,s64 b,s64 c,s64 d){
 register s64 x8 __asm__("x8")=n;register s64 x0 __asm__("x0")=a;register s64 x1 __asm__("x1")=b;register s64 x2 __asm__("x2")=c;register s64 x3 __asm__("x3")=d;
 __asm__ volatile("svc 0":"+r"(x0):"r"(x8),"r"(x1),"r"(x2),"r"(x3):"memory","cc");return x0;
}
static void end(int e){call(SYS_EXIT,e,0,0,0);while(1){}}
static s64 op(const char *p){return call(SYS_OPENAT,AT_FDCWD,(s64)p,O_NOFOLLOW|O_CLOEXEC,0);}
static int exact(const char *path,const char *expected,u32 count){
 u8 buf[80];
 s64 fd=op(path);if(fd<0)return 0;
 s64 n=call(SYS_READ,fd,(s64)buf,sizeof(buf),0);call(SYS_CLOSE,fd,0,0,0);
 if(n!=(s64)count)return 0;
 for(u32 i=0;i<count;i++)if(buf[i]!=(u8)expected[i])return 0;
 return 1;
}
static int qemu_gate(void){
 static const char board[]="linux,dummy-virt";
 static const char kernel[]="6.15.0-aria-v03-sd-root\n";
 static const char gate[]="registered\n";
 return exact("/proc/device-tree/compatible",board,sizeof(board))
     && exact("/proc/sys/kernel/osrelease",kernel,sizeof(kernel)-1)
     && exact("/sys/kernel/aria_mmc_gate/state",gate,sizeof(gate)-1);
}
void _start(void){
 if(call(SYS_GETUID,0,0,0,0)!=0)end(7);
 if(!qemu_gate())end(13);
 s64 backing=op("/run/aria-sd/private/media/aria-v03/rootfs.ext4");if(backing<0)end(8);
 s64 ctl=op("/dev/loop-control");if(ctl<0)end(9);
 if(call(SYS_IOCTL,ctl,LOOP_CTL_GET_FREE,0,0)!=0)end(10);
 s64 b=-1;struct ts delay={0,100000000};
 for(int i=0;i<20;i++){b=op("/dev/loop0");if(b>=0)break;call(SYS_NANOSLEEP,(s64)&delay,0,0,0);}
 if(b<0)end(11);
 // Volatile zeroing prevents implicit libc memset in freestanding binary.
 struct config cfg;for(unsigned i=0;i<sizeof(cfg);i++)((volatile u8*)&cfg)[i]=0;
 cfg.fd=(u32)backing;cfg.info.flags=1;
 s64 ret=call(SYS_IOCTL,b,LOOP_CONFIGURE,(s64)&cfg,0);if(ret<0)end(12);
 call(SYS_CLOSE,b,0,0,0);call(SYS_CLOSE,ctl,0,0,0);call(SYS_CLOSE,backing,0,0,0);end(0);
}
