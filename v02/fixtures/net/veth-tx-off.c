/* Deliberately narrow laboratory ethtool ioctl helper. No arguments, only lab0. */
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <net/if.h>
#include <net/if_arp.h>
#include <linux/ethtool.h>
#include <linux/sockios.h>
static int call(int s, void *d) {
    struct ifreq req = {0};
    memcpy(req.ifr_name,"lab0",sizeof("lab0"));
    req.ifr_data = d;
    return ioctl(s,SIOCETHTOOL,&req);
}
static int dormant_sit(void) {
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    if(fd<0)return 0;
    struct ifreq r={0};
    memcpy(r.ifr_name,"sit0",sizeof("sit0"));
    if(ioctl(fd,SIOCGIFFLAGS,&r)<0 || (r.ifr_flags&(IFF_UP|IFF_RUNNING))){close(fd);return 0;}
    if(ioctl(fd,SIOCGIFHWADDR,&r)<0 || r.ifr_hwaddr.sa_family!=ARPHRD_SIT){close(fd);return 0;}
    if(ioctl(fd,SIOCGIFADDR,&r)==0 || errno!=EADDRNOTAVAIL){close(fd);return 0;}
    close(fd);
    FILE *f=fopen("/proc/net/if_inet6","r");
    if(!f){return 0;}
    char line[512],dev[IFNAMSIZ];
    while(fgets(line,sizeof(line),f)){
        if(sscanf(line,"%*s %*s %*s %*s %*s %15s",dev)==1 && !strcmp(dev,"sit0")){
            fclose(f);return 0;
        }
    }
    fclose(f);return 1;
}
static int isolated(void) {
    FILE *f=fopen("/proc/net/dev","r");
    char line[512], name[IFNAMSIZ];
    int lo=0,lab=0,peer=0,sit=0;
    if(!f)return 0;
    while(fgets(line,sizeof(line),f)) {
        if(sscanf(line," %15[^:]:",name)!=1 || !strchr(line,':'))continue;
        if(!strcmp(name,"lo"))++lo;
        else if(!strcmp(name,"lab0"))++lab;
        else if(!strcmp(name,"veth0"))++peer;
        else if(!strcmp(name,"sit0"))++sit;
        else {fclose(f);return 0;}
    }
    fclose(f);
    return lo==1 && lab==1 && peer==1 && (sit==0 || (sit==1 && dormant_sit()));
}
int main(void) {
    if(!isolated()){fputs("HOLD unexpected interface set\n",stderr);return 2;}
    int s=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    if(s<0){perror("socket");return 2;}
    struct { struct ethtool_sset_info i; uint32_t n; } info={0};
    info.i.cmd=ETHTOOL_GSSET_INFO;info.i.sset_mask=(1ULL<<ETH_SS_FEATURES);
    if(call(s,&info.i)<0 || !info.i.sset_mask || !info.n || info.n>512){perror("feature count");return 2;}
    unsigned n=info.n,blocks=(n+31)/32;
    struct ethtool_gstrings *names=calloc(1,sizeof(*names)+(size_t)n*ETH_GSTRING_LEN);
    struct ethtool_gfeatures *state=calloc(1,sizeof(*state)+(size_t)blocks*sizeof(state->features[0]));
    struct ethtool_sfeatures *set=calloc(1,sizeof(*set)+(size_t)blocks*sizeof(set->features[0]));
    if(!names||!state||!set)return 2;
    names->cmd=ETHTOOL_GSTRINGS;names->string_set=ETH_SS_FEATURES;names->len=n;
    state->cmd=ETHTOOL_GFEATURES;state->size=blocks;
    set->cmd=ETHTOOL_SFEATURES;set->size=blocks;
    if(call(s,names)<0 || names->len!=n || call(s,state)<0 || state->size!=blocks){perror("feature read");return 2;}
    unsigned found=0;
    for(unsigned j=0;j<n;++j){
        const char *name=(char *)names->data+j*ETH_GSTRING_LEN;
        uint32_t bit=UINT32_C(1)<<(j%32);
        if(strncmp(name,"tx-checksum-",12))continue;
        ++found;
        if(state->features[j/32].active&bit){
            if(!(state->features[j/32].available&bit)){fprintf(stderr,"HOLD unchangeable active %.32s\n",name);return 2;}
            set->features[j/32].valid|=bit;
        }
    }
    if(!found){fputs("HOLD no TX checksum features\n",stderr);return 2;}
    if(call(s,set)<0){perror("disable TX checksum");return 2;}
    if(call(s,state)<0 || state->size!=blocks){perror("feature verify");return 2;}
    for(unsigned j=0;j<n;++j){
        const char* name=(char *)names->data+j*ETH_GSTRING_LEN;
        if(!strncmp(name,"tx-checksum-",12) && (state->features[j/32].active&(UINT32_C(1)<<(j%32)))){
            fprintf(stderr,"HOLD active %.32s\n",name);return 2;
        }
    }
    printf("PASS lab0 TX checksum offload disabled and verified (%u features)\n",found);
    free(names);free(state);free(set);close(s);return 0;
}
