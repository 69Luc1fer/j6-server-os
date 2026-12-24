/* AArch64 Linux RAM-only return supervisor. No exec, no networking, no file writes
 * except a root-owned readiness marker. Fixed timer, fixed request, reboot only.
 * The physical J6 deployment remains unapproved. */
typedef unsigned long u64;
typedef long s64;
typedef unsigned int u32;
typedef unsigned char u8;
#define SYS_FCNTL 25L
#define SYS_OPENAT 56L
#define SYS_CLOSE 57L
#define SYS_READ 63L
#define SYS_WRITE 64L
#define SYS_PPOLL 73L
#define SYS_TIMERFD_CREATE 85L
#define SYS_TIMERFD_SETTIME 86L
#define SYS_EXIT 93L
#define SYS_REBOOT 142L
#define SYS_GETUID 174L
#define AT_FDCWD -100L
#define RDONLY 0L
#define WRONLY 1L
#define RDWR 2L
#define CREAT 0100L
#define EXCL 0200L
#define NONBLOCK 04000L
#define NOFOLLOW 0100000L
#define CLOEXEC 02000000L
#define CLOCK_MONOTONIC 1L
#define POLLIN 1
#define EINTR 4
#define EAGAIN 11
#define J6_LIMIT 120
#define QEMU_LIMIT 65
static inline s64 call(s64 n,s64 a,s64 b,s64 c,s64 d,s64 e,s64 f){
    register s64 x8 __asm__("x8")=n;
    register s64 x0 __asm__("x0")=a;register s64 x1 __asm__("x1")=b;
    register s64 x2 __asm__("x2")=c;register s64 x3 __asm__("x3")=d;
    register s64 x4 __asm__("x4")=e;register s64 x5 __asm__("x5")=f;
    __asm__ volatile("svc 0": "+r"(x0): "r"(x8),"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5):"memory","cc");
    return x0;
}
static s64 openf(const char *p,s64 flags,s64 mode){return call(SYS_OPENAT,AT_FDCWD,(s64)p,flags,mode,0,0);}
static s64 readf(s64 fd,void *p,u64 n){return call(SYS_READ,fd,(s64)p,n,0,0,0);}
static void closef(s64 fd){call(SYS_CLOSE,fd,0,0,0,0,0);}
static int log_ok;
static void log(const char *s){if(!log_ok)return;u64 n=0;while(s[n])n++;call(SYS_WRITE,2,(s64)s,n,0,0,0);}
static int eq(const u8 *a,const char *b,u64 n){for(u64 i=0;i<n;i++)if(a[i]!=(u8)b[i])return 0;return 1;}
static s64 readpath(const char *p,u8 *buf,u64 cap){s64 fd=openf(p,RDONLY|CLOEXEC|NOFOLLOW,0);if(fd<0)return fd;s64 n=readf(fd,buf,cap);closef(fd);return n;}
struct ts{long sec,nsec;};
struct timer{struct ts interval,value;};
struct pollfd{int fd;short events,revents;};
static void end(int n){call(SYS_EXIT,n,0,0,0,0,0);for(;;){}}
static void reboot_now(const char *reason){
    log(reason);
    s64 r=call(SYS_REBOOT,0xfee1deadL,0x28121969L,0x01234567L,0,0,0);
    (void)r;log("ARIA_RETURN_REBOOT_FAILED\n");end(44);
}
static int profile(void){
    u8 b[128];s64 n=readpath("/proc/device-tree/compatible",b,sizeof(b));
    static const char j6[]="samsung,j6lte\0samsung,exynos7870";
    static const char virt[]="linux,dummy-virt";
    int p=0;
    if(n==(s64)sizeof(j6)&&eq(b,j6,sizeof(j6)))p=J6_LIMIT;
    else if(n==(s64)sizeof(virt)&&eq(b,virt,sizeof(virt)))p=QEMU_LIMIT;
    else return 0;
    static const char release[]="6.15.0-aria-rescue-storage-v2\n";
    n=readpath("/proc/sys/kernel/osrelease",b,sizeof(b));
    return n==(s64)sizeof(release)-1&&eq(b,release,sizeof(release)-1)?p:0;
}
void _start(void){
    if(call(SYS_GETUID,0,0,0,0,0,0)!=0)end(2);
    /* Diagnostic output is best effort: never deliberately wait for a console. */
    s64 flags=call(SYS_FCNTL,2,3,0,0,0,0);
    if(flags>=0 && call(SYS_FCNTL,2,4,flags|NONBLOCK,0,0,0)>=0)log_ok=1;
    int limit=profile();
    if(!limit){log("ARIA_RETURN_WRONG_BOARD_OR_KERNEL\n");end(3);}
    s64 timer=call(SYS_TIMERFD_CREATE,CLOCK_MONOTONIC,CLOEXEC|NONBLOCK,0,0,0,0);
    if(timer<0){log("ARIA_RETURN_NO_TIMER\n");end(4);}
    struct timer spec={{0,0},{limit,0}};
    if(call(SYS_TIMERFD_SETTIME,timer,0,(s64)&spec,0,0,0)<0){log("ARIA_RETURN_TIMER_FAILED\n");end(5);}
    // Timer is armed first. FIFO failure does not cancel the automatic return.
    s64 fifo=openf("/aria-control/request",RDWR|NONBLOCK|NOFOLLOW|CLOEXEC,0);
    s64 marker=openf("/aria-control/armed",WRONLY|CREAT|EXCL|NOFOLLOW|CLOEXEC,0600);
    if(marker>=0){const char *v=fifo>=0?"ARMED\n":"AUTO_ONLY\n";u64 len=fifo>=0?6:10;call(SYS_WRITE,marker,(s64)v,len,0,0,0);closef(marker);}
    log(limit==J6_LIMIT?"ARIA_RETURN_ARMED_J6_120S\n":"ARIA_RETURN_ARMED_QEMU_65S\n");
    if(fifo<0)log("ARIA_RETURN_AUTO_ONLY_FIFO_UNAVAILABLE\n");
    struct pollfd p[2]={{(int)timer,POLLIN,0},{(int)fifo,POLLIN,0}};
    for(;;){
        p[0].revents=p[1].revents=0;
        s64 r=call(SYS_PPOLL,(s64)p,2,0,0,0,0);
        if(r==-EINTR)continue;
        if(r<0){log("ARIA_RETURN_POLL_ERROR\n");end(6);}
        // Deadline always wins even when the FIFO is flooded.
        if(p[0].revents&POLLIN)reboot_now("ARIA_RETURN TIMEOUT\n");
        if(p[0].revents){log("ARIA_RETURN_TIMER_EVENT_ERROR\n");end(7);}
        if(fifo>=0&&(p[1].revents&POLLIN)){
            u8 b[64];s64 n=readf(fifo,b,sizeof(b));
            if(n==7&&eq(b,"RETURN\n",7))reboot_now("ARIA_RETURN AUTHENTICATED_REQUEST\n");
            if(n>0)log("ARIA_RETURN_REQUEST_REJECTED\n");
            if(n<0&&n!=-EAGAIN&&n!=-EINTR){closef(fifo);fifo=-1;p[1].fd=-1;}
        }else if(fifo>=0&&p[1].revents){closef(fifo);fifo=-1;p[1].fd=-1;}
    }
}
